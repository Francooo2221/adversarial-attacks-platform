import io
import os
import zipfile

import pytest

from app.core.config import settings
from app.exceptions.datasets import DatasetMergeError
from app.schemas import PostDataset


def _build_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buffer.getvalue()


class FakeUploadFile:
    def __init__(self, data: bytes):
        self._buffer = io.BytesIO(data)

    def read(self, size: int = -1) -> bytes:
        return self._buffer.read(size)


def test_create_sets_processing_status(dataset_service):
    dataset = PostDataset(name="Test dataset", splitMethod="auto", splitConfig={})
    record = dataset_service.create(dataset)
    dataset_id = record["datasetId"]

    assert record["status"] == "processing"
    assert dataset_service.get(dataset_id)["status"] == "processing"


def test_handle_chunk_upload_auto_split_creates_class_folders(dataset_service):
    dataset = PostDataset(
        name="Auto dataset",
        splitMethod="auto",
        splitConfig={"trainRatio": 60, "valRatio": 20, "testRatio": 20},
    )
    dataset_id = dataset_service.create(dataset)["datasetId"]

    zip_bytes = _build_zip({
        f"happy/img{i}.jpg": f"fake-image-{i}".encode() for i in range(10)
    } | {
        f"sad/img{i}.jpg": f"fake-image-{i}".encode() for i in range(10)
    })

    result = dataset_service.handle_chunk_upload(0, 1, dataset_id, "dataset.zip", FakeUploadFile(zip_bytes))

    assert result["status"] == "completed"
    assert dataset_service.get(dataset_id)["status"] == "ready"

    output_root = os.path.join(settings.DATASETS_DIR, dataset_id)
    found_classes = set()
    for split in ("train", "val", "test"):
        split_dir = os.path.join(output_root, split)
        if os.path.isdir(split_dir):
            found_classes.update(os.listdir(split_dir))

    assert found_classes and found_classes <= {"happy", "sad"}


def test_handle_chunk_upload_manual_split_missing_folder_marks_failed(dataset_service):
    dataset = PostDataset(
        name="Manual dataset",
        splitMethod="manual",
        splitConfig={"manualTrainFolder": "train_dir", "manualTestFolder": "test_dir"},
    )
    dataset_id = dataset_service.create(dataset)["datasetId"]

    zip_bytes = _build_zip({"random/a.jpg": b"fake"})
    result = dataset_service.handle_chunk_upload(0, 1, dataset_id, "dataset.zip", FakeUploadFile(zip_bytes))

    assert result["status"] == "failed"
    assert dataset_service.get(dataset_id)["status"] == "failed"


def test_handle_chunk_upload_manual_split_success(dataset_service):
    dataset = PostDataset(
        name="Manual dataset ok",
        splitMethod="manual",
        splitConfig={
            "manualTrainFolder": "train_dir",
            "manualValFolder": "val_dir",
            "manualTestFolder": "test_dir"
        },
    )
    dataset_id = dataset_service.create(dataset)["datasetId"]

    zip_bytes = _build_zip({
        "train_dir/happy/a.jpg": b"fake-1",
        "train_dir/sad/a.jpg": b"fake-2",
        "val_dir/happy/a.jpg": b"fake-3",
        "val_dir/sad/a.jpg": b"fake-4",
        "test_dir/happy/a.jpg": b"fake-5",
        "test_dir/sad/a.jpg": b"fake-6",
    })

    result = dataset_service.handle_chunk_upload(0, 1, dataset_id, "dataset.zip", FakeUploadFile(zip_bytes))

    assert result["status"] == "completed"
    train_dir = os.path.join(settings.DATASETS_DIR, dataset_id, "train")
    val_dir = os.path.join(settings.DATASETS_DIR, dataset_id, "val")
    test_dir = os.path.join(settings.DATASETS_DIR, dataset_id, "test")
    assert set(os.listdir(train_dir)) == {"happy", "sad"}
    assert set(os.listdir(val_dir)) == {"happy", "sad"}
    assert set(os.listdir(test_dir)) == {"happy", "sad"}


def _create(dataset_service, split_method, split_config, is_attacked=False):
    dataset = PostDataset(name="D", splitMethod=split_method, splitConfig=split_config, isAttacked=is_attacked)
    return dataset_service.create(dataset)["datasetId"]


def _upload(dataset_service, dataset_id, files):
    return dataset_service.handle_chunk_upload(0, 1, dataset_id, "dataset.zip", FakeUploadFile(_build_zip(files)))


AUTO_CONFIG = {"trainRatio": 60, "valRatio": 20, "testRatio": 20}
MANUAL_CONFIG = {"manualTrainFolder": "tr", "manualValFolder": "va", "manualTestFolder": "te"}
MANUAL_FILES = {f"{split}/{cls}/a.jpg": b"x" for split in ("tr", "va", "te") for cls in ("cat", "dog")}


def test_auto_split_of_attacked_dataset_is_rejected(dataset_service):
    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG, is_attacked=True)

    result = _upload(dataset_service, dataset_id, {"cat/a.jpg": b"x"})

    assert result["status"] == "failed"
    assert "ręcznego podziału" in dataset_service.get(dataset_id)["error"]


def test_unknown_split_method_marks_dataset_failed(dataset_service):
    dataset_id = _create(dataset_service, "random", {})

    result = _upload(dataset_service, dataset_id, {"cat/a.jpg": b"x"})

    assert result["status"] == "failed"
    assert "Nieznana metoda podziału" in dataset_service.get(dataset_id)["error"]


def test_auto_split_ignores_non_image_files(dataset_service):
    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG)

    result = _upload(dataset_service, dataset_id, {"cat/notes.txt": b"x", "dog/data.csv": b"y"})

    assert result["status"] == "failed"
    assert "Nie znaleziono żadnych zdjęć" in dataset_service.get(dataset_id)["error"]


