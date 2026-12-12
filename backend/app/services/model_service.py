import os
import shutil
from datetime import datetime, timezone

from app.core.config import settings
from app.exceptions.models import ModelMergeError, UnsupportedModelFileError
from app.exceptions.uploads import ChunkWriteError, FileSizeLimitExceededError
from app.repositories.chunk_store import ChunkStore
from app.repositories.custom_model_repository import CustomModelRepository


class ModelService:
    def __init__(self, custom_model_repository: CustomModelRepository, chunk_store: ChunkStore):
        self._models = custom_model_repository
        self._chunks = chunk_store

    async def handle_chunk_upload(self, chunk_index: int, total_chunks: int, model_id: str, file_name: str, name: str, chunk_file) -> dict:
        if total_chunks > settings.MAX_UPLOAD_CHUNKS_MODEL:
            raise FileSizeLimitExceededError()
        if chunk_index == 0:
            ext = os.path.splitext(file_name)[1].lower()
            if ext not in settings.MODEL_FILE_EXTENSIONS:
                raise UnsupportedModelFileError()

        chunk_dir = os.path.join(settings.TEMP_DIR, f"model_{model_id}")
        try:
            self._chunks.save_chunk(chunk_dir, chunk_index, chunk_file)
        except Exception as e:
            raise ChunkWriteError(str(e))

        if self._chunks.is_complete(chunk_dir, total_chunks):
            await self._merge_chunks(chunk_dir, file_name, total_chunks, model_id, name)
            return {"status": "completed", "message": f"Model {name} został zapisany."}

        return {"status": "chunk_received", "chunkIndex": chunk_index}

    async def _merge_chunks(self, chunk_dir: str, file_name: str, total_chunks: int, model_id: str, name: str) -> None:
        final_path = os.path.join(settings.MODELS_DIR, f"{model_id}_{file_name}")
        try:
            with open(final_path, "wb") as final_file:
                for i in range(total_chunks):
                    chunk_path = os.path.join(chunk_dir, str(i))
                    with open(chunk_path, "rb") as source_file:
                        shutil.copyfileobj(source_file, final_file)
            shutil.rmtree(chunk_dir)

            new_model = {
                "modelId": model_id,
                "name": name,
                "fileName": file_name,
                "filePath": final_path,
                "uploadedAt": datetime.now(timezone.utc).isoformat()
            }
            await self._models.upsert(new_model)
        except Exception as e:
            print(e)
            raise ModelMergeError(str(e))

    async def list_models(self) -> list[dict]:
        return await self._models.list_all()

    async def register_trained_model(self, payload) -> dict:
        new_model = {
            "modelId": payload.modelId,
            "name": payload.name,
            "fileName": payload.fileName,
            "filePath": payload.filePath,
            "layerCount": payload.layerCount,
            "uploadedAt": datetime.now(timezone.utc).isoformat(),
        }
        await self._models.upsert(new_model)
        return {"status": "registered", "modelId": payload.modelId}

    async def delete_model(self, model_id: str) -> dict:
        model = await self._models.find_by_id(model_id)
        if model and model.get("filePath") and os.path.exists(model["filePath"]):
            os.remove(model["filePath"])
        await self._models.delete(model_id)
        return {"status": "deleted", "modelId": model_id}
