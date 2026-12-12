import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.app import app
from app.dependencies import get_dataset_service, get_model_service, get_report_service, get_task_service
from app.services.report_service import ReportService
from app.services.task_service import TaskService


@pytest.fixture
def api(dataset_service, model_service, fake_task_repository, fake_custom_model_repository, fake_task_result_store, fake_queue):
    task_service = TaskService(fake_task_repository, fake_custom_model_repository, dataset_service, fake_task_result_store, fake_queue)
    report_service = ReportService(fake_task_repository, fake_task_result_store, fake_custom_model_repository)
    app.dependency_overrides.update({
        get_dataset_service: lambda: dataset_service,
        get_model_service: lambda: model_service,
        get_task_service: lambda: task_service,
        get_report_service: lambda: report_service,
    })
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def build_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buffer.getvalue()


def split_into_chunks(data: bytes, count: int) -> list[bytes]:
    size = -(-len(data) // count)
    return [data[i * size:(i + 1) * size] for i in range(count)]


def upload_dataset_chunks(client: TestClient, dataset_id: str, data: bytes, chunks: int = 1, order=None):
    parts = split_into_chunks(data, chunks)
    responses = []
    for index in order or range(chunks):
        responses.append(client.post(
            "/api/upload",
            data={"chunkIndex": index, "totalChunks": chunks, "uploadId": dataset_id, "fileName": "dataset.zip"},
            files={"chunk": ("blob", parts[index], "application/octet-stream")},
        ))
    return responses


def create_ready_dataset(client: TestClient, **overrides) -> str:
    body = {
        "name": "Koty i psy",
        "splitMethod": "auto",
        "splitConfig": {"trainRatio": 60, "valRatio": 20, "testRatio": 20},
        **overrides,
    }
    dataset_id = client.post("/api/datasets", json=body).json()["datasetId"]
    zip_bytes = build_zip({f"{cls}/img{i}.jpg": b"fake" for cls in ("cat", "dog") for i in range(5)})
    upload_dataset_chunks(client, dataset_id, zip_bytes)
    return dataset_id
