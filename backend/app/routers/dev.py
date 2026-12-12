import os
import random
import uuid
from datetime import datetime, timezone

import numpy as np
from fastapi import APIRouter, Depends
from PIL import Image

from app.core.config import settings
from app.core.constants import AVAILABLE_ATTACKS, AVAILABLE_MODELS
from app.dependencies import get_report_service, get_task_service
from app.repositories.task_repository import task_repository
from app.repositories.task_result_store import task_result_store
from app.services.report_service import ReportService
from app.services.task_service import TaskService


router = APIRouter(prefix="/api/dev", tags=["dev"])


def _generate_fake_image_pair(original_path: str, attacked_path: str, size: int = 224):
    rng = np.random.default_rng()
    base = rng.integers(low=40, high=215, size=(size, size, 3), dtype=np.uint8)

    xx, yy = np.meshgrid(np.arange(size), np.arange(size))
    circle_mask = (xx - size // 2) ** 2 + (yy - size // 2) ** 2 < (size // 3) ** 2
    base[circle_mask] = [200, 90, 90]

    noise = rng.normal(loc=0, scale=10, size=(size, size, 3))
    attacked = np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    Image.fromarray(base, mode="RGB").save(original_path)
    Image.fromarray(attacked, mode="RGB").save(attacked_path)


@router.post("/seed-fake-task")
async def seed_fake_task(
    report_service: ReportService = Depends(get_report_service),
    task_service: TaskService = Depends(get_task_service),
):
    """It's fake ended task"""
    task_id = f"fake-{uuid.uuid4().hex[:8]}"
    model_name = random.choice(list(AVAILABLE_MODELS))
    attack_type = random.choice(list(AVAILABLE_ATTACKS))

    samples_tested = random.randint(50, 200)
    successful_attacks = random.randint(0, samples_tested)
    attack_success_rate = round(successful_attacks / samples_tested * 100, 1)
    accuracy = round(100 - attack_success_rate, 1)
    start_time = datetime.now(timezone.utc)

    new_task = {
        'id': task_id,
        'name': f"[FAKE] {AVAILABLE_ATTACKS[attack_type]['name']} / {AVAILABLE_MODELS[model_name]['name']}",
        'model': model_name,
        'attack': attack_type,
        'attackType': AVAILABLE_ATTACKS[attack_type]['name'],
        'datasetId': 'fake-dataset',
        'datasetPath': '',
        'splitMethod': '',
        'status': 'queued',
        'progress': 0,
        'startTime': start_time.isoformat()
    }
    await task_repository.upsert(new_task)

    output_dir = os.path.join(settings.RESULTS_DIR, f"attack_{task_id}")
    os.makedirs(output_dir, exist_ok=True)
    original_path = os.path.join(output_dir, "example_original.png")
    attacked_path = os.path.join(output_dir, "example_attacked.png")
    _generate_fake_image_pair(original_path, attacked_path)

    result_data = {
        "taskId": task_id,
        "status": "COMPLETED",
        "model": model_name,
        "attack_type": AVAILABLE_ATTACKS[attack_type]["name"],
        "samples_tested": samples_tested,
        "images_processed": samples_tested,
        "progress": 100,
        "successful_attacks": successful_attacks,
        "attack_success_rate": attack_success_rate,
        "accuracy": accuracy,
        "example_original_path": original_path,
        "example_attacked_path": attacked_path,
        "endTime": datetime.now(timezone.utc).isoformat()
    }
    task_result_store.write(task_id, result_data)

    await report_service.generate_and_store(task_id)

    return await task_service.get_task(task_id)
