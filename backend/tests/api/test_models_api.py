import os
import uuid

from tests.api.conftest import split_into_chunks


def _upload_model(client, model_id: str, data: bytes, file_name: str = "net.pt", name: str = "Moja sieć", chunks: int = 1):
    responses = []
    for index, part in enumerate(split_into_chunks(data, chunks)):
        responses.append(client.post(
            "/api/models/upload",
            data={"chunkIndex": index, "totalChunks": chunks, "modelId": model_id, "fileName": file_name, "name": name},
            files={"chunk": ("blob", part, "application/octet-stream")},
        ))
    return responses


def test_init_upload_returns_uuid(api):
    response = api.post("/api/custom-models/init-upload")

    assert response.status_code == 200
    uuid.UUID(response.json()["modelId"])


def test_chunked_model_upload_registers_model_and_merges_file(api):
    model_id = api.post("/api/custom-models/init-upload").json()["modelId"]
    data = os.urandom(3000)

    responses = _upload_model(api, model_id, data, chunks=3)

    assert [r.json()["status"] for r in responses] == ["chunk_received", "chunk_received", "completed"]
    models = api.get("/api/custom-models").json()
    assert [(m["modelId"], m["name"], m["fileName"]) for m in models] == [(model_id, "Moja sieć", "net.pt")]
    with open(models[0]["filePath"], "rb") as f:
        assert f.read() == data


def test_model_upload_rejects_unsupported_extension(api):
    response = _upload_model(api, "m1", b"data", file_name="weights.onnx")[0]

    assert response.status_code == 400
    assert response.json() == {"detail": "Dozwolone są tylko pliki .pt lub .pth"}
    assert api.get("/api/custom-models").json() == []


def test_model_upload_missing_form_field_returns_422(api):
    response = api.post(
        "/api/models/upload",
        data={"chunkIndex": 0, "totalChunks": 1, "modelId": "m1", "fileName": "a.pt"},
        files={"chunk": ("blob", b"x", "application/octet-stream")},
    )
    assert response.status_code == 422


def test_delete_model_removes_file_and_record(api):
    model_id = api.post("/api/custom-models/init-upload").json()["modelId"]
    _upload_model(api, model_id, b"weights")
    file_path = api.get("/api/custom-models").json()[0]["filePath"]

    response = api.delete(f"/api/custom-models/{model_id}")

    assert response.json() == {"status": "deleted", "modelId": model_id}
    assert not os.path.exists(file_path)
    assert api.get("/api/custom-models").json() == []


def test_delete_unknown_model_is_idempotent(api):
    assert api.delete("/api/custom-models/missing").status_code == 200


def test_internal_register_rejects_incomplete_payload(api):
    response = api.post("/api/internal/custom-models", json={"modelId": "m1", "name": "x"})
    assert response.status_code == 422


def test_delete_model_is_blocked_only_by_unfinished_tasks(api, fake_task_repository, fake_task_result_store):
    import asyncio

    model_id = api.post("/api/custom-models/init-upload").json()["modelId"]
    _upload_model(api, model_id, b"weights")
    asyncio.run(fake_task_repository.upsert({"id": "t1", "model": f"custom:{model_id}", "status": "queued"}))

    blocked = api.delete(f"/api/custom-models/{model_id}")
    fake_task_result_store.write("t1", {"taskId": "t1", "status": "COMPLETED"})
    allowed = api.delete(f"/api/custom-models/{model_id}")

    assert blocked.status_code == 409
    assert allowed.status_code == 200
    assert api.get("/api/custom-models").json() == []
