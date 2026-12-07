#!/usr/bin/env bash
# Instala dependencias (si hace falta) y arranca MarketWeather en http://localhost:8000
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
exec .venv/bin/python app.py
