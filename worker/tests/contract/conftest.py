import json
from pathlib import Path

import pytest
import torch
from jsonschema import Draft202012Validator

import evaluation
import training
from tests.conftest import TinyBackbone

CONTRACTS_DIR = Path(__file__).resolve().parents[3] / "contracts"
EXAMPLES_DIR = CONTRACTS_DIR / "examples"


def load_example(name: str) -> dict:
    return json.loads((EXAMPLES_DIR / name).read_text(encoding="utf-8"))


def example_names(prefix: str) -> list[str]:
    return sorted(p.name for p in EXAMPLES_DIR.glob(f"{prefix}*.json"))


def contract_validator(schema_file: str) -> Draft202012Validator:
    schema = json.loads((CONTRACTS_DIR / schema_file).read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


@pytest.fixture(scope="session")
def task_result_validator():
    return contract_validator("task_result.schema.json")


@pytest.fixture(scope="session")
def register_model_validator():
    return contract_validator("register_model.schema.json")


@pytest.fixture
def recorded_results(monkeypatch):
    writes: list[dict] = []
    for module in (evaluation, training):
        real_write = module.write_result

        def _record(task_id, data, _real=real_write):
            writes.append(json.loads(json.dumps(data)))
            _real(task_id, data)

        monkeypatch.setattr(module, "write_result", _record)
    return writes


@pytest.fixture
def small_input(monkeypatch):
    monkeypatch.setattr(evaluation, "input_size_for", lambda name, backbone=None: 8)
    monkeypatch.setattr(training, "input_size_for", lambda name, backbone=None: 8)


@pytest.fixture
def pretrained_models_as_tiny(monkeypatch, tiny_model):
    for module in (evaluation, training):
        real_load = module.load_model

        def _load(model_name, device, mean, std, custom_model_path=None, pretrained=True, _real=real_load):
            if model_name.startswith("custom:"):
                return _real(model_name, device, mean, std, custom_model_path, pretrained)
            return tiny_model

        monkeypatch.setattr(module, "load_model", _load)


@pytest.fixture
def custom_model_file(tmp_path):
    path = tmp_path / "custom_model.pt"
    torch.save(TinyBackbone(num_classes=2), path)
    return str(path)


@pytest.fixture
def contract_dataset(tmp_path, dataset_dir_factory):
    root = tmp_path / "dataset"
    dataset_dir_factory(root, {
        "train": {"cat": 3, "dog": 3},
        "test": {"cat": 2, "dog": 2},
        "attacked_test": {"cat": 2, "dog": 2},
    })
    return str(root)
