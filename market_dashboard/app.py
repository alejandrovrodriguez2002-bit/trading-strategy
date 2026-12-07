"""MarketWeather · servidor Flask. Ejecuta:  python app.py  y abre http://localhost:8000"""
import os
import sys
import traceback
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import fundamentals, mania, momentum, verdict  # noqa: E402
from core.resolve import resolve  # noqa: E402
from core.util import clean  # noqa: E402

app = Flask(__name__, static_folder="static", static_url_path="/static")


def api(fn, name):
    def wrapper():
        q = request.args.get("q", "")
        try:
            info = resolve(q)
            return jsonify(clean(fn(info)))
        except ValueError as e:
            return jsonify({"error": str(e)}), 404
        except Exception as e:  # pragma: no cover
            traceback.print_exc()
            return jsonify({"error": f"Error obteniendo datos: {e}"}), 502
    wrapper.__name__ = name
    return wrapper


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


app.get("/api/resolve")(api(lambda info: info, "resolve_ep"))
app.get("/api/fundamentals")(api(fundamentals.analyze, "fund_ep"))
app.get("/api/mania")(api(mania.analyze, "mania_ep"))
app.get("/api/momentum")(api(momentum.analyze, "mom_ep"))
app.get("/api/verdict")(api(lambda info: {**verdict.combine(info, fundamentals.analyze(info), mania.analyze(info), momentum.analyze(info))}, "verdict_ep"))

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)), threaded=True)
