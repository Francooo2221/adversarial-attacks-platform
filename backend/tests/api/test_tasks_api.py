from fastapi.testclient import TestClient

from app.app import app
from app.dependencies import get_task_service
from app.exceptions.tasks import TaskNotFoundError
from app.services.task_service import TaskService


class StubTaskService:
    def __init__(self):
        self.created = []

    async def create_task(self, task):
        self.created.append(task)
        return {"id": "t1", "status": "queued"}

    async def list_tasks(self, limit=None):
        return [{"id": "t1", "status": "queued"}]

    async def get_task(self, task_id):
        if task_id != "t1":
            raise TaskNotFoundError()
        return {"id": "t1", "status": "queued"}

    async def delete_task(self, task_id):
        if task_id != "t1":
            raise TaskNotFoundError()


def _override(stub):
    app.dependency_overrides[get_task_service] = lambda: stub


def _clear_override():
    app.dependency_overrides.pop(get_task_service, None)


def test_create_task_returns_queued_status():
    _override(StubTaskService())
    try:
        with TestClient(app) as client:
            response = client.post("/api/tasks", json={
                "name": "Test", "model": "resnet18", "attack": "FGSM", "datasetId": "d1",
            })
        assert response.status_code == 200
        assert response.json()["status"] == "queued"
    finally:
        _clear_override()


def test_create_task_missing_required_field_returns_422():
    _override(StubTaskService())
    try:
        with TestClient(app) as client:
            response = client.post("/api/tasks", json={"name": "Test"})
        assert response.status_code == 422
    finally:
        _clear_override()


def test_list_tasks_returns_array():
    _override(StubTaskService())
    try:
        with TestClient(app) as client:
            response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == [{"id": "t1", "status": "queued"}]
    finally:
        _clear_override()


def test_get_task_not_found_returns_404_with_detail():
    _override(StubTaskService())
    try:
        with TestClient(app) as client:
            response = client.get("/api/tasks/missing")
        assert response.status_code == 404
        assert "detail" in response.json()
    finally:
        _clear_override()


def test_delete_task_not_found_returns_404():
    _override(StubTaskService())
    try:
        with TestClient(app) as client:
            response = client.delete("/api/tasks/missing")
        assert response.status_code == 404
    finally:
        _clear_override()


def test_create_task_invalid_training_params_returns_400(fake_task_repository, fake_custom_model_repository, fake_task_result_store, fake_queue):
    from tests.conftest import FakeDatasetService

    fake_dataset_service = FakeDatasetService()
    fake_dataset_service.add("d1")
    service = TaskService(fake_task_repository, fake_custom_model_repository, fake_dataset_service, fake_task_result_store, fake_queue)

    _override(service)
    try:
        with TestClient(app) as client:
            response = client.post("/api/tasks", json={
                "name": "Test", "model": "resnet18", "attack": "FGSM", "datasetId": "d1",
                "trainModel": True, "epochs": 999, "learningRate": 0.0001,
            })
        assert response.status_code == 400
    finally:
        _clear_override()
