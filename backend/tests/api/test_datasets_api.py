import csv
import io

from tests.api.conftest import build_zip, create_ready_dataset, upload_dataset_chunks


def test_create_dataset_returns_processing_record(api):
    response = api.post("/api/datasets", json={"name": "Nowy", "splitMethod": "auto", "splitConfig": {}})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "processing"
    assert body["name"] == "Nowy"
    assert body["datasetId"]


def test_create_dataset_without_name_returns_422(api):
    assert api.post("/api/datasets", json={"splitMethod": "auto"}).status_code == 422


def test_list_datasets_contains_created_dataset(api):
    dataset_id = api.post("/api/datasets", json={"name": "A"}).json()["datasetId"]

    datasets = api.get("/api/datasets").json()

    assert [d["datasetId"] for d in datasets] == [dataset_id]


def test_chunked_upload_in_reverse_order_makes_dataset_ready(api):
    dataset_id = api.post("/api/datasets", json={
        "name": "Chunki", "splitMethod": "auto", "splitConfig": {"trainRatio": 60, "valRatio": 20, "testRatio": 20},
    }).json()["datasetId"]
    zip_bytes = build_zip({f"{cls}/img{i}.jpg": b"x" * 200 for cls in ("cat", "dog") for i in range(5)})

    responses = upload_dataset_chunks(api, dataset_id, zip_bytes, chunks=3, order=[2, 1, 0])

    assert [r.json()["status"] for r in responses] == ["chunk_received", "chunk_received", "completed"]
    dataset = next(d for d in api.get("/api/datasets").json() if d["datasetId"] == dataset_id)
    assert dataset["status"] == "ready"


def test_upload_of_zip_without_images_marks_dataset_failed(api):
    dataset_id = api.post("/api/datasets", json={
        "name": "Pusty", "splitMethod": "auto", "splitConfig": {"trainRatio": 60, "valRatio": 20, "testRatio": 20},
    }).json()["datasetId"]

    response = upload_dataset_chunks(api, dataset_id, build_zip({"readme.txt": b"brak zdjec"}))[0]

    assert response.json()["status"] == "failed"
    dataset = api.get("/api/datasets").json()[0]
    assert dataset["status"] == "failed"
    assert dataset["error"]


def test_mapping_csv_lists_every_image_with_split(api):
    dataset_id = create_ready_dataset(api)

    response = api.get(f"/api/datasets/{dataset_id}/mapping")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0] == ["filename", "split"]
    assert len(rows) - 1 == 10
    assert {split for _, split in rows[1:]} <= {"train", "val", "test"}


def test_mapping_for_unknown_dataset_returns_404(api):
    response = api.get("/api/datasets/missing/mapping")

    assert response.status_code == 404
    assert response.json() == {"detail": "Mapping not found"}


def test_abort_marks_dataset_failed(api):
    dataset_id = api.post("/api/datasets", json={"name": "Przerwany", "splitMethod": "auto"}).json()["datasetId"]

    response = api.post(f"/api/datasets/{dataset_id}/abort", json={"error": "Przerwano wysyłanie"})

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["error"] == "Przerwano wysyłanie"


def test_abort_unknown_dataset_returns_404(api):
    assert api.post("/api/datasets/nieistniejacy/abort", json={}).status_code == 404


def test_delete_dataset_is_blocked_only_by_unfinished_tasks(api, fake_task_repository, fake_task_result_store):
    import asyncio

    dataset_id = create_ready_dataset(api)
    asyncio.run(fake_task_repository.upsert({"id": "t1", "datasetId": dataset_id, "status": "queued"}))

    blocked = api.delete(f"/api/datasets/{dataset_id}")
    fake_task_result_store.write("t1", {"taskId": "t1", "status": "COMPLETED"})
    allowed = api.delete(f"/api/datasets/{dataset_id}")

    assert blocked.status_code == 409
    assert allowed.status_code == 200
    assert all(d["datasetId"] != dataset_id for d in api.get("/api/datasets").json())
