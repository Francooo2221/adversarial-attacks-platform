import json

from fastapi.testclient import TestClient

from app.app import app
from app.dependencies import get_model_service
from app.repositories.chunk_store import ChunkStore
from app.schemas import RegisterTrainedModel
from app.services.model_service import ModelService
from tests.contract.conftest import CONTRACTS_DIR, load_example


def test_pydantic_schema_matches_contract_fields():
    contract = json.loads((CONTRACTS_DIR / "register_model.schema.json").read_text(encoding="utf-8"))
    fields = RegisterTrainedModel.model_fields

    assert set(fields) == set(contract["properties"])
    assert {name for name, field in fields.items() if field.is_required()} == set(contract["required"])


def test_internal_endpoint_accepts_contract_example(fake_custom_model_repository):
    app.dependency_overrides[get_model_service] = lambda: ModelService(fake_custom_model_repository, ChunkStore())
    body = load_example("register_model.json")
    try:
        with TestClient(app) as client:
            response = client.post("/api/internal/custom-models", json=body)
            listed = client.get("/api/custom-models").json()
    finally:
        app.dependency_overrides.pop(get_model_service, None)

    assert response.status_code == 200
    assert response.json() == {"status": "registered", "modelId": body["modelId"]}
    assert [m["modelId"] for m in listed] == [body["modelId"]]
