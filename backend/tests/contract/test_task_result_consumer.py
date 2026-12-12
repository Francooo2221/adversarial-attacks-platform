import pytest

from app.services.task_service import STATUS_MAP
from tests.contract.conftest import example_names, load_example

RESULT_TO_TASK_FIELDS = {
    "progress": "progress",
    "images_processed": "imagesProcessed",
    "samples_tested": "totalImages",
    "accuracy": "accuracy",
    "clean_accuracy": "cleanAccuracy",
    "robust_accuracy": "robustAccuracy",
    "attack_success_rate": "attackSuccessRate",
    "endTime": "endTime",
    "phase": "phase",
    "epoch": "epoch",
    "total_epochs": "totalEpochs",
    "loss": "loss",
    "final_loss": "finalLoss",
    "training_duration_seconds": "trainingDurationSeconds",
    "trained_model_name": "trainedModelName",
}


@pytest.mark.parametrize("name", example_names("task_result_"))
async def test_enrich_maps_every_result_field(name, task_service, fake_task_repository, fake_task_result_store):
    result = load_example(name)
    task_id = result["taskId"]
    await fake_task_repository.upsert({"id": task_id, "status": "queued", "progress": 0})
    fake_task_result_store.write(task_id, result)

    task = await task_service.get_task(task_id)

    assert task["status"] == STATUS_MAP[result["status"]]
    for result_field, task_field in RESULT_TO_TASK_FIELDS.items():
        if result_field in result:
            assert task[task_field] == result[result_field], f"{result_field} -> {task_field}"
    if result["status"] == "FAILED":
        assert task["error"] == result["error"]


@pytest.mark.parametrize("name", example_names("task_result_completed"))
async def test_report_is_generated_from_completed_result(name, report_service, fake_task_repository, fake_task_result_store):
    result = load_example(name)
    task_id = result["taskId"]
    await fake_task_repository.upsert({"id": task_id})
    fake_task_result_store.write(task_id, result)

    report = await report_service.generate_and_store(task_id)
    pdf = await report_service.get_report_pdf(task_id)

    assert report["robustAccuracy"] == result["robust_accuracy"]
    assert report["cleanAccuracy"] == result["clean_accuracy"]
    assert report["epochs"] == result.get("epochs")
    assert pdf.startswith(b"%PDF")
