"""Prueba el proceso real. `TIJ_SERVICE_EXE` permite repetirla con el ejecutable empaquetado."""

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

import pytest

COMMAND = (
    [os.environ["TIJ_SERVICE_EXE"]]
    if "TIJ_SERVICE_EXE" in os.environ
    else [sys.executable, "-m", "tij_service"]
)


def start(data_dir: Path, key: str) -> tuple[subprocess.Popen[str], dict[str, Any]]:
    process = subprocess.Popen(
        COMMAND, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8"
    )
    assert process.stdin and process.stdout
    process.stdin.write(json.dumps({"token": "t", "key": key, "data_dir": str(data_dir)}) + "\n")
    process.stdin.flush()
    return process, json.loads(process.stdout.readline())


def test_serves_and_stops_when_parent_closes(tmp_path: Path) -> None:
    data_dir = tmp_path / "carpeta con ñ y espacios"
    process, message = start(data_dir, "ab" * 32)
    try:
        request = urllib.request.Request(
            f"http://127.0.0.1:{message['port']}/v1/health", headers={"Authorization": "Bearer t"}
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            assert json.load(response)["schema_version"] == "0001"
        assert process.stdin
        process.stdin.close()
        assert process.wait(timeout=6) == 0
    finally:
        process.kill()

    process, message = start(data_dir, "cd" * 32)
    assert message == {"error": "wrong_key"}
    assert process.wait(timeout=6) == 2


@pytest.mark.skipif(sys.platform != "win32", reason="Comportamiento de Windows")
def test_windows_releases_database_file(tmp_path: Path) -> None:
    process, _ = start(tmp_path, "ab" * 32)
    process.communicate(timeout=6)
    (tmp_path / "journal.db").unlink()
