import pytest

from app.core.config import settings
from app.repositories.chunk_store import ChunkStore
from app.services.dataset_service import DatasetService
from app.services.model_service import ModelService
from app.services.report_service import ReportService
from app.services.task_service import TaskService


@pytest.fixture(autouse=True)
def shared_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SHARED_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "DATASETS_DIR", str(tmp_path / "datasets"))
    monkeypatch.setattr(settings, "DATASETS_INFO_DIR", str(tmp_path / "datasets_info"))
    monkeypatch.setattr(settings, "RESULTS_DIR", str(tmp_path / "results"))
    monkeypatch.setattr(settings, "DATASETS_MAPPING_DIR", str(tmp_path / "mappings"))
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "temp"))
    monkeypatch.setattr(settings, "MODELS_DIR", str(tmp_path / "models"))
    settings.ensure_shared_dirs()
    return tmp_path


class FakeTaskRepository:
    def __init__(self):
        self._tasks: dict[str, dict] = {}

    async def upsert(self, task: dict) -> None:
        self._tasks[task["id"]] = dict(task)

    async def find_by_id(self, task_id: str):
        task = self._tasks.get(task_id)
        return dict(task) if task else None

    async def find_report(self, task_id: str):
        task = self._tasks.get(task_id)
        return task.get("report") if task else None

    async def list_all(self, limit: int | None = None) -> list[dict]:
        items = [dict(t) for t in self._tasks.values()]
        return items[:limit] if limit else items

    async def set_report(self, task_id: str, report: dict) -> bool:
        if task_id not in self._tasks:
            return False
        self._tasks[task_id]["report"] = report
        return True

    async def delete(self, task_id: str) -> bool:
        return self._tasks.pop(task_id, None) is not None

    async def request_cancel(self, task_id: str) -> bool:
        if task_id not in self._tasks:
            return False
        self._tasks[task_id]["cancelRequested"] = True
        return True

    async def is_cancel_requested(self, task_id: str) -> bool:
        task = self._tasks.get(task_id)
        return bool(task and task.get("cancelRequested"))

    async def find_by_dataset(self, dataset_id: str) -> list[dict]:
        return [dict(t) for t in self._tasks.values() if t.get("datasetId") == dataset_id]

    async def find_by_model(self, model_ref: str) -> list[dict]:
        return [dict(t) for t in self._tasks.values() if t.get("model") == model_ref]


class FakeCustomModelRepository:
    def __init__(self):
        self._models: dict[str, dict] = {}

    async def upsert(self, model: dict) -> None:
        self._models[model["modelId"]] = dict(model)

    async def find_by_id(self, model_id: str):
        model = self._models.get(model_id)
        return dict(model) if model else None

    async def list_all(self) -> list[dict]:
        return [dict(m) for m in self._models.values()]

    async def delete(self, model_id: str) -> None:
        self._models.pop(model_id, None)


class FakeTaskResultStore:
    def __init__(self):
        self._results: dict[str, dict] = {}

    def read(self, task_id: str):
        result = self._results.get(task_id)
        return dict(result) if result else None

    def write(self, task_id: str, data: dict) -> None:
        self._results[task_id] = dict(data)


class FakeQueue:
    def __init__(self):
        self.sent: list[dict] = []

    def send(self, payload: dict) -> None:
        self.sent.append(payload)


class FakeDatasetService:
    def __init__(self):
        self._datasets: dict[str, dict] = {}

    def add(self, dataset_id: str, **fields) -> dict:
        record = {
            "datasetId": dataset_id,
            "status": "ready",
            "isAttacked": False,
            "splitMethod": "auto",
            **fields,
        }
        self._datasets[dataset_id] = record
        return record

    def get(self, dataset_id: str):
        return self._datasets.get(dataset_id)


@pytest.fixture
def fake_task_repository():
    return FakeTaskRepository()


@pytest.fixture
def fake_custom_model_repository():
    return FakeCustomModelRepository()


@pytest.fixture
def fake_task_result_store():
    return FakeTaskResultStore()


@pytest.fixture
def fake_queue():
    return FakeQueue()


@pytest.fixture
def fake_dataset_service():
    return FakeDatasetService()


@pytest.fixture
def task_service(fake_task_repository, fake_custom_model_repository, fake_dataset_service, fake_task_result_store, fake_queue):
    return TaskService(fake_task_repository, fake_custom_model_repository, fake_dataset_service, fake_task_result_store, fake_queue)


@pytest.fixture
def dataset_service(shared_dirs):
    return DatasetService(ChunkStore())


@pytest.fixture
def model_service(shared_dirs, fake_custom_model_repository):
    return ModelService(fake_custom_model_repository, ChunkStore())


@pytest.fixture
def report_service(fake_task_repository, fake_task_result_store, fake_custom_model_repository):
    return ReportService(fake_task_repository, fake_task_result_store, fake_custom_model_repository)
