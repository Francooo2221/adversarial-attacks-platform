import json
import os
import time

import dramatiq
import pytest
import torch
from dramatiq.brokers.rabbitmq import RabbitmqBroker
from testcontainers.community.rabbitmq import RabbitMqContainer

import backend_client
from config import RESULTS_DIR
from tests.conftest import TinyBackbone
from worker import worker

WORKER_QUEUE = worker.execute_task.queue_name


@pytest.fixture(scope="session")
def rabbitmq_url():
    with RabbitMqContainer("rabbitmq:3.12-management") as rabbit:
        host = rabbit.get_container_host_ip()
        port = rabbit.get_exposed_port(rabbit.port)
        yield f"amqp://guest:guest@{host}:{port}/%2f"


@pytest.fixture
def broker(rabbitmq_url):
    broker = RabbitmqBroker(url=rabbitmq_url)
    original_broker = worker.execute_task.broker
    broker.declare_actor(worker.execute_task)
    broker.declare_queue(WORKER_QUEUE, ensure=True)
    broker.flush(WORKER_QUEUE)
    worker.execute_task.broker = broker

    consumer = dramatiq.Worker(broker, worker_threads=1, worker_timeout=100)
    consumer.start()
    yield broker
    consumer.stop()
    worker.execute_task.broker = original_broker
    broker.flush(WORKER_QUEUE)
    broker.close()


@pytest.fixture
def publish(broker):
    def _publish(payload: dict) -> None:
        broker.enqueue(dramatiq.Message(
            queue_name=WORKER_QUEUE, actor_name="execute_task", args=(payload,), kwargs={}, options={},
        ))

    return _publish


@pytest.fixture
def backend(httpserver, monkeypatch):
    monkeypatch.setattr(backend_client, "BACKEND_URL", httpserver.url_for("").rstrip("/"))
    httpserver.expect_request("/api/internal/custom-models", method="POST").respond_with_json({"status": "registered"})
    return httpserver


@pytest.fixture
def custom_model_file(tmp_path):
    path = tmp_path / "custom_model.pt"
    torch.save(TinyBackbone(num_classes=2), path)
    return str(path)


@pytest.fixture
def integration_dataset(tmp_path, dataset_dir_factory):
    root = tmp_path / "dataset"
    dataset_dir_factory(root, {"train": {"cat": 3, "dog": 3}, "test": {"cat": 2, "dog": 2}})
    return str(root)


def wait_for_final_result(task_id: str, timeout: float = 120.0) -> dict:
    path = os.path.join(RESULTS_DIR, f"{task_id}.json")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with open(path, encoding="utf-8") as f:
                result = json.load(f)
            if result.get("status") in ("COMPLETED", "FAILED"):
                return result
        except (OSError, json.JSONDecodeError):
            pass
        time.sleep(0.2)
    raise TimeoutError(f"Brak końcowego wyniku zadania {task_id} po {timeout}s")
