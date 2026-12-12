import os
import traceback
from datetime import datetime, timezone

import torch

from attacks import resolve_attack_params, run_attack
from backend_client import is_task_cancelled
from config import IMAGENET_MEAN, IMAGENET_STD, RESULTS_DIR
from datasets import (
    build_class_index,
    build_transform,
    index_by_class_and_name,
    load_dataset_images,
    load_image_tensor,
    tensor_to_image,
)
from models.model_loader import input_size_for, load_model
from results import write_result

try:
    from skimage.metrics import structural_similarity as _ssim
except ImportError:
    _ssim = None

_lpips_model = None
_lpips_unavailable = False


def _get_lpips_model(device):
    global _lpips_model, _lpips_unavailable
    if _lpips_unavailable:
        return None
    if _lpips_model is None:
        try:
            import lpips
            _lpips_model = lpips.LPIPS(net="alex").to(device)
            _lpips_model.eval()
        except Exception as e:
            print(f"[WORKER-EVAL] LPIPS niedostępny, metryka zostanie pominięta: {e}")
            _lpips_unavailable = True
            return None
    return _lpips_model


def _compute_ssim(original_tensor, perturbed_tensor) -> float | None:
    if _ssim is None:
        return None
    try:
        original = original_tensor.squeeze(0).permute(1, 2, 0).detach().cpu().numpy()
        perturbed = perturbed_tensor.squeeze(0).permute(1, 2, 0).detach().cpu().numpy()
        return float(_ssim(original, perturbed, channel_axis=-1, data_range=1.0))
    except Exception as e:
        print(f"[WORKER-EVAL] Nie udało się policzyć SSIM: {e}")
        return None


def _compute_lpips(original_tensor, perturbed_tensor, device) -> float | None:
    model = _get_lpips_model(device)
    if model is None:
        return None
    try:
        with torch.no_grad():
            original = original_tensor * 2 - 1
            perturbed = perturbed_tensor * 2 - 1
            return float(model(original, perturbed).item())
    except Exception as e:
        print(f"[WORKER-EVAL] Nie udało się policzyć LPIPS: {e}")
        return None



