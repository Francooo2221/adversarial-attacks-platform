from fastapi.testclient import TestClient

from app.app import app
from app.core.constants import AVAILABLE_ATTACKS, AVAILABLE_MODELS

BLACK_BOX_ATTACKS = {"SIMBA", "SQUARE"}


def test_attacks_endpoint_lists_whole_catalog_with_types():
    with TestClient(app) as client:
        attacks = client.get("/api/attacks").json()["attacks"]

    assert [a["id"] for a in attacks] == list(AVAILABLE_ATTACKS)
    for attack in attacks:
        assert attack["name"] == AVAILABLE_ATTACKS[attack["id"]]["name"]
        assert attack["description"]
        assert attack["type"] == ("black_box" if attack["id"] in BLACK_BOX_ATTACKS else "gradient")
        assert attack["params"]
        for param in attack["params"]:
            assert param["type"] in ("int", "float")
            assert param["min"] <= param["default"] <= param["max"]


def test_models_endpoint_lists_whole_catalog():
    with TestClient(app) as client:
        models = client.get("/api/models").json()["models"]

    assert [m["id"] for m in models] == list(AVAILABLE_MODELS)
    assert all(m["name"] and m["description"] for m in models)
    assert all(m["layerCount"] == AVAILABLE_MODELS[m["id"]]["layerCount"] for m in models)
