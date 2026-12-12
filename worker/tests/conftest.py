import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("SHARED_DIR", tempfile.mkdtemp(prefix="worker-tests-shared-"))
os.environ.setdefault("BACKEND_URL", "http://backend.invalid:3000")

import pytest
import torch
import torch.nn as nn

from models.model_loader import NormalizedModel


class TinyBackbone(nn.Module):

    def __init__(self, num_classes: int = 2):
        super().__init__()
        self.conv = nn.Conv2d(3, 3, kernel_size=1)
        self.bn = nn.BatchNorm2d(3)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.fc = nn.Linear(3, num_classes)

    def forward(self, x):
        return self.fc(self.pool(self.bn(self.conv(x))).flatten(1))


@pytest.fixture
def device():
    return torch.device("cpu")


@pytest.fixture
def tiny_model(device):
    return NormalizedModel(TinyBackbone(num_classes=2), mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]).to(device)


@pytest.fixture
def dataset_dir_factory():
    from PIL import Image

    def _make(root, layout: dict[str, dict[str, int]]) -> None:
        for split, classes in layout.items():
            for class_name, count in classes.items():
                class_dir = root / split / class_name
                class_dir.mkdir(parents=True, exist_ok=True)
                for i in range(count):
                    Image.new("RGB", (8, 8), color=(i * 10 % 255, 0, 0)).save(class_dir / f"img{i}.jpg")

    return _make