def run_evaluation(payload: dict, extra_result_fields: dict | None = None) -> None:
    task_id = payload["taskId"]
    model_name = payload.get("model", "resnet18")
    custom_model_path = payload.get("customModelPath")
    attack_type = payload.get("attack")
    attack_params = payload.get("attackParams")
    dataset_path = payload["datasetPath"]
    skip_attack = payload.get("skipAttack", False)
    extra_result_fields = extra_result_fields or {}

    print(f"[WORKER-EVAL] Start | Task: {task_id} | Model: {model_name} | Atak: {attack_type or 'Brak'}")

    try:
        if attack_type and not skip_attack:
            attack_params = resolve_attack_params(attack_type, attack_params)
            print(f"[WORKER-EVAL] Parametry ataku: {attack_params}")
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"[WORKER-EVAL] Urządzenie: {device}")
        model = load_model(model_name, device, IMAGENET_MEAN, IMAGENET_STD, custom_model_path)
        transform = build_transform(input_size_for(model_name, model.backbone))

        train_images, test_images, attacked_test_images = load_dataset_images(dataset_path)
        print(
            f"[WORKER-EVAL] Dataset: {dataset_path} | train={len(train_images)} "
            f"test={len(test_images)} attacked_test={len(attacked_test_images)} skip_attack={skip_attack}"
        )
        attacked_by_name = index_by_class_and_name(attacked_test_images) if skip_attack else {}

        output_dir = os.path.join(RESULTS_DIR, f"attack_{task_id}")
        os.makedirs(output_dir, exist_ok=True)

        total_samples = len(test_images)
        if total_samples == 0:
            raise ValueError(f"Nie znaleziono obrazów w: {dataset_path}")

        class_to_idx = build_class_index(train_images, test_images)
        attack_label = "Brak (dataset już zaatakowany)" if skip_attack else (attack_type or "Brak")
        print(f"[WORKER-EVAL] Klasy: {len(class_to_idx)} | Atak: {attack_label}")

        write_result(task_id, {
            "taskId": task_id,
            "status": "RUNNING",
            "model": model_name,
            "attack_type": attack_label,
            "samples_tested": total_samples,
            "images_processed": 0,
            "progress": 0,
            **extra_result_fields,
        })

        clean_correct = 0
        robust_correct = 0
        successful_attacks = 0
        has_attack = skip_attack or bool(attack_type)
        ssim_values: list[float] = []
        lpips_values: list[float] = []

        for i, img_path in enumerate(test_images):
            if i % 5 == 0 and is_task_cancelled(task_id):
                print(f"[WORKER-EVAL] Zadanie {task_id} zostało anulowane przez użytkownika.")
                write_result(task_id, {
                    "taskId": task_id,
                    "status": "CANCELLED",
                    "error": "Zadanie zostało anulowane przez użytkownika.",
                    "endTime": datetime.now(timezone.utc).isoformat(),
                    **extra_result_fields,
                })
                return

            true_label_idx = class_to_idx.get(os.path.basename(os.path.dirname(img_path)), 0)
            true_label = torch.tensor([true_label_idx]).to(device)

            image_tensor = load_image_tensor(img_path, transform, device)
            clean_predicted_correctly = _predict(model, image_tensor) == true_label_idx
            if clean_predicted_correctly:
                clean_correct += 1

            if skip_attack:
                attacked_path = attacked_by_name.get(
                    (os.path.basename(os.path.dirname(img_path)), os.path.basename(img_path))
                )
                perturbed_images = load_image_tensor(attacked_path, transform, device) if attacked_path else image_tensor
            elif attack_type:
                perturbed_images = run_attack(model, image_tensor, true_label, attack_type, device, attack_params)
            else:
                perturbed_images = image_tensor

            robust_predicted_correctly = _predict(model, perturbed_images) == true_label_idx
            if robust_predicted_correctly:
                robust_correct += 1
            if clean_predicted_correctly and not robust_predicted_correctly:
                successful_attacks += 1

            if has_attack:
                ssim_value = _compute_ssim(image_tensor, perturbed_images)
                if ssim_value is not None:
                    ssim_values.append(ssim_value)
                lpips_value = _compute_lpips(image_tensor, perturbed_images, device)
                if lpips_value is not None:
                    lpips_values.append(lpips_value)

            if i == 0:
                tensor_to_image(image_tensor).save(os.path.join(output_dir, "example_original.png"))
                tensor_to_image(perturbed_images).save(os.path.join(output_dir, "example_attacked.png"))

            if (i + 1) % 10 == 0 or (i + 1) == total_samples:
                print(
                    f"[WORKER-EVAL] Postęp {i + 1}/{total_samples} "
                    f"| clean_acc={round((clean_correct / (i + 1)) * 100, 1)}% "
                    f"robust_acc={round((robust_correct / (i + 1)) * 100, 1)}%"
                )

            write_result(task_id, {
                "taskId": task_id,
                "status": "RUNNING",
                "model": model_name,
                "attack_type": attack_label,
                "samples_tested": total_samples,
                "images_processed": i + 1,
                "progress": round(((i + 1) / total_samples) * 100, 1),
                **extra_result_fields,
            })

        clean_accuracy = round((clean_correct / total_samples) * 100, 1)
        robust_accuracy = round((robust_correct / total_samples) * 100, 1)
        attack_success_rate = round((successful_attacks / clean_correct) * 100, 1) if clean_correct > 0 else 0.0
        avg_ssim = round(sum(ssim_values) / len(ssim_values), 4) if ssim_values else None
        avg_lpips = round(sum(lpips_values) / len(lpips_values), 4) if lpips_values else None

        write_result(task_id, {
            "taskId": task_id,
            "status": "COMPLETED",
            "model": model_name,
            "attack_type": attack_label,
            "samples_tested": total_samples,
            "images_processed": total_samples,
            "progress": 100,
            "clean_accuracy": clean_accuracy,
            "robust_accuracy": robust_accuracy,
            "accuracy": robust_accuracy,
            "successful_attacks": successful_attacks if has_attack else None,
            "attack_success_rate": attack_success_rate if has_attack else None,
            "ssim": avg_ssim,
            "lpips": avg_lpips,
            "example_original_path": os.path.join(output_dir, "example_original.png"),
            "example_attacked_path": os.path.join(output_dir, "example_attacked.png"),
            "endTime": datetime.now(timezone.utc).isoformat(),
            **extra_result_fields,
        })
        print(f"[WORKER-EVAL] Zakończono | Przed atakiem: {clean_accuracy}% | Po ataku: {robust_accuracy}%")

    except Exception as e:
        print(f"[WORKER-EVAL] BŁĄD: {e}")
        print(traceback.format_exc())
        write_result(task_id, {
            "taskId": task_id,
            "status": "FAILED",
            "error": str(e),
            "endTime": datetime.now(timezone.utc).isoformat(),
            **extra_result_fields,
        })


def _predict(model, image_tensor) -> int:
    with torch.no_grad():
        return model(image_tensor).argmax(dim=1).item()
