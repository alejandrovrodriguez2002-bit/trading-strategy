"""Base SQLite cifrada con SQLCipher."""

from pathlib import Path
from typing import Any

import sqlcipher3.dbapi2 as sqlcipher
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, event

KEY_BYTES = 32


class WrongKeyError(Exception):
    """La clave no abre la base, o el archivo no es una base válida."""


class NewerSchemaError(Exception):
    """La base la creó una versión más reciente de la aplicación."""


def open_database(path: Path, key: bytes) -> Engine:
    if len(key) != KEY_BYTES:
        raise ValueError("La clave debe tener 32 bytes")

    def connect() -> Any:
        connection = sqlcipher.connect(str(path), isolation_level=None, check_same_thread=False)
        try:
            # `key.hex()` solo contiene [0-9a-f]; PRAGMA no admite parámetros.
            connection.execute(f"PRAGMA key = \"x'{key.hex()}'\"")
            connection.execute("SELECT count(*) FROM sqlite_master").fetchone()
        except sqlcipher.DatabaseError as error:
            connection.close()
            if "not a database" in str(error):
                raise WrongKeyError from None
            raise
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    engine = create_engine("sqlite://", module=sqlcipher, creator=connect)

    # El controlador queda en autocommit y SQLAlchemy abre la transacción de forma explícita:
    # así también el DDL de las migraciones se revierte si algo falla.
    @event.listens_for(engine, "begin")
    def begin(connection: Any) -> None:
        connection.exec_driver_sql("BEGIN")

    return engine


def _alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    return config


def migrate(engine: Engine) -> str:
    """Lleva la base a la última versión y devuelve la versión resultante."""
    config = _alembic_config()
    script = ScriptDirectory.from_config(config)
    known = {revision.revision for revision in script.walk_revisions()}
    with engine.begin() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
        if current is not None and current not in known:
            raise NewerSchemaError
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    return schema_version(engine)


def schema_version(engine: Engine) -> str:
    with engine.connect() as connection:
        revision = MigrationContext.configure(connection).get_current_revision()
    if revision is None:
        raise RuntimeError("La base no tiene esquema")
    return revision
