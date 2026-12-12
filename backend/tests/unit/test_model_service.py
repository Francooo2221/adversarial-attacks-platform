import io
import os

import pytest

from app.exceptions.models import UnsupportedModelFileError


class FakeUploadFile:
    def __init__(self, data: bytes):
        self._buffer = io.BytesIO(data)

    def read(self, size: int = -1) -> bytes:
        return self._buffer.read(size)


async def test_handle_chunk_upload_rejects_unsupported_extension(model_service):
    with pytest.raises(UnsupportedModelFileError):
        await model_service.handle_chunk_upload(0, 1, "m1", "model.exe", "My model", FakeUploadFile(b"data"))


async def test_handle_chunk_upload_completes_and_registers_model(model_service, fake_custom_model_repository):
    result = await model_service.handle_chunk_upload(0, 1, "m2", "model.pt", "My model", FakeUploadFile(b"weights"))

    assert result["status"] == "completed"
    stored = await fake_custom_model_repository.find_by_id("m2")
    assert stored is not None
    assert os.path.exists(stored["filePath"])


async def test_register_trained_model_upserts(model_service, fake_custom_model_repository):
    class Payload:
        modelId = "trained_1"
        name = "Trained model"
        fileName = "trained_1.pt"
        filePath = "/shared/models/trained_1.pt"
        layerCount = 21

    result = await model_service.register_trained_model(Payload())

    assert result["status"] == "registered"
    stored = await fake_custom_model_repository.find_by_id("trained_1")
    assert stored["name"] == "Trained model"
    assert stored["layerCount"] == 21


async def test_delete_model_removes_file(model_service, fake_custom_model_repository, shared_dirs):
    model_path = shared_dirs / "models" / "m3.pt"
    os.makedirs(model_path.parent, exist_ok=True)
    model_path.write_bytes(b"data")
    await fake_custom_model_repository.upsert({"modelId": "m3", "filePath": str(model_path)})

    await model_service.delete_model("m3")

    assert not model_path.exists()
    assert await fake_custom_model_repository.find_by_id("m3") is None
