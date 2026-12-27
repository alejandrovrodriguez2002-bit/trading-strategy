from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from tij_service.api import create_app
from tij_service.safe_logging import configure, logger

AUTH = {"Authorization": "Bearer secreto"}


@pytest.fixture
def client(engine: Engine) -> TestClient:
    return TestClient(create_app(engine, "secreto"), headers=AUTH)


@pytest.mark.parametrize("header", [None, "Bearer otro", "secreto"])
@pytest.mark.parametrize("path", ["/v1/overview", "/v1/settings", "/openapi.json"])
def test_requires_token(engine: Engine, path: str, header: str | None) -> None:
    client = TestClient(create_app(engine, "secreto"))
    response = client.get(path, headers={"Authorization": header} if header else {})
    assert response.status_code == 401


def test_new_database_has_no_records(client: TestClient) -> None:
    assert set(client.get("/v1/overview").json().values()) == {0}


def test_settings_round_trip(client: TestClient) -> None:
    assert client.get("/v1/settings").json() == {"timezone": None, "recovery_code_saved": False}
    new = {"timezone": "America/Mexico_City", "recovery_code_saved": True}
    assert client.put("/v1/settings", json=new).json() == new
    assert client.get("/v1/settings").json() == new


@pytest.mark.parametrize("body", [{"timezone": "Marte/Base"}, {"desconocido": 1}])
def test_invalid_settings_are_rejected(client: TestClient, body: dict[str, object]) -> None:
    assert client.put("/v1/settings", json=body).status_code == 422


def test_error_log_omits_messages(engine: Engine, tmp_path: Path) -> None:
    configure(tmp_path / "logs")
    app = create_app(engine, "secreto")

    @app.get("/falla")
    def fail() -> None:
        raise ValueError("saldo 12345 del trader")

    response = TestClient(app, headers=AUTH).get("/falla")
    for handler in logger.handlers:
        handler.flush()
    log = (tmp_path / "logs" / "service.log").read_text(encoding="utf-8")
    assert response.status_code == 500
    assert response.json() == {"code": "internal_error"}
    assert "ValueError" in log and "test_api.py" in log
    assert "12345" not in log
