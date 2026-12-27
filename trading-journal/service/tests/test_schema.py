"""Garantías del esquema. Todos los registros son sintéticos y solo existen en estas pruebas."""

from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

T = "2020-01-01T00:00:00.000Z"
LATER = "2020-01-02T00:00:00.000Z"


@pytest.fixture
def db(engine: Engine) -> Any:
    with engine.connect() as c:
        for sql in (
            f"INSERT INTO accounts VALUES (1,'test','A','demo',NULL,'USD',NULL,'{T}')",
            "INSERT INTO instruments (id,broker,epic) VALUES (1,'test','X')",
            f"INSERT INTO sync_runs (id,account_id,started_at,status) VALUES (1,1,'{T}','ok')",
            "INSERT INTO broker_records (id,account_id,sync_run_id,resource,payload_json,"
            f"payload_sha256,received_at) VALUES (1,1,1,'activity','{{}}','h','{T}')",
            "INSERT INTO media (id,kind,relative_path,sha256,bytes,mime,captured_at)"
            f" VALUES (1,'audio','a','h',1,'audio/flac','{T}')",
            f"INSERT INTO transcripts VALUES (1,1,'e','1','es','texto','{T}')",
            "INSERT INTO transcript_segments VALUES (1,1,0,0,1,'entré con miedo')",
            "INSERT INTO ai_runs (id,purpose,provider,model,prompt_version,is_external,"
            f"input_manifest_json,status,created_at) VALUES (1,'t','p','m','1',0,'[]','ok','{T}')",
        ):
            run(c, sql)
        c.commit()
        yield c


def run(c: Connection, sql: str) -> Any:
    return c.exec_driver_sql(sql)


def trade(id_: int, opened: str = T, closed: str = T, state: str = "complete", gaps: str = "[]"):
    return (
        "INSERT INTO trades (id,account_id,instrument_id,grouping_key,grouping_version,direction,"
        "status,opened_at,closed_at,completeness,missing_fields_json,updated_at) VALUES "
        f"({id_},1,1,'g{id_}',1,'long','closed','{opened}','{closed}','{state}','{gaps}','{T}')"
    )


def claim(kind: str, category: str) -> str:
    return f"INSERT INTO claims VALUES (1,1,NULL,'{kind}','{category}','x',1,'{T}')"


def assert_rejected(c: Connection, *statements: str) -> None:
    with pytest.raises(IntegrityError):
        for sql in statements:
            run(c, sql)
        c.commit()
    c.rollback()


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE broker_records SET payload_json='[]'",
        "DELETE FROM broker_records",
        "UPDATE transcripts SET full_text='otro'",
        "UPDATE transcript_segments SET text='otro'",
        "UPDATE media SET sha256='otro'",
    ],
)
def test_originals_are_immutable(db: Connection, sql: str) -> None:
    assert_rejected(db, sql)


def test_same_broker_record_is_stored_once(db: Connection) -> None:
    assert_rejected(
        db,
        "INSERT INTO broker_records (account_id,sync_run_id,resource,payload_json,payload_sha256,"
        f"received_at) VALUES (1,1,'activity','{{}}','h','{T}')",
    )


def test_trade_with_gaps_cannot_be_complete(db: Connection) -> None:
    assert_rejected(db, trade(1, gaps='["net_pnl"]'))


def test_trade_cannot_close_before_opening(db: Connection) -> None:
    assert_rejected(db, trade(1, opened=LATER))


def test_cash_movement_belongs_to_one_trade(db: Connection) -> None:
    run(db, trade(1))
    run(db, trade(2))
    run(
        db,
        f"INSERT INTO cash_movements VALUES (1,1,'c',NULL,'trade_pnl','TRADE','35','USD','{T}',1)",
    )
    run(db, "INSERT INTO trade_cash_movements VALUES (1,1)")
    db.commit()
    assert_rejected(db, "INSERT INTO trade_cash_movements VALUES (2,1)")


@pytest.mark.parametrize("category", ["emotion", "intention"])
def test_ai_cannot_infer_emotions_or_intentions(db: Connection, category: str) -> None:
    assert_rejected(db, claim("ai_inference", category))


def test_claim_without_evidence_is_rejected(db: Connection) -> None:
    assert_rejected(db, claim("ai_inference", "mistake"))


def test_statement_needs_voice_or_note(db: Connection) -> None:
    assert_rejected(
        db,
        claim("trader_statement", "emotion"),
        "INSERT INTO claim_evidence (id,claim_id,media_id) VALUES (1,1,1)",
    )


def test_declared_emotion_with_quote_is_accepted(db: Connection) -> None:
    run(db, claim("trader_statement", "emotion"))
    run(db, "INSERT INTO claim_evidence (id,claim_id,segment_id,quote) VALUES (1,1,1,'miedo')")
    db.commit()
    assert db.execute(text("SELECT count(*) FROM claims")).scalar() == 1


def test_text_search_ignores_accents(db: Connection) -> None:
    run(
        db,
        "INSERT INTO search_documents (id,source_table,source_id,body) "
        "VALUES (1,'x',1,'Barrida en la sesión de Londres')",
    )
    found = run(db, "SELECT rowid FROM search_fts WHERE search_fts MATCH 'sesion'").scalar()
    assert found == 1
