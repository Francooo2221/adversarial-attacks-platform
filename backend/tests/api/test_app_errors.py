from fastapi.testclient import TestClient

from app.app import app
from app.dependencies import get_task_service
from app.exceptions.uploads import ChunkWriteError


class ExplodingTaskService:
    def __init__(self, error: Exception):
        self._error = error

    async def list_tasks(self, limit=None):
        raise self._error


def _get_tasks_with(error: Exception):
    app.dependency_overrides[get_task_service] = lambda: ExplodingTaskService(error)
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            return client.get("/api/tasks")
    finally:
        app.dependency_overrides.pop(get_task_service, None)


def test_app_error_is_returned_with_its_status_and_detail():
    response = _get_tasks_with(ChunkWriteError("dysk pełny"))

    assert response.status_code == 500
    assert response.json() == {"detail": "Błąd zapisu fragmentu: dysk pełny"}


def test_unhandled_exception_returns_generic_500_without_leaking_details():
    response = _get_tasks_with(RuntimeError("sekretny stack trace"))

    assert response.status_code == 500
    assert response.json() == {"detail": "Wewnętrzny błąd serwera"}


def test_dev_endpoints_are_disabled_by_default():
    with TestClient(app) as client:
        response = client.post("/api/dev/seed-fake-task")

    assert response.status_code in (404, 405)


def test_cors_allows_frontend_origin():
    with TestClient(app) as client:
        response = client.options(
            "/api/models",
            headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
        )

    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
