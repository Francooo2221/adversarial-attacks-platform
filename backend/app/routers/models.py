import uuid

from fastapi import APIRouter, Depends

from app.dependencies import get_model_service, get_task_service
from app.exceptions.models import ModelInUseError
from app.schemas import RegisterTrainedModel
from app.services.model_service import ModelService
from app.services.task_service import TaskService

router = APIRouter(prefix="/api/custom-models", tags=["custom-models"])


@router.post("/init-upload")
async def init_model_upload():
    return {"modelId": str(uuid.uuid4())}


@router.get("")
async def get_custom_models(service: ModelService = Depends(get_model_service)):
    return await service.list_models()


@router.delete("/{modelId}")
async def delete_custom_model(
    modelId: str,
    service: ModelService = Depends(get_model_service),
    task_service: TaskService = Depends(get_task_service),
):
    if await task_service.is_model_in_use(f"custom:{modelId}"):
        raise ModelInUseError()
    return await service.delete_model(modelId)


internal_router = APIRouter(prefix="/api/internal/custom-models", tags=["internal"])


@internal_router.post("")
async def register_trained_model(payload: RegisterTrainedModel, service: ModelService = Depends(get_model_service)):
    """Wywoływane przez workera po zakończeniu treningu, żeby model pojawił się na liście Custom Models."""
    return await service.register_trained_model(payload)

