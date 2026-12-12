import json
import uuid

import pytest
import torch

from config import IMAGENET_MEAN, IMAGENET_STD
from models.model_loader import load_model
from tests.integration.conftest import wait_for_final_result

pytestmark = pytest.mark.integration


def _payload(dataset_path: str, model_file: str, **overrides) -> dict:
    task_id = str(uuid.uuid4())
    return {
        "taskId": task_id,
        "name": "Integracja",
        "mode": "evaluate",
        "model": "custom:tiny",
        "customModelPath": model_file,
        "attack": "FGSM",
        "skipAttack": False,
        "datasetId": "ds",
        "datasetPath": dataset_path,
        "epochs": None,
        "learningRate": None,
        "mappingCsvPath": "/shared/mappings/ds_mapping.csv",
        **overrides,
    }


def test_evaluation_message_is_consumed_and_result_written(publish, integration_dataset, custom_model_file):
    payload = _payload(integration_dataset, custom_model_file)

    publish(payload)
    result = wait_for_final_result(payload["taskId"])

    assert result["status"] == "COMPLETED", result.get("error")
    assert result["samples_tested"] == 4
    assert 0 <= result["robust_accuracy"] <= 100


def test_training_message_trains_registers_and_evaluates_model(publish, backend, integration_dataset, custom_model_file):
    payload = _payload(integration_dataset, custom_model_file, mode="train", epochs=1, learningRate=0.01)

    publish(payload)
    result = wait_for_final_result(payload["taskId"])

    assert result["status"] == "COMPLETED", result.get("error")
    registrations = [request for request, _ in backend.log if request.method == "POST"]
    assert len(registrations) == 1
    registered = json.loads(registrations[0].data)
    assert registered["modelId"] == f"trained_{payload['taskId']}"
    trained = load_model(f"custom:{registered['modelId']}", torch.device("cpu"), IMAGENET_MEAN, IMAGENET_STD, registered["filePath"])
    assert trained(torch.rand(1, 3, 8, 8)).shape == (1, 2)


def test_failed_task_does_not_stop_worker_from_consuming_next_messages(publish, integration_dataset, custom_model_file, tmp_path):
    broken = _payload(str(tmp_path / "missing"), custom_model_file)
    healthy = _payload(integration_dataset, custom_model_file)

    publish(broken)
    publish(healthy)

    assert wait_for_final_result(broken["taskId"])["status"] == "FAILED"
    assert wait_for_final_result(healthy["taskId"])["status"] == "COMPLETED"
