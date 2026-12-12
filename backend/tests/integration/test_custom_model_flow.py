import os

import pytest

from tests.api.conftest import create_ready_dataset, split_into_chunks
from tests.contract.conftest import load_example

pytestmark = pytest.mark.integration


def _upload_model(client, data: bytes, chunks: int = 2) -> str:
    model_id = client.post("/api/custom-models/init-upload").json()["modelId"]
    for index, part in enumerate(split_into_chunks(data, chunks)):
        client.post(
            "/api/models/upload",
            data={"chunkIndex": index, "totalChunks": chunks, "modelId": model_id, "fileName": "net.pt", "name": "Moja sieć"},
            files={"chunk": ("blob", part, "application/octet-stream")},
        )
    return model_id


def test_uploaded_model_is_stored_in_mongo_and_listed(integration_api, mongo):
    model_id = _upload_model(integration_api, os.urandom(2048))

    listed = integration_api.get("/api/custom-models").json()

    assert [m["modelId"] for m in listed] == [model_id]
    assert mongo.custom_models.find_one({"modelId": model_id})["name"] == "Moja sieć"
    assert os.path.getsize(listed[0]["filePath"]) == 2048


def test_task_with_uploaded_model_passes_file_path_to_worker(integration_api, queued_messages):
    model_id = _upload_model(integration_api, b"weights")
    file_path = integration_api.get("/api/custom-models").json()[0]["filePath"]
    dataset_id = create_ready_dataset(integration_api)

    response = integration_api.post("/api/tasks", json={
        "name": "Custom", "model": f"custom:{model_id}", "attack": "FGSM", "datasetId": dataset_id,
    })

    assert response.status_code == 200
    payload = queued_messages()[0]["args"][0]
    assert payload["customModelPath"] == file_path


def test_deleted_model_disappears_and_can_no_longer_be_used(integration_api, mongo):
    model_id = _upload_model(integration_api, b"weights")
    file_path = integration_api.get("/api/custom-models").json()[0]["filePath"]
    dataset_id = create_ready_dataset(integration_api)

    integration_api.delete(f"/api/custom-models/{model_id}")
    response = integration_api.post("/api/tasks", json={
        "name": "Custom", "model": f"custom:{model_id}", "attack": "FGSM", "datasetId": dataset_id,
    })

    assert not os.path.exists(file_path)
    assert mongo.custom_models.count_documents({}) == 0
    assert response.status_code == 400


def test_model_registered_by_worker_is_listed(integration_api):
    body = load_example("register_model.json")

    response = integration_api.post("/api/internal/custom-models", json=body)
    listed = integration_api.get("/api/custom-models").json()

    assert response.status_code == 200
    assert [(m["modelId"], m["name"]) for m in listed] == [(body["modelId"], body["name"])]
