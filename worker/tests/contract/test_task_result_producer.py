import json
import os

import pytest

import evaluation
import training
from config import RESULTS_DIR
from tests.contract.conftest import load_example
from worker import worker


@pytest.fixture(autouse=True)
def _isolate(small_input, pretrained_models_as_tiny, monkeypatch):
    monkeypatch.setattr(training, "register_trained_model", lambda *a, **k: None)


def _validate_all(documents, validator):
    assert documents, "worker nie zapisał żadnego wyniku"
    for document in documents:
        validator.validate(document)


def test_evaluation_results_match_contract(contract_dataset, recorded_results, task_result_validator):
    worker.execute_task(load_example("task_payload_evaluate.json") | {"taskId": "c-eval", "datasetPath": contract_dataset})

    _validate_all(recorded_results, task_result_validator)
    assert [d["status"] for d in recorded_results] == ["RUNNING"] * (len(recorded_results) - 1) + ["COMPLETED"]


def test_training_results_match_contract(contract_dataset, recorded_results, task_result_validator):
    worker.execute_task(load_example("task_payload_train.json") | {"taskId": "c-train", "datasetPath": contract_dataset, "epochs": 2})

    _validate_all(recorded_results, task_result_validator)
    training_phase = [d for d in recorded_results if d.get("phase") == "TRAINING"]
    assert sorted({d["epoch"] for d in training_phase}) == [1, 2]
    assert training_phase[-1]["progress"] == 100
    final = recorded_results[-1]
    assert final["status"] == "COMPLETED"
    assert final["trained_model_id"] == "trained_c-train"


def test_failed_evaluation_result_matches_contract(tmp_path, recorded_results, task_result_validator):
    worker.execute_task(load_example("task_payload_evaluate.json") | {"taskId": "c-fail", "datasetPath": str(tmp_path / "missing")})

    _validate_all(recorded_results, task_result_validator)
    assert recorded_results[-1]["status"] == "FAILED"


def test_failed_training_result_matches_contract(tmp_path, recorded_results, task_result_validator):
    worker.execute_task(load_example("task_payload_train.json") | {"taskId": "c-fail-train", "datasetPath": str(tmp_path / "missing")})

    _validate_all(recorded_results, task_result_validator)
    assert recorded_results[-1]["status"] == "FAILED"


def test_cancelled_evaluation_result_matches_contract(contract_dataset, recorded_results, task_result_validator, monkeypatch):
    monkeypatch.setattr(evaluation, "is_task_cancelled", lambda task_id: True)

    worker.execute_task(load_example("task_payload_evaluate.json") | {"taskId": "c-cancel", "datasetPath": contract_dataset})

    _validate_all(recorded_results, task_result_validator)
    assert recorded_results[-1]["status"] == "CANCELLED"


def test_cancelled_training_result_matches_contract(contract_dataset, recorded_results, task_result_validator, monkeypatch):
    monkeypatch.setattr(training, "is_task_cancelled", lambda task_id: True)

    worker.execute_task(load_example("task_payload_train.json") | {"taskId": "c-cancel-train", "datasetPath": contract_dataset})

    _validate_all(recorded_results, task_result_validator)
    assert recorded_results[-1]["status"] == "CANCELLED"


def test_result_file_is_written_where_backend_reads_it(contract_dataset, task_result_validator):
    worker.execute_task(load_example("task_payload_evaluate.json") | {"taskId": "c-path", "datasetPath": contract_dataset})

    with open(os.path.join(RESULTS_DIR, "c-path.json"), encoding="utf-8") as f:
        task_result_validator.validate(json.load(f))
