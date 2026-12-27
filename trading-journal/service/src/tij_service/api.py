"""API local. Solo la consume el núcleo Tauri, con un token distinto en cada arranque."""

import json
import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated
from zoneinfo import available_timezones

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import Engine, text

from . import __version__
from .database import schema_version
from .safe_logging import log_error


def _known_timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("zona horaria desconocida")
    return value


class Health(BaseModel):
    version: str
    schema_version: str


class Overview(BaseModel):
    """Recuentos reales de la base. Cero significa que no hay registros."""

    accounts: int
    closed_trades: int
    open_trades: int
    screenshots: int
    voice_notes: int


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone: Annotated[str, AfterValidator(_known_timezone)] | None = None
    recovery_code_saved: bool = False


def create_app(engine: Engine, token: str) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    expected = f"Bearer {token}".encode()

    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        received = request.headers.get("authorization", "").encode()
        if not secrets.compare_digest(received, expected):
            return JSONResponse({"code": "unauthorized"}, status_code=401)
        try:
            return await call_next(request)
        except Exception as error:
            log_error(f"{request.method} {request.url.path}", error)
            return JSONResponse({"code": "internal_error"}, status_code=500)

    @app.get("/v1/health")
    def health() -> Health:
        return Health(version=__version__, schema_version=schema_version(engine))

    @app.get("/v1/overview")
    def overview() -> Overview:
        query = text("""
            SELECT (SELECT count(*) FROM accounts) AS accounts,
                   (SELECT count(*) FROM trades WHERE status = 'closed') AS closed_trades,
                   (SELECT count(*) FROM trades WHERE status = 'open') AS open_trades,
                   (SELECT count(*) FROM media
                     WHERE kind = 'screenshot' AND deleted_at IS NULL) AS screenshots,
                   (SELECT count(*) FROM media
                     WHERE kind = 'audio' AND deleted_at IS NULL) AS voice_notes
        """)
        with engine.connect() as connection:
            return Overview.model_validate(dict(connection.execute(query).mappings().one()))

    @app.get("/v1/settings")
    def read_settings() -> Settings:
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT key, value_json FROM settings")).all()
        return Settings.model_validate({row.key: json.loads(row.value_json) for row in rows})

    @app.put("/v1/settings")
    def write_settings(settings: Settings) -> Settings:
        now = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        statement = text("""
            INSERT INTO settings (key, value_json, updated_at) VALUES (:key, :value, :now)
            ON CONFLICT (key) DO UPDATE SET value_json = :value, updated_at = :now
        """)
        with engine.begin() as connection:
            for key, value in settings.model_dump().items():
                connection.execute(statement, {"key": key, "value": json.dumps(value), "now": now})
        return settings

    return app
