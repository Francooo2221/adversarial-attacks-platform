import pytest

from worker import worker


@pytest.fixture
def calls(monkeypatch):
    recorded = []
    monkeypatch.setattr(worker, "run_training", lambda payload: recorded.append(("train", payload)))
    monkeypatch.setattr(worker, "run_evaluation", lambda payload: recorded.append(("evaluate", payload)))
    return recorded


def test_train_mode_runs_training(calls):
    worker.execute_task({"taskId": "t1", "mode": "train"})

    assert calls == [("train", {"taskId": "t1", "mode": "train"})]


def test_evaluate_mode_runs_evaluation(calls):
    worker.execute_task({"taskId": "t1", "mode": "evaluate"})

    assert [kind for kind, _ in calls] == ["evaluate"]


def test_missing_mode_defaults_to_evaluation(calls):
    worker.execute_task({"taskId": "t1"})

    assert [kind for kind, _ in calls] == ["evaluate"]


def test_actor_listens_on_worker_queue_without_retries():
    assert worker.execute_task.queue_name == "worker_queue"
    assert worker.execute_task.options["max_retries"] == 0
