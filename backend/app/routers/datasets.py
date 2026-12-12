import os

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.core.config import settings
from app.dependencies import get_dataset_service, get_task_service
from app.exceptions.datasets import DatasetInUseError, DatasetMappingNotFoundError, DatasetNotFoundError
from app.schemas import AbortDataset, PostDataset
from app.services.dataset_service import DatasetService
from app.services.task_service import TaskService

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


@router.post("")
def create_dataset(dataset: PostDataset, service: DatasetService = Depends(get_dataset_service)):
    return service.create(dataset)


@router.get("")
def get_datasets(service: DatasetService = Depends(get_dataset_service)):
    return service.list_all()


@router.delete("/{datasetId}")
async def delete_dataset(
    datasetId: str,
    service: DatasetService = Depends(get_dataset_service),
    task_service: TaskService = Depends(get_task_service),
):
    if await task_service.is_dataset_in_use(datasetId):
        raise DatasetInUseError()
    deleted = service.delete(datasetId)
    if not deleted:
        raise DatasetNotFoundError()
    return {"status": "deleted", "id": datasetId}


@router.post("/{datasetId}/abort")
def abort_dataset(datasetId: str, body: AbortDataset, service: DatasetService = Depends(get_dataset_service)):
    record = service.abort(datasetId, body.error)
    if record is None:
        raise DatasetNotFoundError()
    return record


@router.get("/{datasetId}/mapping")
def download_dataset_mapping(datasetId: str):
    csv_path = os.path.join(settings.DATASETS_MAPPING_DIR, f"{datasetId}_mapping.csv")
    if os.path.exists(csv_path):
        return FileResponse(csv_path, media_type='text/csv', filename=f"{datasetId}_mapping.csv")
    raise DatasetMappingNotFoundError()
