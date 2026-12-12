import pytest

from app.exceptions.tasks import (
    AttackNotAllowedError,
    AttackRequiredError,
    DatasetNotReadyError,
    InvalidAttackParamsError,
    InvalidLimitError,
    InvalidTrainingParamsError,
    TaskNotFoundError,
    UnknownAttackError,
    UnknownDatasetError,
    UnknownModelError,
)
from app.schemas import PostTask


async def test_create_task_evaluate_mode_sends_payload_and_stores_task(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1")

    result = await task_service.create_task(task)

    assert result["status"] == "queued"
    assert result["trainModel"] is True
    assert result["epochs"] == 3
    assert result["learningRate"] == 0.0001
    assert len(fake_queue.sent) == 1
    assert fake_queue.sent[0]["mode"] == "train"
    assert fake_queue.sent[0]["attack"] == "FGSM"


async def test_create_task_custom_model_can_skip_training(
    task_service, fake_dataset_service, fake_queue, fake_custom_model_repository, tmp_path
):
    fake_dataset_service.add("ds1")
    model_file = tmp_path / "model.pt"
    model_file.write_bytes(b"fake")
    await fake_custom_model_repository.upsert({"modelId": "abc", "filePath": str(model_file)})

    task = PostTask(name="Test", model="custom:abc", attack="FGSM", datasetId="ds1", trainModel=False)

    result = await task_service.create_task(task)

    assert result["status"] == "queued"
    assert result["trainModel"] is False
    assert result["epochs"] is None
    assert result["learningRate"] is None
    assert fake_queue.sent[0]["mode"] == "evaluate"
    assert fake_queue.sent[0]["attack"] == "FGSM"


async def test_create_task_unknown_model_raises(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="not-a-model", attack="FGSM", datasetId="ds1")
    with pytest.raises(UnknownModelError):
        await task_service.create_task(task)


async def test_create_task_unknown_dataset_raises(task_service):
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="missing")
    with pytest.raises(UnknownDatasetError):
        await task_service.create_task(task)


