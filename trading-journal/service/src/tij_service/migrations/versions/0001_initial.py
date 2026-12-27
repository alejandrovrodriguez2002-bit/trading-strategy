"""Esquema inicial."""

import sqlite3
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None


def split_statements(script: str) -> list[str]:
    """Separa el script respetando los `;` internos de los triggers."""
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer)
            buffer = ""
    return statements


def upgrade() -> None:
    script = Path(__file__).with_name("0001_initial.sql").read_text(encoding="utf-8")
    for statement in split_statements(script):
        op.get_bind().exec_driver_sql(statement)


def downgrade() -> None:
    raise NotImplementedError("El esquema inicial no se revierte: se restaura una copia.")
