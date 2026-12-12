import json
import os

from config import RESULTS_DIR


def write_result(task_id: str, data: dict) -> None:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    path = os.path.join(RESULTS_DIR, f"{task_id}.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=4)
