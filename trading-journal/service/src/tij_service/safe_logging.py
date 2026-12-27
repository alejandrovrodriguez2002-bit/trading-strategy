"""Registro de errores sin datos sensibles.

Los mensajes de excepción pueden contener importes, rutas o texto del trader. Por eso solo se
escribe el tipo de error y las posiciones del código, nunca el mensaje ni las variables.
"""

import logging
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

logger = logging.getLogger("tij")


def configure(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        log_dir / "service.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False


def describe(error: BaseException) -> str:
    frames = traceback.extract_tb(error.__traceback__)
    where = " < ".join(f"{Path(f.filename).name}:{f.lineno}" for f in reversed(frames))
    return f"{type(error).__name__} en {where or 'origen desconocido'}"


def log_error(context: str, error: BaseException) -> None:
    logger.error("%s: %s", context, describe(error))
