import os


class Settings:
    SHARED_DIR = "/shared"
    DATASETS_DIR = os.path.join(SHARED_DIR, "datasets")
    DATASETS_INFO_DIR = os.path.join(SHARED_DIR, "datasets_info")
    RESULTS_DIR = os.path.join(SHARED_DIR, "results")
    DATASETS_MAPPING_DIR = os.path.join(SHARED_DIR, "mappings")
    TEMP_DIR = os.path.join(SHARED_DIR, "temp")
    MODELS_DIR = os.path.join(SHARED_DIR, "models")

    MODEL_FILE_EXTENSIONS = {".pt", ".pth"}
    DATASET_FILE_EXTENSIONS = {".zip"}
    CUSTOM_MODEL_PREFIX = "custom:"

    MAX_UPLOAD_CHUNKS_DATASET = 2000
    MAX_UPLOAD_CHUNKS_MODEL = 800

    TRAINING_EPOCHS_MIN = 1
    TRAINING_EPOCHS_MAX = 50
    TRAINING_EPOCHS_DEFAULT = 3
    TRAINING_EPOCHS_FULL_DEFAULT = 20
    TRAINING_LEARNING_RATE_MIN = 0.00001
    TRAINING_LEARNING_RATE_MAX = 0.1
    TRAINING_LEARNING_RATE_DEFAULT = 0.0001
    TRAINING_LEARNING_RATE_FULL_DEFAULT = 0.001

    ENABLE_DEV_ENDPOINTS = os.environ.get("ENABLE_DEV_ENDPOINTS", "false").lower() == "true"

    CORS_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    def ensure_shared_dirs(self) -> None:
        for path in (
            self.DATASETS_DIR,
            self.DATASETS_INFO_DIR,
            self.RESULTS_DIR,
            self.DATASETS_MAPPING_DIR,
            self.TEMP_DIR,
            self.MODELS_DIR,
        ):
            os.makedirs(path, exist_ok=True)


settings = Settings()

try:
    settings.ensure_shared_dirs()
    print("Foldery w /shared zostały pomyślnie utworzone.")
except Exception as e:
    print(f"BŁĄD podczas tworzenia folderów: {e}")
