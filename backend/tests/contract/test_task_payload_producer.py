import os

import pytest

from app.core.config import settings
from app.core.constants import AVAILABLE_ATTACKS
from app.schemas import PostTask


async def test_evaluate_payload_matches_contract(task_service, fake_dataset_service, fake_queue, task_payload_validator):
    fake_dataset_service.add("ds1")

    await task_service.create_task(PostTask(name="Eval", model="resnet18", attack="FGSM", datasetId="ds1"))

    task_payload_validator.validate(fake_queue.sent[0])


async def test_train_payload_matches_contract(task_service, fake_dataset_service, fake_queue, task_payload_validator):
    fake_dataset_service.add("ds1")

    await task_service.create_task(PostTask(
        name="Train", model="resnet18", attack="PGD", datasetId="ds1", trainModel=True, epochs=2, learningRate=0.001,
    ))

    payload = fake_queue.sent[0]
    task_payload_validator.validate(payload)
    assert payload["mode"] == "train"


async def test_train_payload_with_defaults_matches_contract(task_service, fake_dataset_service, fake_queue, task_payload_validator):
    fake_dataset_service.add("ds1")

    await task_service.create_task(PostTask(name="Train", model="resnet18", attack="PGD", datasetId="ds1", trainModel=True))

    task_payload_validator.validate(fake_queue.sent[0])


async def test_full_training_payload_matches_contract(task_service, fake_dataset_service, fake_queue, task_payload_validator):
    fake_dataset_service.add("ds1")

    await task_service.create_task(PostTask(name="Full", model="resnet18", attack="PGD", datasetId="ds1", trainingMode="full"))

    payload = fake_queue.sent[0]
    task_payload_validator.validate(payload)
    assert payload["trainingMode"] == "full"


async def test_attacked_dataset_payload_matches_contract(task_service, fake_dataset_service, fake_queue, task_payload_validator):
    fake_dataset_service.add("ds-att", isAttacked=True, splitMethod="manual")

    await task_service.create_task(PostTask(name="Attacked", model="resnet18", datasetId="ds-att"))

    payload = fake_queue.sent[0]
    task_payload_validator.validate(payload)
    assert payload["skipAttack"] is True


async def test_custom_model_payload_matches_contract(
    task_service, fake_dataset_service, fake_custom_model_repository, fake_queue, task_payload_validator,
):
    fake_dataset_service.add("ds1")
    model_path = os.path.join(settings.MODELS_DIR, "m1_model.pt")
    with open(model_path, "wb") as f:
        f.write(b"weights")
    await fake_custom_model_repository.upsert({"modelId": "m1", "filePath": model_path})

    await task_service.create_task(PostTask(name="Custom", model="custom:m1", attack="DEEPFOOL", datasetId="ds1"))

    payload = fake_queue.sent[0]
    task_payload_validator.validate(payload)
    assert payload["customModelPath"] == model_path


@pytest.mark.parametrize("attack", list(AVAILABLE_ATTACKS))
async def test_every_catalog_attack_produces_valid_payload(attack, task_service, fake_dataset_service, fake_queue, task_payload_validator):
    fake_dataset_service.add("ds1")

    await task_service.create_task(PostTask(name="A", model="resnet18", attack=attack, datasetId="ds1"))

    task_payload_validator.validate(fake_queue.sent[0])
