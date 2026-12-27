from pathlib import Path

import pytest
from conftest import KEY
from sqlalchemy import Engine, text

from tij_service.database import NewerSchemaError, WrongKeyError, migrate, open_database


def test_file_is_encrypted(engine: Engine, tmp_path: Path) -> None:
    with engine.begin() as c:
        c.execute(text("INSERT INTO settings VALUES ('marca', '\"texto-reconocible\"', 'x')"))
    engine.dispose()
    content = b"".join(p.read_bytes() for p in tmp_path.glob("journal.db*"))
    assert content
    assert b"SQLite format 3" not in content
    assert b"texto-reconocible" not in content


def test_wrong_key_is_rejected(engine: Engine, tmp_path: Path) -> None:
    engine.dispose()
    with pytest.raises(WrongKeyError):
        migrate(open_database(tmp_path / "journal.db", bytes(32)))


def test_data_survives_reopening_and_migrating_again(engine: Engine, tmp_path: Path) -> None:
    with engine.begin() as c:
        c.execute(text("INSERT INTO settings VALUES ('a', '1', 'x')"))
    engine.dispose()
    reopened = open_database(tmp_path / "journal.db", KEY)
    assert migrate(reopened) == "0001"
    with reopened.connect() as c:
        assert c.execute(text("SELECT value_json FROM settings WHERE key='a'")).scalar() == "1"


def test_database_from_newer_version_is_left_untouched(engine: Engine) -> None:
    with engine.begin() as c:
        c.execute(text("UPDATE alembic_version SET version_num = '9999'"))
    with pytest.raises(NewerSchemaError):
        migrate(engine)


def test_failed_transaction_rolls_back_ddl(engine: Engine) -> None:
    with pytest.raises(RuntimeError), engine.begin() as c:
        c.exec_driver_sql("CREATE TABLE temporal (id INTEGER)")
        raise RuntimeError
    with engine.connect() as c:
        found = c.execute(text("SELECT count(*) FROM sqlite_master WHERE name='temporal'"))
        assert found.scalar() == 0
