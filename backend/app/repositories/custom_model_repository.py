from app.database import get_collection

COLLECTION_NAME = "custom_models"


class CustomModelRepository:
    def _collection(self):
        return get_collection(COLLECTION_NAME)

    async def upsert(self, model: dict) -> None:
        await self._collection().replace_one({"modelId": model["modelId"]}, model, upsert=True)

    async def find_by_id(self, model_id: str) -> dict | None:
        return await self._collection().find_one({"modelId": model_id})

    async def list_all(self) -> list[dict]:
        cursor = self._collection().find({}, {"_id": 0}).sort("uploadedAt", 1)
        return await cursor.to_list(length=1000)

    async def delete(self, model_id: str) -> None:
        await self._collection().delete_one({"modelId": model_id})


custom_model_repository = CustomModelRepository()
