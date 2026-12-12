import requests

from config import BACKEND_URL


def register_trained_model(model_id: str, name: str, file_name: str, file_path: str, layer_count: int | None = None) -> None:
    try:
        response = requests.post(
            f"{BACKEND_URL}/api/internal/custom-models",
            json={"modelId": model_id, "name": name, "fileName": file_name, "filePath": file_path, "layerCount": layer_count},
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"[WORKER-TRAIN] Nie udało się zarejestrować modelu w backendzie: {e}")


def is_task_cancelled(task_id: str) -> bool:
    try:
        response = requests.get(f"{BACKEND_URL}/api/internal/tasks/{task_id}/cancelled", timeout=5)
        response.raise_for_status()
        return bool(response.json().get("cancelled", False))
    except requests.RequestException as e:
        print(f"[WORKER] Nie udało się sprawdzić statusu anulowania zadania {task_id}: {e}")
        return False
