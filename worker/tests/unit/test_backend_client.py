import pytest

import backend_client


@pytest.fixture
def backend(httpserver, monkeypatch):
    monkeypatch.setattr(backend_client, "BACKEND_URL", httpserver.url_for("").rstrip("/"))
    return httpserver


def test_register_trained_model_posts_model_metadata(backend):
    backend.expect_request("/api/internal/custom-models", method="POST", json={
        "modelId": "trained_t1", "name": "Analiza (wytrenowany)", "fileName": "trained_t1.pt", "filePath": "/shared/models/trained_t1.pt",
        "layerCount": 21,
    }).respond_with_json({"status": "registered", "modelId": "trained_t1"})

    backend_client.register_trained_model("trained_t1", "Analiza (wytrenowany)", "trained_t1.pt", "/shared/models/trained_t1.pt", 21)

    backend.check_assertions()


def test_backend_error_response_does_not_raise(backend, capsys):
    backend.expect_request("/api/internal/custom-models").respond_with_data("boom", status=500)

    backend_client.register_trained_model("m", "n", "f.pt", "/p.pt")

    assert "Nie udało się zarejestrować modelu" in capsys.readouterr().out


def test_unreachable_backend_does_not_raise(monkeypatch, capsys):
    monkeypatch.setattr(backend_client, "BACKEND_URL", "http://127.0.0.1:1")

    backend_client.register_trained_model("m", "n", "f.pt", "/p.pt")

    assert "Nie udało się zarejestrować modelu" in capsys.readouterr().out
