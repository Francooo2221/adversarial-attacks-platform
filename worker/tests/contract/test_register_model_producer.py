import json

import pytest

import backend_client
from tests.contract.conftest import load_example
from worker import worker


@pytest.fixture
def backend(httpserver, monkeypatch):
    monkeypatch.setattr(backend_client, "BACKEND_URL", httpserver.url_for("").rstrip("/"))
    httpserver.expect_request("/api/internal/custom-models", method="POST").respond_with_json({"status": "registered"})
    httpserver.expect_request("/api/internal/tasks/c-reg/cancelled", method="GET").respond_with_json({"cancelled": False})
    return httpserver


def test_training_registers_model_with_contract_body(backend, contract_dataset, small_input, pretrained_models_as_tiny, register_model_validator):
    worker.execute_task(load_example("task_payload_train.json") | {"taskId": "c-reg", "datasetPath": contract_dataset, "epochs": 1})

    requests = [request for request, _ in backend.log if request.path == "/api/internal/custom-models"]
    assert len(requests) == 1
    body = json.loads(requests[0].data)
    register_model_validator.validate(body)
    assert body["modelId"] == "trained_c-reg"
