import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

CONTRACTS_DIR = Path(__file__).resolve().parents[3] / "contracts"
EXAMPLES_DIR = CONTRACTS_DIR / "examples"


def load_example(name: str) -> dict:
    return json.loads((EXAMPLES_DIR / name).read_text(encoding="utf-8"))


def example_names(prefix: str) -> list[str]:
    return sorted(p.name for p in EXAMPLES_DIR.glob(f"{prefix}*.json"))


def contract_validator(schema_file: str) -> Draft202012Validator:
    schema = json.loads((CONTRACTS_DIR / schema_file).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


@pytest.fixture(scope="session")
def task_payload_validator():
    return contract_validator("task_payload.schema.json")


@pytest.fixture(scope="session")
def task_result_validator():
    return contract_validator("task_result.schema.json")


@pytest.fixture(scope="session")
def register_model_validator():
    return contract_validator("register_model.schema.json")
