from app.queue import execute_task
from app.repositories.chunk_store import chunk_store
from app.repositories.custom_model_repository import custom_model_repository
from app.repositories.task_repository import task_repository
from app.repositories.task_result_store import task_result_store
from app.services.dataset_service import DatasetService
from app.services.model_service import ModelService
from app.services.report_service import ReportService
from app.services.task_service import TaskService

dataset_service = DatasetService(chunk_store)
model_service = ModelService(custom_model_repository, chunk_store)
report_service = ReportService(task_repository, task_result_store, custom_model_repository)
task_service = TaskService(
    task_repository,
    custom_model_repository,
    dataset_service,
    task_result_store,
    execute_task,
)


def get_dataset_service() -> DatasetService:
    return dataset_service


def get_model_service() -> ModelService:
    return model_service


def get_report_service() -> ReportService:
    return report_service


def get_task_service() -> TaskService:
    return task_service
