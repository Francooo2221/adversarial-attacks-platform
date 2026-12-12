import json
import uuid

import pika
import pytest
from dramatiq.brokers.rabbitmq import RabbitmqBroker
from fastapi.testclient import TestClient
from pymongo import MongoClient
from testcontainers.community.mongodb import MongoDbContainer
from testcontainers.community.rabbitmq import RabbitMqContainer

from app import database
from app.app import app
from app.dependencies import get_dataset_service, get_model_service, get_report_service, get_task_service
from app.queue import execute_task
from app.repositories.chunk_store import ChunkStore
from app.repositories.custom_model_repository import custom_model_repository
from app.repositories.task_repository import task_repository
from app.repositories.task_result_store import task_result_store
from app.services.dataset_service import DatasetService
from app.services.model_service import ModelService
from app.services.report_service import ReportService
from app.services.task_service import TaskService

WORKER_QUEUE = execute_task.queue_name


@pytest.fixture(scope="session")
def mongo_url():
    with MongoDbContainer("mongo:7") as mongo:
        yield mongo.get_connection_url()


@pytest.fixture(scope="session")
def rabbitmq_url():
    with RabbitMqContainer("rabbitmq:3.12-management") as rabbit:
        host = rabbit.get_container_host_ip()
        port = rabbit.get_exposed_port(rabbit.port)
        yield f"amqp://guest:guest@{host}:{port}/%2f"


@pytest.fixture
def mongo_db_name(mongo_url, monkeypatch):
    name = f"test_{uuid.uuid4().hex[:12]}"
    monkeypatch.setenv("MONGO_URL", mongo_url)
    monkeypatch.setenv("MONGO_DB", name)
    yield name
    with MongoClient(mongo_url) as client:
        client.drop_database(name)


@pytest.fixture
def mongo(mongo_url, mongo_db_name):
    with MongoClient(mongo_url) as client:
        yield client[mongo_db_name]


@pytest.fixture
async def connected_db(mongo_db_name):
    await database.connect_db()
    yield
    await database.close_db()


@pytest.fixture
def rabbit_broker(rabbitmq_url):
    broker = RabbitmqBroker(url=rabbitmq_url)
    original_broker = execute_task.broker
    broker.declare_actor(execute_task)
    broker.declare_queue(WORKER_QUEUE, ensure=True)
    broker.flush(WORKER_QUEUE)
    execute_task.broker = broker
    yield broker
    execute_task.broker = original_broker
    broker.flush(WORKER_QUEUE)
    broker.close()


@pytest.fixture
def queued_messages(rabbitmq_url):
    def _drain() -> list[dict]:
        connection = pika.BlockingConnection(pika.URLParameters(rabbitmq_url))
        messages = []
        try:
            channel = connection.channel()
            while True:
                method, _, body = channel.basic_get(WORKER_QUEUE, auto_ack=True)
                if method is None:
                    break
                messages.append(json.loads(body))
        finally:
            connection.close()
        return messages

    return _drain


@pytest.fixture
def integration_api(mongo_db_name, rabbit_broker):
    dataset_service = DatasetService(ChunkStore())
    model_service = ModelService(custom_model_repository, ChunkStore())
    task_service = TaskService(task_repository, custom_model_repository, dataset_service, task_result_store, execute_task)
    report_service = ReportService(task_repository, task_result_store, custom_model_repository)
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