async def test_create_task_dataset_not_ready_raises(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1", status="processing")
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1")
    with pytest.raises(DatasetNotReadyError):
        await task_service.create_task(task)


async def test_create_task_requires_attack_for_non_attacked_dataset(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack=None, datasetId="ds1")
    with pytest.raises(AttackRequiredError):
        await task_service.create_task(task)


async def test_create_task_forbids_attack_for_attacked_dataset(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1", isAttacked=True)
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1")
    with pytest.raises(AttackNotAllowedError):
        await task_service.create_task(task)


async def test_create_task_unknown_attack_raises(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="NOT_REAL", datasetId="ds1")
    with pytest.raises(UnknownAttackError):
        await task_service.create_task(task)


async def test_create_task_skips_attack_for_attacked_dataset(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1", isAttacked=True)
    task = PostTask(name="Test", model="resnet18", attack=None, datasetId="ds1")

    result = await task_service.create_task(task)

    assert result["isAttackedDataset"] is True
    assert result["attack"] is None
    assert fake_queue.sent[0]["skipAttack"] is True


async def test_create_task_uses_default_attack_params(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="PGD", datasetId="ds1")

    result = await task_service.create_task(task)

    assert result["attackParams"] == {"epsilon": 0.1, "alpha": 0.01, "num_iter": 20}
    assert fake_queue.sent[0]["attackParams"] == result["attackParams"]


async def test_create_task_merges_custom_attack_params(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="PGD", datasetId="ds1", attackParams={"epsilon": 0.05, "num_iter": 5})

    await task_service.create_task(task)

    params = fake_queue.sent[0]["attackParams"]
    assert params == {"epsilon": 0.05, "alpha": 0.01, "num_iter": 5}
    assert isinstance(params["num_iter"], int)


@pytest.mark.parametrize("attack_params", [
    {"epsilon": 5.0},
    {"epsilon": 0.0},
    {"num_iter": 2.5},
    {"unknown": 1.0},
    {"epsilon": float("inf")},
])
async def test_create_task_invalid_attack_params_raises(attack_params, task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="PGD", datasetId="ds1", attackParams=attack_params)
    with pytest.raises(InvalidAttackParamsError):
        await task_service.create_task(task)


async def test_create_task_attacked_dataset_has_no_attack_params(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1", isAttacked=True)

    result = await task_service.create_task(PostTask(name="Test", model="resnet18", datasetId="ds1"))

    assert result["attackParams"] is None
    assert fake_queue.sent[0]["attackParams"] is None


async def test_create_task_with_training_uses_defaults(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1", trainModel=True)

    result = await task_service.create_task(task)

    assert result["epochs"] == 3
    assert result["learningRate"] == 0.0001
    assert fake_queue.sent[0]["mode"] == "train"
    assert fake_queue.sent[0]["epochs"] == 3


async def test_create_task_defaults_to_fine_tuning(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1")

    result = await task_service.create_task(PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1"))

    assert result["trainingMode"] == "finetune"
    assert fake_queue.sent[0]["trainingMode"] == "finetune"


async def test_create_task_full_training_uses_full_defaults(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1", trainingMode="full")

    result = await task_service.create_task(task)

    assert result["trainingMode"] == "full"
    assert (result["epochs"], result["learningRate"]) == (20, 0.001)
    assert fake_queue.sent[0]["trainingMode"] == "full"


async def test_create_task_full_training_rejects_freeze_layers(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1", trainingMode="full", freezeLayers=5)

    with pytest.raises(InvalidTrainingParamsError):
        await task_service.create_task(task)


async def test_create_task_without_training_has_no_training_mode(
    task_service, fake_dataset_service, fake_custom_model_repository, fake_queue, tmp_path,
):
    fake_dataset_service.add("ds1")
    model_file = tmp_path / "model.pt"
    model_file.write_bytes(b"fake")
    await fake_custom_model_repository.upsert({"modelId": "abc", "filePath": str(model_file)})
    task = PostTask(name="T", model="custom:abc", attack="FGSM", datasetId="ds1", trainingMode="full")

    result = await task_service.create_task(task)

    assert result["trainingMode"] is None
    assert fake_queue.sent[0]["trainingMode"] is None
    assert fake_queue.sent[0]["mode"] == "evaluate"


async def test_create_task_with_training_invalid_epochs_raises(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(
        name="Test", model="resnet18", attack="FGSM", datasetId="ds1",
        trainModel=True, epochs=999, learningRate=0.001,
    )
    with pytest.raises(InvalidTrainingParamsError):
        await task_service.create_task(task)


async def test_create_task_with_training_invalid_learning_rate_raises(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(
        name="Test", model="resnet18", attack="FGSM", datasetId="ds1",
        trainModel=True, epochs=3, learningRate=5.0,
    )
    with pytest.raises(InvalidTrainingParamsError):
        await task_service.create_task(task)


async def test_create_task_unknown_custom_model_raises(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="custom:missing", attack="FGSM", datasetId="ds1")
    with pytest.raises(UnknownModelError):
        await task_service.create_task(task)


async def test_create_task_custom_model_ok_when_file_exists(task_service, fake_dataset_service, fake_custom_model_repository, tmp_path):
    fake_dataset_service.add("ds1")
    model_file = tmp_path / "model.pt"
    model_file.write_bytes(b"fake")
    await fake_custom_model_repository.upsert({"modelId": "abc", "filePath": str(model_file)})

    task = PostTask(name="Test", model="custom:abc", attack="FGSM", datasetId="ds1")
    result = await task_service.create_task(task)

    assert result["status"] == "queued"


async def test_list_tasks_invalid_limit_raises(task_service):
    with pytest.raises(InvalidLimitError):
        await task_service.list_tasks(limit=0)


async def test_get_task_not_found_raises(task_service):
    with pytest.raises(TaskNotFoundError):
        await task_service.get_task("missing")


async def test_delete_task_not_found_raises(task_service):
    with pytest.raises(TaskNotFoundError):
        await task_service.delete_task("missing")


async def test_enrich_merges_result_fields(task_service, fake_dataset_service, fake_task_result_store):
    fake_dataset_service.add("ds1")
    task = PostTask(name="Test", model="resnet18", attack="FGSM", datasetId="ds1")
    created = await task_service.create_task(task)

    fake_task_result_store.write(created["id"], {
        "status": "COMPLETED",
        "progress": 100,
        "clean_accuracy": 80.0,
        "robust_accuracy": 40.0,
        "accuracy": 40.0,
        "epochs": 3,
        "learning_rate": 0.0001,
        "final_loss": 0.12,
        "training_duration_seconds": 12.3,
        "trained_model_name": "Test (wytrenowany)",
        "endTime": "2026-01-01T00:00:00Z",
    })

    enriched = await task_service.get_task(created["id"])

    assert enriched["status"] == "completed"
    assert enriched["cleanAccuracy"] == 80.0
    assert enriched["robustAccuracy"] == 40.0
    assert enriched["finalLoss"] == 0.12
    assert enriched["trainingDurationSeconds"] == 12.3
    assert enriched["trainedModelName"] == "Test (wytrenowany)"


async def test_create_task_sends_freeze_layers_when_training(task_service, fake_dataset_service, fake_queue):
    fake_dataset_service.add("ds1")

    result = await task_service.create_task(PostTask(name="T", model="resnet18", attack="FGSM", datasetId="ds1", freezeLayers=10))

    assert fake_queue.sent[0]["freezeLayers"] == 10
    assert result["freezeLayers"] == 10


async def test_create_task_rejects_freezing_all_catalog_model_layers(task_service, fake_dataset_service):
    fake_dataset_service.add("ds1")
    task = PostTask(name="T", model="resnet18", attack="FGSM", datasetId="ds1", freezeLayers=21)

    with pytest.raises(InvalidTrainingParamsError):
        await task_service.create_task(task)


async def test_create_task_rejects_freezing_all_trained_model_layers(task_service, fake_dataset_service, fake_custom_model_repository, tmp_path):
    fake_dataset_service.add("ds1")
    model_file = tmp_path / "model.pt"
    model_file.write_bytes(b"fake")
    await fake_custom_model_repository.upsert({"modelId": "abc", "filePath": str(model_file), "layerCount": 5})
    task = PostTask(name="T", model="custom:abc", attack="FGSM", datasetId="ds1", trainModel=True, freezeLayers=5)

    with pytest.raises(InvalidTrainingParamsError):
        await task_service.create_task(task)


async def test_create_task_passes_freeze_layers_for_uploaded_model_without_layer_count(
    task_service, fake_dataset_service, fake_custom_model_repository, fake_queue, tmp_path,
):
    fake_dataset_service.add("ds1")
    model_file = tmp_path / "model.pt"
    model_file.write_bytes(b"fake")
    await fake_custom_model_repository.upsert({"modelId": "abc", "filePath": str(model_file)})

    await task_service.create_task(PostTask(name="T", model="custom:abc", attack="FGSM", datasetId="ds1", trainModel=True, freezeLayers=500))

    assert fake_queue.sent[0]["freezeLayers"] == 500


async def test_create_task_ignores_freeze_layers_without_training(task_service, fake_dataset_service, fake_custom_model_repository, fake_queue, tmp_path):
    fake_dataset_service.add("ds1")
    model_file = tmp_path / "model.pt"
    model_file.write_bytes(b"fake")
    await fake_custom_model_repository.upsert({"modelId": "abc", "filePath": str(model_file), "layerCount": 5})

    await task_service.create_task(PostTask(name="T", model="custom:abc", attack="FGSM", datasetId="ds1", freezeLayers=3))

    assert fake_queue.sent[0]["freezeLayers"] is None


async def test_create_task_stores_model_name(
    task_service, fake_dataset_service, fake_custom_model_repository, tmp_path
):
    fake_dataset_service.add("ds1")
    model_file = tmp_path / "model.pt"
    model_file.write_bytes(b"fake")
    await fake_custom_model_repository.upsert({"modelId": "abc", "name": "Moja sieć", "filePath": str(model_file)})

    custom = await task_service.create_task(PostTask(name="T", model="custom:abc", attack="FGSM", datasetId="ds1", trainModel=False))
    builtin = await task_service.create_task(PostTask(name="T", model="resnet18", attack="FGSM", datasetId="ds1"))

    assert custom["modelName"] == "Moja sieć"
    assert builtin["modelName"] == "ResNet-18"


async def test_model_is_in_use_only_while_task_is_unfinished(task_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t1", "model": "custom:m1", "status": "queued"})
    assert await task_service.is_model_in_use("custom:m1")

    fake_task_result_store.write("t1", {"taskId": "t1", "status": "RUNNING", "progress": 10})
    assert await task_service.is_model_in_use("custom:m1")

    for status in ("COMPLETED", "FAILED", "CANCELLED"):
        fake_task_result_store.write("t1", {"taskId": "t1", "status": status})
        assert not await task_service.is_model_in_use("custom:m1")


async def test_model_is_not_in_use_by_tasks_with_other_models(task_service, fake_task_repository):
    await fake_task_repository.upsert({"id": "t1", "model": "custom:other", "status": "queued"})

    assert not await task_service.is_model_in_use("custom:m1")


async def test_dataset_is_in_use_only_while_task_is_unfinished(task_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t1", "datasetId": "ds1", "status": "queued"})
    assert await task_service.is_dataset_in_use("ds1")

    fake_task_result_store.write("t1", {"taskId": "t1", "status": "RUNNING", "progress": 10})
    assert await task_service.is_dataset_in_use("ds1")

    for status in ("COMPLETED", "FAILED", "CANCELLED"):
        fake_task_result_store.write("t1", {"taskId": "t1", "status": status})
        assert not await task_service.is_dataset_in_use("ds1")
