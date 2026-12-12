import json
import os

from app.core.config import settings


class TaskResultStore:
    def read(self, task_id: str) -> dict | None:
        result_path = self._path(task_id)
        if not os.path.exists(result_path):
            return None
        try:
            with open(result_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return None

    def write(self, task_id: str, result: dict) -> None:
        with open(self._path(task_id), "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

    def _path(self, task_id: str) -> str:
        return os.path.join(settings.RESULTS_DIR, f"{task_id}.json")


task_result_store = TaskResultStore()
