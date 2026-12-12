import csv
import json
import os
import shutil
import uuid
import zipfile

import splitfolders

from app.core.config import settings
from app.exceptions.datasets import DatasetMergeError, UnsupportedDatasetFileError
from app.exceptions.uploads import ChunkWriteError, FileSizeLimitExceededError
from app.repositories.chunk_store import ChunkStore
from app.schemas import PostDataset

IMG_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}
INTERRUPTED_UPLOAD_ERROR = "Przesyłanie datasetu zostało przerwane. Dodaj dataset ponownie."


def _find_split_root(base_path, required_folders):
    candidates = [base_path]
    top_level_dirs = [
        e for e in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, e))
    ]
    if len(top_level_dirs) == 1:
        candidates.append(os.path.join(base_path, top_level_dirs[0]))

    for candidate in candidates:
        candidate_entries = set(os.listdir(candidate))
        if required_folders.issubset(candidate_entries):
            return candidate
    return None


class DatasetService:
    def __init__(self, chunk_store: ChunkStore):
        self._chunks = chunk_store
        self._datasets: dict[str, dict] = {}
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        try:
            os.makedirs(settings.DATASETS_INFO_DIR, exist_ok=True)
        except (PermissionError, OSError):
            return
        if not os.path.exists(settings.DATASETS_INFO_DIR):
            return
        for path in os.listdir(settings.DATASETS_INFO_DIR):
            with open(os.path.join(settings.DATASETS_INFO_DIR, path), 'r', encoding='utf-8') as f:
                dataset = json.load(f)
                self._datasets[dataset["datasetId"]] = dataset
            if dataset.get("status") == "processing":
                self._set_status(dataset["datasetId"], "failed", INTERRUPTED_UPLOAD_ERROR)

    def create(self, dataset: PostDataset) -> dict:
        new_dataset = {
            'datasetId': str(uuid.uuid4()),
            'name': dataset.name,
            'splitMethod': dataset.splitMethod,
            'splitConfig': dataset.splitConfig,
            'isAttacked': dataset.isAttacked,
            'status': 'processing',
            'error': None
        }
        self._save(new_dataset)
        return new_dataset

    def _save(self, record: dict) -> None:
        self._datasets[record['datasetId']] = record
        with open(os.path.join(settings.DATASETS_INFO_DIR, f"{record['datasetId']}.json"), 'w') as f:
            json.dump(record, f, indent=4)

    def _set_status(self, dataset_id: str, status: str, error: str | None = None) -> None:
        record = self._datasets.get(dataset_id)
        if record is None:
            return
        record['status'] = status
        record['error'] = error
        self._save(record)

    def abort(self, dataset_id: str, error: str | None = None) -> dict | None:
        record = self._datasets.get(dataset_id)
        if record is None or record['status'] != 'processing':
            return record
        shutil.rmtree(os.path.join(settings.TEMP_DIR, dataset_id), ignore_errors=True)
        self._set_status(dataset_id, 'failed', error or INTERRUPTED_UPLOAD_ERROR)
        return record

    def list_all(self) -> list[dict]:
        return list(self._datasets.values())

    def get(self, dataset_id: str) -> dict | None:
        return self._datasets.get(dataset_id)

    def delete(self, dataset_id: str) -> bool:
        if dataset_id not in self._datasets:
            return False

        del self._datasets[dataset_id]

        info_path = os.path.join(settings.DATASETS_INFO_DIR, f"{dataset_id}.json")
        if os.path.exists(info_path):
            os.remove(info_path)

        dataset_dir = os.path.join(settings.DATASETS_DIR, dataset_id)
        shutil.rmtree(dataset_dir, ignore_errors=True)

        mapping_path = os.path.join(settings.DATASETS_MAPPING_DIR, f"{dataset_id}_mapping.csv")
        if os.path.exists(mapping_path):
            os.remove(mapping_path)

        for prefix, base_dir in (
            ("raw_", settings.TEMP_DIR),
            ("unified_", settings.TEMP_DIR),
        ):
            leftover_dir = os.path.join(base_dir, f"{prefix}{dataset_id}")
            if os.path.exists(leftover_dir):
                shutil.rmtree(leftover_dir, ignore_errors=True)

        temp_chunk_dir = os.path.join(settings.TEMP_DIR, dataset_id)
        if os.path.exists(temp_chunk_dir):
            shutil.rmtree(temp_chunk_dir, ignore_errors=True)

        if os.path.exists(settings.DATASETS_DIR):
            for entry in os.listdir(settings.DATASETS_DIR):
                if entry.startswith(f"{dataset_id}_"):
                    os.remove(os.path.join(settings.DATASETS_DIR, entry))

        return True

    def handle_chunk_upload(self, chunk_index: int, total_chunks: int, dataset_id: str, file_name: str, chunk_file) -> dict:
        if total_chunks > settings.MAX_UPLOAD_CHUNKS_DATASET:
            raise FileSizeLimitExceededError()
        if chunk_index == 0:
            ext = os.path.splitext(file_name)[1].lower()
            if ext not in settings.DATASET_FILE_EXTENSIONS:
                raise UnsupportedDatasetFileError()

        chunk_dir = os.path.join(settings.TEMP_DIR, dataset_id)
        try:
            self._chunks.save_chunk(chunk_dir, chunk_index, chunk_file)
        except Exception as e:
            self._set_status(dataset_id, "failed", f"Błąd zapisu fragmentu: {e}")
            raise ChunkWriteError(str(e))

        if self._chunks.is_complete(chunk_dir, total_chunks):
            result = self._merge_chunks(chunk_dir, file_name, total_chunks, dataset_id)
            if result.get("success"):
                return {"status": "completed", "message": f"Plik {file_name} został scalony."}
            return {
                "status": "failed",
                "message": "Przetwarzanie datasetu nie powiodło się.",
                "error": result.get("error")
            }

        return {"status": "chunk_received", "chunkIndex": chunk_index}

    def _merge_chunks(self, chunk_dir: str, file_name: str, total_chunks: int, dataset_id: str) -> dict:
        final_path = os.path.join(settings.DATASETS_DIR, f"{dataset_id}_{file_name}")
        try:
            with open(final_path, "wb") as final_file:
                for i in range(total_chunks):
                    chunk_path = os.path.join(chunk_dir, str(i))
                    with open(chunk_path, "rb") as source_file:
                        shutil.copyfileobj(source_file, final_file)
            shutil.rmtree(chunk_dir)

            dataset = self._datasets.get(dataset_id)
            if dataset:
                return self._process(
                    dataset_id,
                    file_name,
                    dataset.get("splitMethod"),
                    dataset.get("splitConfig") or {},
                    dataset.get("isAttacked", False)
                )
            return {"success": True}
        except Exception as e:
            print(e)
            self._set_status(dataset_id, "failed", f"Błąd podczas scalania pliku: {e}")
            raise DatasetMergeError(str(e))

    def _process(self, dataset_id, file_name, split_method, split_config, is_attacked=False) -> dict:
        zip_path = os.path.join(settings.DATASETS_DIR, f"{dataset_id}_{file_name}")
        extraction_path = os.path.join(settings.TEMP_DIR, f"raw_{dataset_id}")
        unified_path = os.path.join(settings.TEMP_DIR, f"unified_{dataset_id}")
        output_path = os.path.join(settings.DATASETS_DIR, dataset_id)

        try:
            os.makedirs(output_path, exist_ok=True)
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(extraction_path)

            if split_method == "manual":
                split_folders = {
                    "train": split_config.get("manualTrainFolder"),
                    "val": split_config.get("manualValFolder"),
                    "test": split_config.get("manualTestFolder"),
                }
                if is_attacked:
                    split_folders["attacked_test"] = split_config.get("manualAttackedTestFolder")

                missing = [split for split, folder in split_folders.items() if not folder]
                if missing:
                    raise Exception(f"Nie wybrano folderu dla podziału: {', '.join(missing)}.")
                if len(set(split_folders.values())) != len(split_folders):
                    raise Exception("Foldery podziału muszą być różne.")

                split_root = _find_split_root(extraction_path, set(split_folders.values()))
                if split_root is None:
                    raise Exception(
                        "Nie znaleziono wskazanych folderów podziału w przesłanym pliku ZIP: "
                        f"{', '.join(split_folders.values())}. Upewnij się, że w archiwum "
                        "znajdują się te foldery, a wewnątrz każdego z nich foldery klas."
                    )

                for split, folder_name in split_folders.items():
                    split_dir = os.path.join(split_root, folder_name)
                    for root, _, files in os.walk(split_dir):
                        for file in files:
                            ext = os.path.splitext(file)[1].lower()
                            if ext in IMG_EXTENSIONS:
                                class_name = os.path.basename(root)
                                target_class_dir = os.path.join(output_path, split, class_name)
                                os.makedirs(target_class_dir, exist_ok=True)

                                source_file_path = os.path.join(root, file)
                                target_file_path = os.path.join(target_class_dir, f"{dataset_id}_{file}")

                                shutil.move(source_file_path, target_file_path)

                if not any(
                    os.path.isdir(os.path.join(output_path, split)) and os.listdir(os.path.join(output_path, split))
                    for split in split_folders
                ):
                    raise Exception("Nie znaleziono żadnych zdjęć w przesłanym pliku ZIP.")

            elif split_method == "auto":
                if is_attacked:
                    raise Exception("Zaatakowany dataset wymaga ręcznego podziału.")

                for root, dirs, files in os.walk(extraction_path):
                    for file in files:
                        ext = os.path.splitext(file)[1].lower()
                        if ext in IMG_EXTENSIONS:
                            class_name = os.path.basename(root)

                            target_class_dir = os.path.join(unified_path, class_name)
                            os.makedirs(target_class_dir, exist_ok=True)

                            source_file_path = os.path.join(root, file)
                            target_file_path = os.path.join(target_class_dir, f"{dataset_id}_{file}")

                            shutil.move(source_file_path, target_file_path)

                if not os.path.exists(unified_path) or not os.listdir(unified_path):
                    raise Exception("Nie znaleziono żadnych zdjęć w przesłanym pliku ZIP.")

                ratios = (
                    float(split_config['trainRatio']) / 100.0,
                    float(split_config['valRatio']) / 100.0,
                    float(split_config['testRatio']) / 100.0
                )
                splitfolders.ratio(unified_path, output=output_path, seed=1337, ratio=ratios, move=False)

            else:
                raise Exception(f"Nieznana metoda podziału: {split_method}")

            mapping = []
            mapping_header = ["filename", "split"]
            known_splits = ("train", "val", "test", "attacked_test")
            for split in known_splits:
                split_dir = os.path.join(output_path, split)
                if os.path.exists(split_dir):
                    for root, _, files in os.walk(split_dir):
                        for f in files:
                            mapping.append((f, split))

            csv_path = os.path.join(settings.DATASETS_MAPPING_DIR, f"{dataset_id}_mapping.csv")
            try:
                os.makedirs(settings.DATASETS_MAPPING_DIR, exist_ok=True)
                with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
                    writer = csv.writer(csvfile)
                    writer.writerow(mapping_header)
                    for fname, value in mapping:
                        writer.writerow([fname, value])
            except Exception as e:
                print(f"Błąd zapisu CSV: {e}")

            shutil.rmtree(extraction_path, ignore_errors=True)
            shutil.rmtree(unified_path, ignore_errors=True)
            if os.path.exists(zip_path):
                os.remove(zip_path)

            print(f"Sukces: Dataset {dataset_id} przetworzony ({'zaatakowany' if is_attacked else 'podzielony'}).")
            self._set_status(dataset_id, "ready")
            return {"success": True}

        except Exception as e:
            print(f"Błąd: {e}")
            for p in [extraction_path, unified_path]:
                if os.path.exists(p):
                    shutil.rmtree(p, ignore_errors=True)
            self._set_status(dataset_id, "failed", str(e))
            return {"success": False, "error": str(e)}
