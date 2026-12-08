"""Reference implementation of a Standard Agent Protocol (SAP) v1.0 agent.

Endpoints:
    GET  /agent/manifest  -> the agent manifest (JSON)
    GET  /agent/health    -> liveness probe
    POST /agent/run       -> execute a task

Run locally:   python agent_app.py
Production:    gunicorn -b 0.0.0.0:8080 agent_app:app

Environment variables:
    PORT              port to listen on (default 8080)
    SAP_MANIFEST      path to manifest (default ./manifest.yaml)
    SAP_API_TOKEN     if set, /agent/run requires "Authorization: Bearer <token>"
"""
from __future__ import annotations

import hmac
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from sap_common import PROTOCOL_VERSION, errors, load_manifest

BASE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = Path(os.environ.get("SAP_MANIFEST", BASE_DIR / "manifest.yaml"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _error(status: int, code: str, message: str, details=None):
    body = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return jsonify(body), status


# --- 1. Agent core logic ----------------------------------------------------
# Replace this function with your real agent (LangChain, AutoGen, CrewAI, an
# LLM call, ...). SAP only cares about the contract around it.
def perform_web_search(query: str) -> str:
    """Deterministic stub so the reference agent runs offline and in CI."""
    if "latest ai framework" in query.lower():
        return ("Popular AI agent frameworks include LangChain, AutoGen, CrewAI "
                "and Google's Agent Development Kit (ADK).")
    return f"Simulated search result for '{query}': found related data and generated a summary."


# --- 2. SAP application -----------------------------------------------------
def create_app(manifest_path: Path = MANIFEST_PATH) -> Flask:
    manifest = load_manifest(manifest_path)
    problems = errors("manifest", manifest)
    if problems:
        raise RuntimeError("Invalid SAP manifest:\n  " + "\n  ".join(problems))

    app = Flask(__name__)
    app.config["SAP_MANIFEST"] = manifest

    @app.errorhandler(HTTPException)
    def _http_error(exc: HTTPException):
        code = {404: "not_found", 405: "method_not_allowed",
                415: "unsupported_media_type"}.get(exc.code, "invalid_request")
        return _error(exc.code, code, exc.description)

    @app.errorhandler(Exception)
    def _unhandled(exc: Exception):
        app.logger.exception("Unhandled error")
        return _error(500, "internal_error", "Internal server error")

    @app.get("/agent/manifest")
    def get_manifest():
        """Discovery: expose the agent manifest."""
        return jsonify(app.config["SAP_MANIFEST"])

    @app.get("/agent/health")
    def health():
        m = app.config["SAP_MANIFEST"]
        return jsonify({"status": "ok", "agent_id": m["agent_id"], "version": m["version"]})

    @app.post("/agent/run")
    def run_agent():
        token = os.environ.get("SAP_API_TOKEN")
        if token:
            supplied = request.headers.get("Authorization", "")
            if not hmac.compare_digest(supplied, f"Bearer {token}"):
                return _error(401, "unauthorized", "Missing or invalid bearer token")

        if not request.is_json:
            return _error(415, "unsupported_media_type", "Content-Type must be application/json")
        data = request.get_json(silent=True)
        if data is None:
            return _error(400, "invalid_request", "Request body is not valid JSON")
        problems = errors("run-request", data)
        if problems:
            return _error(400, "invalid_request", "Request does not match the SAP run-request schema",
                          details=problems)

        run_id = data.get("run_id") or str(uuid.uuid4())
        started = _now()
        objective = data["objective"]
        try:
            content = perform_web_search(objective)
        except Exception as exc:  # agent failures are reported, not raised
            app.logger.exception("Agent error")
            return jsonify({
                "protocol_version": PROTOCOL_VERSION,
                "run_id": run_id,
                "status": "failed",
                "error": {"code": "agent_error", "message": str(exc)},
                "started_at": started,
                "finished_at": _now(),
            })

        return jsonify({
            "protocol_version": PROTOCOL_VERSION,
            "run_id": run_id,
            "status": "completed",
            "result": {"mime_type": "text/plain", "content": content},
            "log": [{
                "step": 1,
                "action": f"Executed tool 'web_search' with query: {objective!r}",
                "tool": "web_search",
                "timestamp": started,
            }],
            "started_at": started,
            "finished_at": _now(),
        })

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"SAP agent '{app.config['SAP_MANIFEST']['agent_id']}' running on http://0.0.0.0:{port}")
    app.run(host="0.0.0.0", port=port)
