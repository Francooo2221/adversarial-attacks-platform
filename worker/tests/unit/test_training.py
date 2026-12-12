import json
import os

import pytest
import torch

import training
from config import MODELS_DIR, RESULTS_DIR


@pytest.fixture(autouse=True)
def patch_training_dependencies(monkeypatch, tiny_model):
    monkeypatch.setattr(training, "load_model", lambda *a, **k: tiny_model)
    monkeypatch.setattr(training, "input_size_for", lambda name, backbone=None: 8)

    registered = []
    monkeypatch.setattr(training, "register_trained_model", lambda *a, **k: registered.append(a))
    return registered


def _read_result(task_id):
    with open(os.path.join(RESULTS_DIR, f"{task_id}.json")) as f:
        return json.load(f)


def test_run_training_fine_tunes_and_evaluates(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"train": {"happy": 3, "sad": 3}, "test": {"happy": 2, "sad": 2}})

    payload = {
        "taskId": "train-1",
        "name": "Test analysis",
        "model": "resnet18",
        "attack": "FGSM",
        "datasetPath": str(tmp_path),
        "skipAttack": False,
        "epochs": 1,
        "learningRate": 0.01,
    }

    training.run_training(payload)

    result = _read_result("train-1")
    assert result["status"] == "COMPLETED"
    assert result["epochs"] == 1
    assert result["learning_rate"] == 0.01
    assert "final_loss" in result
    assert "training_duration_seconds" in result
    assert result["trained_model_id"] == "trained_train-1"

    saved_model_path = os.path.join(MODELS_DIR, "trained_train-1.pt")
    assert os.path.exists(saved_model_path)


def test_run_training_processes_images_in_batches(tmp_path, dataset_dir_factory, tiny_model, monkeypatch):
    dataset_dir_factory(tmp_path, {"train": {"happy": 3, "sad": 3}, "test": {"happy": 1, "sad": 1}})
    monkeypatch.setattr(training, "TRAIN_BATCH_SIZE_CPU", 4)
    monkeypatch.setattr(training, "TRAIN_BATCH_SIZE_GPU", 4)
    batch_sizes = []
    tiny_model.register_forward_hook(lambda module, inputs, output: batch_sizes.append(inputs[0].shape[0]))

    payload = {
        "taskId": "train-batch",
        "name": "Batch analysis",
        "model": "resnet18",
        "attack": "FGSM",
        "datasetPath": str(tmp_path),
        "skipAttack": False,
        "epochs": 1,
        "learningRate": 0.01,
    }

    training.run_training(payload)

    assert batch_sizes == [4, 2]
    assert _read_result("train-batch")["status"] == "COMPLETED"


def test_run_training_registers_trained_model(tmp_path, dataset_dir_factory, patch_training_dependencies):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2, "sad": 2}, "test": {"happy": 1, "sad": 1}})

    payload = {
        "taskId": "train-2",
        "name": "Another analysis",
        "model": "resnet18",
        "attack": "FGSM",
        "datasetPath": str(tmp_path),
        "skipAttack": False,
        "epochs": 1,
        "learningRate": 0.01,
    }

    training.run_training(payload)

    assert len(patch_training_dependencies) == 1
    model_id, _name, file_name, _file_path, layer_count = patch_training_dependencies[0]
    assert model_id == "trained_train-2"
    assert file_name == "trained_train-2.pt"
    assert layer_count == 2


def test_run_training_writes_failed_result_without_train_images(tmp_path):
    payload = {
        "taskId": "train-3",
        "name": "Empty",
        "model": "resnet18",
        "attack": "FGSM",
        "datasetPath": str(tmp_path),
        "skipAttack": False,
        "epochs": 1,
        "learningRate": 0.01,
    }

    training.run_training(payload)

    result = _read_result("train-3")
    assert result["status"] == "FAILED"


def test_run_training_sizes_head_for_classes_from_train_and_test(tmp_path, dataset_dir_factory):
    import torch

    dataset_dir_factory(tmp_path, {"train": {"cat": 2, "fox": 2}, "test": {"bird": 1, "cat": 1, "fox": 1}})

    training.run_training({
        "taskId": "train-4",
        "name": "Split mismatch",
        "model": "resnet18",
        "attack": None,
        "datasetPath": str(tmp_path),
        "epochs": 1,
        "learningRate": 0.01,
    })

    assert _read_result("train-4")["status"] == "COMPLETED"
    saved = torch.load(os.path.join(MODELS_DIR, "trained_train-4.pt"), weights_only=False)
    assert saved.fc.out_features == 3


