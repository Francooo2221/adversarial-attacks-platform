import os

import dramatiq
from dramatiq.brokers.rabbitmq import RabbitmqBroker

from evaluation import run_evaluation
from training import run_training

broker = RabbitmqBroker(url=os.environ.get("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/%2f"))
dramatiq.set_broker(broker)

TASK_TIME_LIMIT_MS = int(os.environ.get("WORKER_TASK_TIME_LIMIT_MS", 6 * 60 * 60 * 1000))


@dramatiq.actor(queue_name="worker_queue", time_limit=TASK_TIME_LIMIT_MS, max_retries=0)
def execute_task(payload: dict) -> None:
    if payload.get("mode") == "train":
        run_training(payload)
    else:
        run_evaluation(payload)
