import os

import dramatiq
from dramatiq.brokers.rabbitmq import RabbitmqBroker

rabbitmq_broker = RabbitmqBroker(url=os.environ.get("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/%2f"))
dramatiq.set_broker(rabbitmq_broker)


@dramatiq.actor(queue_name="worker_queue")
def execute_task(task_data: dict) -> None:
    ...