def test_run_training_freezes_initial_layers(tmp_path, dataset_dir_factory, tiny_model):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2, "sad": 2}, "test": {"happy": 1, "sad": 1}})
    frozen_conv = tiny_model.backbone.conv.weight.detach().clone()
    frozen_bn_mean = tiny_model.backbone.bn.running_mean.clone()
    trained_fc = tiny_model.backbone.fc.weight.detach().clone()

    training.run_training({
        "taskId": "train-5",
        "name": "Freeze",
        "model": "resnet18",
        "attack": None,
        "datasetPath": str(tmp_path),
        "epochs": 1,
        "learningRate": 0.01,
        "freezeLayers": 1,
    })

    result = _read_result("train-5")
    assert result["status"] == "COMPLETED"
    assert result["frozen_layers"] == 1
    assert result["total_layers"] == 2
    assert torch.equal(tiny_model.backbone.conv.weight, frozen_conv)
    assert torch.equal(tiny_model.backbone.bn.running_mean, frozen_bn_mean)
    assert not torch.equal(tiny_model.backbone.fc.weight, trained_fc)


def test_run_training_fails_when_freezing_every_layer(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2, "sad": 2}, "test": {"happy": 1, "sad": 1}})

    training.run_training({
        "taskId": "train-6",
        "name": "Freeze all",
        "model": "resnet18",
        "attack": None,
        "datasetPath": str(tmp_path),
        "epochs": 1,
        "learningRate": 0.01,
        "freezeLayers": 2,
    })

    result = _read_result("train-6")
    assert result["status"] == "FAILED"
    assert "model ma 2" in result["error"]


def _training_payload(task_id, dataset_path, **extra):
    return {
        "taskId": task_id,
        "name": task_id,
        "model": "resnet18",
        "attack": None,
        "datasetPath": str(dataset_path),
        "epochs": 1,
        "learningRate": 0.01,
        **extra,
    }


def test_run_training_fine_tuning_keeps_batch_norm_statistics(tmp_path, dataset_dir_factory, tiny_model):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2, "sad": 2}, "test": {"happy": 1, "sad": 1}})
    bn_mean = tiny_model.backbone.bn.running_mean.clone()

    training.run_training(_training_payload("train-7", tmp_path, trainingMode="finetune"))

    result = _read_result("train-7")
    assert result["status"] == "COMPLETED"
    assert result["training_mode"] == "finetune"
    assert torch.equal(tiny_model.backbone.bn.running_mean, bn_mean)


def test_run_training_full_updates_batch_norm_statistics(tmp_path, dataset_dir_factory, tiny_model):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2, "sad": 2}, "test": {"happy": 1, "sad": 1}})
    bn_mean = tiny_model.backbone.bn.running_mean.clone()

    training.run_training(_training_payload("train-8", tmp_path, trainingMode="full"))

    result = _read_result("train-8")
    assert result["status"] == "COMPLETED"
    assert result["training_mode"] == "full"
    assert not torch.equal(tiny_model.backbone.bn.running_mean, bn_mean)


def test_run_training_full_requests_random_weights(tmp_path, dataset_dir_factory, tiny_model, monkeypatch):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2, "sad": 2}, "test": {"happy": 1, "sad": 1}})
    calls = []
    monkeypatch.setattr(training, "load_model", lambda *a, **k: calls.append(k) or tiny_model)

    training.run_training(_training_payload("train-9", tmp_path, trainingMode="full"))
    training.run_training(_training_payload("train-10", tmp_path, trainingMode="finetune"))

    assert calls == [{"pretrained": False}, {"pretrained": True}]


def test_run_training_merges_single_leftover_image_into_previous_batch(tmp_path, dataset_dir_factory, tiny_model, monkeypatch):
    dataset_dir_factory(tmp_path, {"train": {"happy": 3, "sad": 2}, "test": {"happy": 1, "sad": 1}})
    monkeypatch.setattr(training, "TRAIN_BATCH_SIZE_CPU", 4)
    monkeypatch.setattr(training, "TRAIN_BATCH_SIZE_GPU", 4)
    batch_sizes = []
    tiny_model.register_forward_hook(lambda module, inputs, output: batch_sizes.append(inputs[0].shape[0]))

    training.run_training(_training_payload("train-11", tmp_path, trainingMode="full"))

    assert batch_sizes == [5]
    assert _read_result("train-11")["status"] == "COMPLETED"


def test_run_training_full_survives_single_training_image(tmp_path, dataset_dir_factory, monkeypatch, device):
    from models.model_loader import NormalizedModel

    dataset_dir_factory(tmp_path, {"train": {"happy": 1}, "test": {"happy": 1, "sad": 1}})
    backbone = torch.nn.Sequential(
        torch.nn.AdaptiveAvgPool2d(1), torch.nn.BatchNorm2d(3), torch.nn.Flatten(), torch.nn.Linear(3, 2),
    )
    model = NormalizedModel(backbone, mean=[0.5] * 3, std=[0.5] * 3).to(device)
    monkeypatch.setattr(training, "load_model", lambda *a, **k: model)

    training.run_training(_training_payload("train-12", tmp_path, trainingMode="full", epochs=2))

    result = _read_result("train-12")
    assert result["status"] == "COMPLETED", result.get("error")