def test_manual_split_with_duplicate_folders_is_rejected(dataset_service):
    dataset_id = _create(dataset_service, "manual", MANUAL_CONFIG | {"manualTestFolder": "tr"})

    result = _upload(dataset_service, dataset_id, MANUAL_FILES)

    assert result["status"] == "failed"
    assert dataset_service.get(dataset_id)["error"] == "Foldery podziału muszą być różne."


def test_manual_split_finds_folders_nested_in_single_root_directory(dataset_service):
    dataset_id = _create(dataset_service, "manual", MANUAL_CONFIG)

    result = _upload(dataset_service, dataset_id, {f"archive/{name}": data for name, data in MANUAL_FILES.items()})

    assert result["status"] == "completed"
    assert set(os.listdir(os.path.join(settings.DATASETS_DIR, dataset_id, "test"))) == {"cat", "dog"}


def test_attacked_manual_split_requires_attacked_test_folder(dataset_service):
    dataset_id = _create(dataset_service, "manual", MANUAL_CONFIG, is_attacked=True)

    result = _upload(dataset_service, dataset_id, MANUAL_FILES)

    assert result["status"] == "failed"
    assert "attacked_test" in dataset_service.get(dataset_id)["error"]


def test_attacked_manual_split_creates_attacked_test_split(dataset_service):
    config = MANUAL_CONFIG | {"manualAttackedTestFolder": "adv"}
    dataset_id = _create(dataset_service, "manual", config, is_attacked=True)
    files = MANUAL_FILES | {f"adv/{cls}/a.jpg": b"x" for cls in ("cat", "dog")}

    result = _upload(dataset_service, dataset_id, files)

    assert result["status"] == "completed"
    output = os.path.join(settings.DATASETS_DIR, dataset_id)
    assert set(os.listdir(output)) == {"train", "val", "test", "attacked_test"}


def test_processing_cleans_up_zip_and_temp_directories(dataset_service):
    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG)

    _upload(dataset_service, dataset_id, {f"cat/{i}.jpg": b"x" for i in range(5)})

    assert not os.path.exists(os.path.join(settings.DATASETS_DIR, f"{dataset_id}_dataset.zip"))
    assert os.listdir(settings.TEMP_DIR) == []


def test_datasets_are_restored_from_disk_after_restart(dataset_service):
    from app.repositories.chunk_store import ChunkStore
    from app.services.dataset_service import DatasetService

    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG)
    _upload(dataset_service, dataset_id, {f"cat/{i}.jpg": b"x" for i in range(5)})

    restarted = DatasetService(ChunkStore())

    assert restarted.get(dataset_id)["status"] == "ready"
    assert restarted.get(dataset_id)["splitConfig"] == AUTO_CONFIG


def test_dataset_left_processing_is_marked_failed_after_restart(dataset_service):
    from app.repositories.chunk_store import ChunkStore
    from app.services.dataset_service import INTERRUPTED_UPLOAD_ERROR, DatasetService

    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG)

    restarted = DatasetService(ChunkStore())

    assert restarted.get(dataset_id)["status"] == "failed"
    assert restarted.get(dataset_id)["error"] == INTERRUPTED_UPLOAD_ERROR


def test_abort_marks_processing_dataset_failed_and_removes_chunks(dataset_service):
    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG)
    dataset_service.handle_chunk_upload(0, 2, dataset_id, "dataset.zip", FakeUploadFile(b"part"))

    record = dataset_service.abort(dataset_id, "Brak pamięci w przeglądarce")

    assert record["status"] == "failed"
    assert record["error"] == "Brak pamięci w przeglądarce"
    assert not os.path.exists(os.path.join(settings.TEMP_DIR, dataset_id))


def test_abort_does_not_override_ready_dataset(dataset_service):
    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG)
    _upload(dataset_service, dataset_id, {f"cat/{i}.jpg": b"x" for i in range(5)})

    assert dataset_service.abort(dataset_id, "x")["status"] == "ready"


def test_merge_error_marks_dataset_failed(dataset_service, monkeypatch):
    dataset_id = _create(dataset_service, "auto", AUTO_CONFIG)
    monkeypatch.setattr(settings, "DATASETS_DIR", os.path.join(settings.TEMP_DIR, "missing", "dir"))

    with pytest.raises(DatasetMergeError):
        _upload(dataset_service, dataset_id, {"cat/a.jpg": b"x"})

    assert dataset_service.get(dataset_id)["status"] == "failed"


def test_delete_removes_dataset_record_and_files(dataset_service):
    dataset = PostDataset(name="To delete", splitMethod="auto", splitConfig={"trainRatio": 60, "valRatio": 20, "testRatio": 20})
    dataset_id = dataset_service.create(dataset)["datasetId"]

    zip_bytes = _build_zip({
        f"happy/img{i}.jpg": f"fake-image-{i}".encode() for i in range(10)
    })
    dataset_service.handle_chunk_upload(0, 1, dataset_id, "dataset.zip", FakeUploadFile(zip_bytes))

    output_root = os.path.join(settings.DATASETS_DIR, dataset_id)
    info_path = os.path.join(settings.DATASETS_INFO_DIR, f"{dataset_id}.json")
    assert os.path.exists(output_root)
    assert os.path.exists(info_path)

    deleted = dataset_service.delete(dataset_id)

    assert deleted is True
    assert dataset_service.get(dataset_id) is None
    assert not os.path.exists(output_root)
    assert not os.path.exists(info_path)


def test_delete_returns_false_when_dataset_missing(dataset_service):
    assert dataset_service.delete("does-not-exist") is False
