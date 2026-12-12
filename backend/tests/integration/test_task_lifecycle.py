import pytest

from app.repositories.task_result_store import task_result_store
from tests.api.conftest import create_ready_dataset
from tests.contract.conftest import contract_validator, load_example

pytestmark = pytest.mark.integration


def test_created_task_is_persisted_and_published_to_worker_queue(integration_api, mongo, queued_messages):
    dataset_id = create_ready_dataset(integration_api)

    response = integration_api.post("/api/tasks", json={
        "name": "FGSM", "model": "resnet18", "attack": "FGSM", "datasetId": dataset_id,
    })

    assert response.status_code == 200
    task = response.json()
    stored = mongo.tasks.find_one({"id": task["id"]})
    assert stored["status"] == "queued"
    assert stored["datasetId"] == dataset_id

    messages = queued_messages()
    assert len(messages) == 1
    assert messages[0]["actor_name"] == "execute_task"
    assert messages[0]["queue_name"] == "worker_queue"
    payload = messages[0]["args"][0]
    contract_validator("task_payload.schema.json").validate(payload)
    assert payload["taskId"] == task["id"]


def test_task_progress_completion_report_and_deletion(integration_api, mongo, queued_messages):
    dataset_id = create_ready_dataset(integration_api)
    task_id = integration_api.post("/api/tasks", json={
        "name": "FGSM", "model": "resnet18", "attack": "FGSM", "datasetId": dataset_id,
    }).json()["id"]
    queued_messages()

    task_result_store.write(task_id, load_example("task_result_running.json") | {"taskId": task_id})
    running = integration_api.get(f"/api/tasks/{task_id}").json()
    assert (running["status"], running["progress"]) == ("running", 25.0)

    completed_result = load_example("task_result_completed.json") | {"taskId": task_id}
    task_result_store.write(task_id, completed_result)
    completed = integration_api.get(f"/api/tasks/{task_id}").json()
    assert completed["status"] == "completed"
    assert completed["robustAccuracy"] == completed_result["robust_accuracy"]

    assert integration_api.post(f"/api/tasks/{task_id}/report/generate").status_code == 200
    assert mongo.tasks.find_one({"id": task_id})["report"]["robustAccuracy"] == completed_result["robust_accuracy"]
    pdf = integration_api.get(f"/api/tasks/{task_id}/report")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    assert integration_api.delete(f"/api/tasks/{task_id}").status_code == 200
    assert mongo.tasks.count_documents({"id": task_id}) == 0
    assert integration_api.get(f"/api/tasks/{task_id}").status_code == 404


def test_training_task_is_published_with_training_parameters(integration_api, queued_messages):
    dataset_id = create_ready_dataset(integration_api)

    integration_api.post("/api/tasks", json={
        "name": "Trening", "model": "resnet18", "attack": "PGD", "datasetId": dataset_id,
        "trainModel": True, "epochs": 2, "learningRate": 0.001,
    })

    payload = queued_messages()[0]["args"][0]
    assert (payload["mode"], payload["epochs"], payload["learningRate"]) == ("train", 2, 0.001)


def test_rejected_task_is_neither_stored_nor_published(integration_api, mongo, queued_messages):
    dataset_id = create_ready_dataset(integration_api)

    response = integration_api.post("/api/tasks", json={
        "name": "Zły", "model": "resnet18", "attack": "FGSM", "datasetId": dataset_id,
        "trainModel": True, "epochs": 999,
    })

    assert response.status_code == 400
    assert mongo.tasks.count_documents({}) == 0
    assert queued_messages() == []
