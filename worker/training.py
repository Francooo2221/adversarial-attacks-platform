import os
import random
import time
import traceback
from datetime import datetime, timezone

import torch
import torch.nn as nn

from backend_client import is_task_cancelled, register_trained_model
from config import IMAGENET_MEAN, IMAGENET_STD, MODELS_DIR, TRAIN_BATCH_SIZE_CPU, TRAIN_BATCH_SIZE_GPU
from datasets import build_class_index, build_transform, load_dataset_images, load_image_tensor
from evaluation import run_evaluation
from models.model_loader import (
    count_layers,
    freeze_batch_norm,
    freeze_initial_layers,
    input_size_for,
    load_model,
    prepare_for_training,
)
from results import write_result


def run_training(payload: dict) -> None:
    task_id = payload["taskId"]
    model_name = payload.get("model", "resnet18")
    custom_model_path = payload.get("customModelPath")
    epochs = payload["epochs"]
    learning_rate = payload["learningRate"]
    freeze_layers = payload.get("freezeLayers") or 0
    training_mode = payload.get("trainingMode") or "finetune"
    is_full_training = training_mode == "full"
    dataset_path = payload["datasetPath"]

    print(f"[WORKER-TRAIN] Start | Task: {task_id} | Tryb: {training_mode} | Epoki: {epochs} | LR: {learning_rate}")

    try:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"[WORKER-TRAIN] Urządzenie: {device}")
        model = load_model(model_name, device, IMAGENET_MEAN, IMAGENET_STD, custom_model_path, pretrained=not is_full_training)
        transform = build_transform(input_size_for(model_name, model.backbone))

        train_images, test_images, _ = load_dataset_images(dataset_path)
        if not train_images:
            raise ValueError("Brak danych w katalogu 'train' dla procedury treningowej!")
        print(f"[WORKER-TRAIN] Dataset: {dataset_path} | obrazy treningowe: {len(train_images)}")

        class_to_idx = build_class_index(train_images, test_images)
        print(f"[WORKER-TRAIN] Klasy: {len(class_to_idx)}")
        prepare_for_training(model, len(class_to_idx), device)
        total_layers = count_layers(model)
        freeze_initial_layers(model, freeze_layers)
        print(f"[WORKER-TRAIN] Zamrożone warstwy: {freeze_layers}/{total_layers}")
        optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=learning_rate)
        criterion = nn.CrossEntropyLoss()

        batch_size = TRAIN_BATCH_SIZE_GPU if device.type == "cuda" else TRAIN_BATCH_SIZE_CPU
        print(f"[WORKER-TRAIN] Rozmiar batcha: {batch_size}")

        total_steps = epochs * len(train_images)
        started_at = time.monotonic()
        final_loss = 0.0

        cancelled = False
        for epoch in range(epochs):
            if cancelled:
                break
            model.train()
            if not is_full_training:
                freeze_batch_norm(model)
            running_loss = 0.0
            seen = 0
            epoch_images = list(train_images)
            random.shuffle(epoch_images)
            batches = [epoch_images[start:start + batch_size] for start in range(0, len(epoch_images), batch_size)]
            if len(batches) > 1 and len(batches[-1]) == 1:
                leftover = batches.pop()
                batches[-1] += leftover

            for batch_paths in batches:
                if is_task_cancelled(task_id):
                    print(f"[WORKER-TRAIN] Zadanie {task_id} zostało anulowane przez użytkownika.")
                    write_result(task_id, {
                        "taskId": task_id,
                        "status": "CANCELLED",
                        "error": "Zadanie zostało anulowane przez użytkownika.",
                        "endTime": datetime.now(timezone.utc).isoformat(),
                    })
                    cancelled = True
                    break

                if len(batch_paths) == 1:
                    freeze_batch_norm(model)
                images = torch.cat([load_image_tensor(p, transform, device) for p in batch_paths])
                labels = torch.tensor(
                    [class_to_idx.get(os.path.basename(os.path.dirname(p)), 0) for p in batch_paths]
                ).to(device)

                optimizer.zero_grad()
                outputs = model(images)
                logits = outputs.logits if hasattr(outputs, "logits") else outputs
                loss = criterion(logits, labels)
                loss.backward()
                optimizer.step()

                running_loss += loss.item() * len(batch_paths)
                seen += len(batch_paths)
                final_loss = running_loss / seen

                step = epoch * len(train_images) + seen
                write_result(task_id, {
                    "taskId": task_id,
                    "status": "RUNNING",
                    "phase": "TRAINING",
                    "progress": round((step / total_steps) * 100, 1),
                    "epoch": epoch + 1,
                    "total_epochs": epochs,
                    "loss": round(final_loss, 4),
                })
                print(
                    f"[WORKER-TRAIN] Epoka {epoch + 1}/{epochs} | obrazy {seen}/{len(train_images)} "
                    f"| loss={round(final_loss, 4)}"
                )

        if cancelled:
            return

        model.eval()
        training_duration_seconds = round(time.monotonic() - started_at, 1)

        trained_model_id = f"trained_{task_id}"
        file_name = f"{trained_model_id}.pt"
        trained_model_path = os.path.join(MODELS_DIR, file_name)
        os.makedirs(MODELS_DIR, exist_ok=True)
        torch.save(model.backbone, trained_model_path)

        trained_model_name = f"{payload.get('name', task_id)} (wytrenowany)"
        register_trained_model(trained_model_id, trained_model_name, file_name, trained_model_path, total_layers)

        print(f"[WORKER-TRAIN] Model zapisany: {trained_model_path}. Startuję ocenę odporności.")

        eval_payload = {
            **payload,
            "model": f"custom:{trained_model_id}",
            "customModelPath": trained_model_path,
        }
        run_evaluation(eval_payload, extra_result_fields={
            "training_mode": training_mode,
            "epochs": epochs,
            "learning_rate": learning_rate,
            "final_loss": round(final_loss, 4),
            "training_duration_seconds": training_duration_seconds,
            "frozen_layers": freeze_layers,
            "total_layers": total_layers,
            "trained_model_id": trained_model_id,
            "trained_model_name": trained_model_name,
        })

    except Exception as e:
        print(f"[WORKER-TRAIN] BŁĄD: {e}")
        print(traceback.format_exc())
        write_result(task_id, {
            "taskId": task_id,
            "status": "FAILED",
            "error": str(e),
            "endTime": datetime.now(timezone.utc).isoformat(),
        })
