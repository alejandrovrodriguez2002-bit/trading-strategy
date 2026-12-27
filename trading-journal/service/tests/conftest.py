from pathlib import Path

import pytest
from sqlalchemy import Engine

from tij_service.database import migrate, open_database

KEY = bytes(range(32))


@pytest.fixture
def engine(tmp_path: Path) -> Engine:
    engine = open_database(tmp_path / "journal.db", KEY)
    migrate(engine)
    return engine
