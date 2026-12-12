import os

SHARED_DIR = os.environ.get("SHARED_DIR", "/shared")
RESULTS_DIR = os.path.join(SHARED_DIR, "results")
MODELS_DIR = os.path.join(SHARED_DIR, "models")

BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:3000")

TRAIN_BATCH_SIZE_GPU = int(os.environ.get("TRAIN_BATCH_SIZE_GPU", 32))
TRAIN_BATCH_SIZE_CPU = int(os.environ.get("TRAIN_BATCH_SIZE_CPU", 8))

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]
