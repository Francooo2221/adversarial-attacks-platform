from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.dependencies import get_dataset_service, get_model_service
from app.services.dataset_service import DatasetService
from app.services.model_service import ModelService

router = APIRouter(prefix="/api", tags=["uploads"])


@router.post("/upload")
def upload_chunk(
    chunkIndex: int = Form(...),
    totalChunks: int = Form(...),
    uploadId: str = Form(...),
    fileName: str = Form(...),
    chunk: UploadFile = File(...),
    service: DatasetService = Depends(get_dataset_service),
):
    return service.handle_chunk_upload(chunkIndex, totalChunks, uploadId, fileName, chunk.file)


@router.post("/models/upload")
async def upload_model_chunk(
    chunkIndex: int = Form(...),
    totalChunks: int = Form(...),
    modelId: str = Form(...),
    fileName: str = Form(...),
    name: str = Form(...),
    chunk: UploadFile = File(...),
    service: ModelService = Depends(get_model_service),
):
    return await service.handle_chunk_upload(chunkIndex, totalChunks, modelId, fileName, name, chunk.file)
