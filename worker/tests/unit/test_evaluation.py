import json
import os

import pytest

import evaluation
from config import RESULTS_DIR


@pytest.fixture(autouse=True)
def patch_load_model(monkeypatch, tiny_model):
    monkeypatch.setattr(evaluation, "load_model", lambda *a, **k: tiny_model)
    monkeypatch.setattr(evaluation, "input_size_for", lambda name, backbone=None: 8)


def _read_result(task_id):
    with open(os.path.join(RESULTS_DIR, f"{task_id}.json")) as f:
        return json.load(f)


def test_run_evaluation_writes_completed_result(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"test": {"happy": 2, "sad": 2}})

    payload = {
        "taskId": "eval-1",
        "model": "resnet18",
        "attack": "FGSM",
        "datasetPath": str(tmp_path),
        "skipAttack": False,
    }

    evaluation.run_evaluation(payload)

    result = _read_result("eval-1")
    assert result["status"] == "COMPLETED"
    assert "clean_accuracy" in result
    assert "robust_accuracy" in result
    assert result["samples_tested"] == 4


def test_run_evaluation_writes_failed_result_when_no_images(tmp_path):
    payload = {
        "taskId": "eval-2",
        "model": "resnet18",
        "attack": "FGSM",
        "datasetPath": str(tmp_path),
        "skipAttack": False,
    }

    evaluation.run_evaluation(payload)

    result = _read_result("eval-2")
    assert result["status"] == "FAILED"
    assert "error" in result


def test_run_evaluation_uses_attacked_test_when_skip_attack(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"test": {"happy": 2}, "attacked_test": {"happy": 2}})

    payload = {
        "taskId": "eval-3",
        "model": "resnet18",
        "attack": None,
        "datasetPath": str(tmp_path),
        "skipAttack": True,
    }

    evaluation.run_evaluation(payload)

    result = _read_result("eval-3")
    assert result["status"] == "COMPLETED"
    assert result["attack_type"] == "Brak (dataset już zaatakowany)"


def test_run_evaluation_merges_extra_result_fields(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"test": {"happy": 1}})

    payload = {
        "taskId": "eval-4",
        "model": "resnet18",
        "attack": "FGSM",
        "datasetPath": str(tmp_path),
        "skipAttack": False,
    }

    evaluation.run_evaluation(payload, extra_result_fields={"epochs": 3, "learning_rate": 0.0001})

    result = _read_result("eval-4")
    assert result["epochs"] == 3
    assert result["learning_rate"] == 0.0001


def test_run_evaluation_saves_example_images_and_reports_monotonic_progress(tmp_path, dataset_dir_factory, monkeypatch):
    dataset_dir_factory(tmp_path, {"test": {"happy": 3, "sad": 2}})
    writes = []
    real_write = evaluation.write_result
    monkeypatch.setattr(evaluation, "write_result", lambda task_id, data: (writes.append(dict(data)), real_write(task_id, data)))

    evaluation.run_evaluation({"taskId": "eval-5", "model": "resnet18", "attack": "PGD", "datasetPath": str(tmp_path)})

    result = _read_result("eval-5")
    assert os.path.exists(result["example_original_path"])
    assert os.path.exists(result["example_attacked_path"])
    progress = [w["progress"] for w in writes]
    assert progress == sorted(progress)
    assert progress[0] == 0 and progress[-1] == 100
    assert [w["images_processed"] for w in writes[1:-1]] == [1, 2, 3, 4, 5]


def test_run_evaluation_without_attack_keeps_accuracy_unchanged(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"test": {"happy": 2, "sad": 2}})

    evaluation.run_evaluation({"taskId": "eval-6", "model": "resnet18", "attack": None, "datasetPath": str(tmp_path)})

    result = _read_result("eval-6")
    assert result["clean_accuracy"] == result["robust_accuracy"]


def test_run_evaluation_indexes_classes_from_train_and_test(tmp_path, dataset_dir_factory, monkeypatch, device):
    import torch
    from models.model_loader import NormalizedModel
    from tests.conftest import TinyBackbone

    dataset_dir_factory(tmp_path, {"train": {"cat": 1, "dog": 1, "fox": 1}, "test": {"fox": 2}})
    backbone = TinyBackbone(num_classes=3)
    with torch.no_grad():
        backbone.fc.weight.zero_()
        backbone.fc.bias.copy_(torch.tensor([0.0, 0.0, 1.0]))
    always_fox = NormalizedModel(backbone, mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]).to(device)
    monkeypatch.setattr(evaluation, "load_model", lambda *a, **k: always_fox)

    evaluation.run_evaluation({"taskId": "eval-7", "model": "resnet18", "attack": None, "datasetPath": str(tmp_path)})

    assert _read_result("eval-7")["clean_accuracy"] == 100.0
