import pytest

from app.exceptions.reports import AttackNotCompletedError, ReportNotFoundError, TaskResultNotFoundError
from app.services.report_service import ReportService


async def test_generate_and_store_raises_when_no_result(fake_task_repository, fake_task_result_store, fake_custom_model_repository):
    service = ReportService(fake_task_repository, fake_task_result_store, fake_custom_model_repository)
    with pytest.raises(TaskResultNotFoundError):
        await service.generate_and_store("missing")


async def test_generate_and_store_raises_when_not_completed(fake_task_repository, fake_task_result_store, fake_custom_model_repository):
    fake_task_result_store.write("t1", {"status": "RUNNING"})
    service = ReportService(fake_task_repository, fake_task_result_store, fake_custom_model_repository)
    with pytest.raises(AttackNotCompletedError):
        await service.generate_and_store("t1")


async def test_generate_and_store_includes_training_fields(report_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t2", "name": "Moja analiza", "model": "resnet18", "startTime": "2026-10-18T10:00:00+00:00"})
    fake_task_result_store.write("t2", {
        "status": "COMPLETED",
        "model": "resnet18",
        "attack_type": "Fast Gradient Sign Method",
        "clean_accuracy": 90.0,
        "robust_accuracy": 30.0,
        "successful_attacks": 60,
        "attack_success_rate": 66.7,
        "epochs": 3,
        "learning_rate": 0.0001,
        "final_loss": 0.05,
        "training_duration_seconds": 42.0,
        "endTime": "2026-10-18T10:05:00+00:00",
    })

    report = await report_service.generate_and_store("t2")

    assert report["analysisName"] == "Moja analiza"
    assert report["model"] == "ResNet-18"
    assert report["attackName"] == "Fast Gradient Sign Method"
    assert report["successfulAttacks"] == 60
    assert report["attackSuccessRate"] == 66.7
    assert report["epochs"] == 3
    assert report["startTime"] == "2026-10-18T10:00:00+00:00"
    stored_report = await fake_task_repository.find_report("t2")
    assert stored_report == report


async def test_generate_and_store_includes_labeled_attack_params(report_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({
        "id": "t6", "name": "PGD", "model": "resnet18", "attack": "PGD",
        "attackParams": {"epsilon": 0.05, "alpha": 0.01, "num_iter": 5},
    })
    fake_task_result_store.write("t6", {"status": "COMPLETED", "model": "resnet18"})

    report = await report_service.generate_and_store("t6")
    pdf_bytes = await report_service.get_report_pdf("t6")

    assert report["attackParams"] == [
        {"key": "epsilon", "label": "Epsilon", "value": 0.05},
        {"key": "alpha", "label": "Alpha (krok)", "value": 0.01},
        {"key": "num_iter", "label": "Liczba iteracji", "value": 5},
    ]
    assert pdf_bytes.startswith(b"%PDF")


async def test_generate_and_store_without_attack_has_no_attack_params(report_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t7", "name": "Gotowy", "model": "resnet18", "attack": None, "attackParams": None})
    fake_task_result_store.write("t7", {"status": "COMPLETED", "model": "resnet18"})

    report = await report_service.generate_and_store("t7")

    assert report["attackParams"] == []


async def test_generate_and_store_resolves_custom_model_name(report_service, fake_task_repository, fake_task_result_store, fake_custom_model_repository):
    await fake_custom_model_repository.upsert({"modelId": "abc123", "name": "Mój wytrenowany model", "fileName": "model.pt"})
    await fake_task_repository.upsert({"id": "t4", "name": "Analiza custom", "model": "custom:abc123"})
    fake_task_result_store.write("t4", {"status": "COMPLETED", "model": "custom:abc123"})

    report = await report_service.generate_and_store("t4")

    assert report["model"] == "Mój wytrenowany model"


async def test_generate_and_store_raises_when_task_missing(fake_task_repository, fake_task_result_store, fake_custom_model_repository):
    fake_task_result_store.write("ghost", {"status": "COMPLETED", "model": "resnet18"})
    service = ReportService(fake_task_repository, fake_task_result_store, fake_custom_model_repository)

    from app.exceptions.tasks import TaskNotFoundError
    with pytest.raises(TaskNotFoundError):
        await service.generate_and_store("ghost")


async def test_get_report_pdf_returns_pdf_bytes(report_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t3", "name": "Analiza", "model": "resnet18"})
    fake_task_result_store.write("t3", {"status": "COMPLETED", "model": "resnet18"})
    await report_service.generate_and_store("t3")

    pdf_bytes = await report_service.get_report_pdf("t3")

    assert pdf_bytes.startswith(b"%PDF")


async def test_get_report_pdf_raises_when_missing(report_service):
    with pytest.raises(ReportNotFoundError):
        await report_service.get_report_pdf("missing")


async def test_get_report_pdf_embeds_example_images(report_service, fake_task_repository, fake_task_result_store, tmp_path):
    from PIL import Image

    original, attacked = tmp_path / "orig.png", tmp_path / "adv.png"
    Image.new("RGB", (16, 16), "red").save(original)
    Image.new("RGB", (16, 16), "blue").save(attacked)
    await fake_task_repository.upsert({"id": "t4"})
    fake_task_result_store.write("t4", {
        "status": "COMPLETED", "model": "resnet18",
        "example_original_path": str(original), "example_attacked_path": str(attacked),
    })
    await report_service.generate_and_store("t4")
    pdf_without_images = report_service._build_pdf("t4", {"model": "resnet18"})

    pdf_bytes = await report_service.get_report_pdf("t4")

    assert pdf_bytes.startswith(b"%PDF")
    assert pdf_bytes.count(b"/Subtype /Image") == 2
    assert b"/Subtype /Image" not in pdf_without_images


async def test_get_report_pdf_skips_missing_example_images(report_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t5"})
    fake_task_result_store.write("t5", {
        "status": "COMPLETED", "model": "resnet18",
        "example_original_path": "/nie/istnieje.png", "example_attacked_path": "/nie/istnieje2.png",
    })
    await report_service.generate_and_store("t5")

    pdf_bytes = await report_service.get_report_pdf("t5")

    assert pdf_bytes.startswith(b"%PDF")
    assert b"/Subtype /Image" not in pdf_bytes


async def test_generate_and_store_includes_frozen_layers(report_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t9", "name": "Freeze", "model": "resnet18"})
    fake_task_result_store.write("t9", {
        "status": "COMPLETED", "model": "resnet18", "attack_success_rate": 50.0,
        "training_mode": "finetune", "epochs": 1, "learning_rate": 0.001, "frozen_layers": 15, "total_layers": 21,
    })

    report = await report_service.generate_and_store("t9")
    pdf_bytes = await report_service.get_report_pdf("t9")

    assert report["trainingMode"] == "finetune"
    assert report["frozenLayers"] == 15
    assert report["totalLayers"] == 21
    assert pdf_bytes.startswith(b"%PDF")


async def test_report_uses_stored_model_name_after_model_was_deleted(report_service, fake_task_repository, fake_task_result_store):
    await fake_task_repository.upsert({"id": "t9", "name": "Po usunięciu", "model": "custom:gone", "modelName": "Moja sieć"})
    fake_task_result_store.write("t9", {"status": "COMPLETED", "model": "custom:gone"})

    report = await report_service.generate_and_store("t9")

    assert report["model"] == "Moja sieć"
