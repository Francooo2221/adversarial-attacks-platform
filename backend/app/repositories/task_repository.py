from app.database import get_collection

COLLECTION_NAME = "tasks"


class TaskRepository:
    def _collection(self):
        return get_collection(COLLECTION_NAME)

    async def upsert(self, task: dict) -> None:
        await self._collection().replace_one({"id": task["id"]}, task, upsert=True)

    async def find_by_id(self, task_id: str) -> dict | None:
        return await self._collection().find_one({"id": task_id}, {"_id": 0})

    async def find_report(self, task_id: str) -> dict | None:
        task = await self._collection().find_one({"id": task_id}, {"_id": 0, "report": 1})
        return task.get("report") if task else None

    async def list_all(self, limit: int | None = None) -> list[dict]:
        cursor = self._collection().find({}, {"_id": 0})
        if limit:
            cursor = cursor.limit(limit)
        return await cursor.to_list(length=limit or 1000)

    async def set_report(self, task_id: str, report: dict) -> bool:
        result = await self._collection().update_one({"id": task_id}, {"$set": {"report": report}})
        return result.matched_count > 0

    async def delete(self, task_id: str) -> bool:
        result = await self._collection().delete_one({"id": task_id})
        return result.deleted_count > 0

    async def request_cancel(self, task_id: str) -> bool:
        result = await self._collection().update_one({"id": task_id}, {"$set": {"cancelRequested": True}})
        return result.matched_count > 0

    async def is_cancel_requested(self, task_id: str) -> bool:
        task = await self._collection().find_one({"id": task_id}, {"_id": 0, "cancelRequested": 1})
        return bool(task and task.get("cancelRequested"))

    async def find_by_dataset(self, dataset_id: str) -> list[dict]:
        cursor = self._collection().find({"datasetId": dataset_id}, {"_id": 0})
        return await cursor.to_list(length=None)

    async def find_by_model(self, model_ref: str) -> list[dict]:
        cursor = self._collection().find({"model": model_ref}, {"_id": 0})
        return await cursor.to_list(length=None)


task_repository = TaskRepository()
