import pytest

from app.repositories.custom_model_repository import custom_model_repository
from app.repositories.task_repository import task_repository

pytestmark = pytest.mark.integration


async def test_task_upsert_is_idempotent_and_replaces_document(connected_db, mongo):
    await task_repository.upsert({"id": "t1", "status": "queued"})
    await task_repository.upsert({"id": "t1", "status": "running"})

    assert mongo.tasks.count_documents({}) == 1
    assert await task_repository.find_by_id("t1") == {"id": "t1", "status": "running"}


async def test_task_queries_never_expose_mongo_id(connected_db):
    await task_repository.upsert({"id": "t1", "name": "A"})

    found = await task_repository.find_by_id("t1")
    listed = await task_repository.list_all()

    assert "_id" not in found
    assert all("_id" not in t for t in listed)


async def test_upsert_does_not_mutate_input_with_object_id(connected_db):
    task = {"id": "t1"}
    await task_repository.upsert(task)

    assert task == {"id": "t1"}


async def test_task_list_respects_limit(connected_db):
    for i in range(5):
        await task_repository.upsert({"id": f"t{i}"})

    assert len(await task_repository.list_all()) == 5
    assert len(await task_repository.list_all(limit=2)) == 2


async def test_set_report_and_find_report(connected_db):
    await task_repository.upsert({"id": "t1"})

    assert await task_repository.set_report("t1", {"accuracy": 10.0}) is True
    assert await task_repository.find_report("t1") == {"accuracy": 10.0}
    assert await task_repository.set_report("missing", {"accuracy": 10.0}) is False
    assert await task_repository.find_report("missing") is None


async def test_task_delete_reports_whether_document_existed(connected_db):
    await task_repository.upsert({"id": "t1"})

    assert await task_repository.delete("t1") is True
    assert await task_repository.delete("t1") is False
    assert await task_repository.find_by_id("t1") is None


async def test_custom_models_are_listed_by_upload_time_without_mongo_id(connected_db):
    await custom_model_repository.upsert({"modelId": "late", "uploadedAt": "2026-10-12T12:00:00+00:00"})
    await custom_model_repository.upsert({"modelId": "early", "uploadedAt": "2026-10-12T08:00:00+00:00"})

    listed = await custom_model_repository.list_all()

    assert [m["modelId"] for m in listed] == ["early", "late"]
    assert all("_id" not in m for m in listed)


async def test_custom_model_delete(connected_db):
    await custom_model_repository.upsert({"modelId": "m1", "filePath": "/x.pt"})

    await custom_model_repository.delete("m1")

    assert await custom_model_repository.find_by_id("m1") is None
