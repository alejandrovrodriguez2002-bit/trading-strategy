"""Arranque del servicio.

Protocolo con el núcleo Tauri:
  1. Por stdin llega una línea JSON con `token`, `key` (hex) y `data_dir`. Los secretos nunca
     viajan por argumentos ni variables de entorno, que otros procesos pueden leer.
  2. Por stdout sale una línea JSON: `{"port": N}` cuando ya acepta peticiones, o
     `{"error": código}` si no pudo arrancar.
  3. Cuando stdin se cierra, el servicio termina. Así no queda huérfano aunque la aplicación caiga.
"""

import json
import os
import socket
import sys
import threading
from pathlib import Path

import uvicorn
from pydantic import BaseModel

from .api import create_app
from .database import NewerSchemaError, WrongKeyError, migrate, open_database
from .safe_logging import configure, log_error, logger

DATABASE_NAME = "journal.db"
SHUTDOWN_SECONDS = 3


class StartupMessage(BaseModel):
    token: str
    key: str
    data_dir: Path


def emit(message: dict[str, int | str]) -> None:
    print(json.dumps(message), flush=True)


class AnnouncingServer(uvicorn.Server):
    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets=sockets)
        if sockets and self.started:
            emit({"port": sockets[0].getsockname()[1]})


def stop_when_parent_closes(server: uvicorn.Server) -> None:
    while sys.stdin.readline():
        pass
    server.should_exit = True
    # Si una petición se queda colgada, el proceso termina de todos modos.
    timer = threading.Timer(SHUTDOWN_SECONDS, os._exit, args=(1,))
    timer.daemon = True
    timer.start()


def main() -> int:
    message = StartupMessage.model_validate_json(sys.stdin.readline())
    message.data_dir.mkdir(parents=True, exist_ok=True)
    configure(message.data_dir / "logs")
    try:
        engine = open_database(message.data_dir / DATABASE_NAME, bytes.fromhex(message.key))
        version = migrate(engine)
    except WrongKeyError:
        emit({"error": "wrong_key"})
        return 2
    except NewerSchemaError:
        emit({"error": "newer_schema"})
        return 3
    except Exception as error:
        log_error("arranque", error)
        emit({"error": "database_failed"})
        return 4

    logger.info("Servicio iniciado, esquema %s", version)
    config = uvicorn.Config(
        create_app(engine, message.token), log_config=None, access_log=False, lifespan="off"
    )
    server = AnnouncingServer(config)
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    threading.Thread(target=stop_when_parent_closes, args=(server,), daemon=True).start()
    server.run(sockets=[listener])
    engine.dispose()
    logger.info("Servicio detenido")
    return 0


if __name__ == "__main__":
    sys.exit(main())
