import os

from app.core.config import settings
from app.repositories.task_result_store import TaskResultStore


def test_read_missing_result_returns_none():
    assert TaskResultStore().read("missing") is None


def test_write_then_read_roundtrip():
    store = TaskResultStore()
    store.write("t1", {"status": "COMPLETED", "accuracy": 12.5})

    assert store.read("t1") == {"status": "COMPLETED", "accuracy": 12.5}


def test_corrupted_result_file_is_treated_as_missing():
    with open(os.path.join(settings.RESULTS_DIR, "t1.json"), "w", encoding="utf-8") as f:
        f.write('{"status": "RUNN')

    assert TaskResultStore().read("t1") is None
