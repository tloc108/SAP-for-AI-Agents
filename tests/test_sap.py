import copy
import sys
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import agent_app  # noqa: E402
import sap_validate  # noqa: E402
from sap_common import errors, load_manifest  # noqa: E402


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("SAP_API_TOKEN", raising=False)
    return agent_app.create_app().test_client()


# --- Manifest ---------------------------------------------------------------
def test_reference_manifest_is_valid():
    assert errors("manifest", load_manifest(ROOT / "manifest.yaml")) == []


@pytest.mark.parametrize("path", sorted((ROOT / "examples").glob("*.yaml")))
def test_example_manifests_are_valid(path):
    assert errors("manifest", load_manifest(path)) == []


@pytest.mark.parametrize("mutate", [
    lambda m: m.pop("agent_id"),
    lambda m: m.update(agent_id="Bad ID!"),
    lambda m: m.update(protocol_version="2.0.0"),
    lambda m: m["capabilities"].update(input_types=[]),
    lambda m: m.update(unknown_field=1),
])
def test_invalid_manifests_are_rejected(mutate):
    m = copy.deepcopy(load_manifest(ROOT / "manifest.yaml"))
    mutate(m)
    assert errors("manifest", m)


def test_vendor_extensions_allowed():
    m = copy.deepcopy(load_manifest(ROOT / "manifest.yaml"))
    m["x-acme-billing"] = {"plan": "pro"}
    assert errors("manifest", m) == []


# --- Endpoints --------------------------------------------------------------
def test_get_manifest(client):
    r = client.get("/agent/manifest")
    assert r.status_code == 200
    assert r.get_json()["agent_id"] == "basic-research-agent"


def test_health(client):
    assert client.get("/agent/health").get_json()["status"] == "ok"


def test_run_success(client):
    r = client.post("/agent/run", json={"objective": "latest AI framework", "run_id": "abc"})
    body = r.get_json()
    assert r.status_code == 200
    assert errors("run-response", body) == []
    assert body["run_id"] == "abc"
    assert "LangChain" in body["result"]["content"]


@pytest.mark.parametrize("payload", [{}, {"objective": ""}, {"objective": 5}, {"objective": "x", "bogus": 1}])
def test_run_invalid(client, payload):
    r = client.post("/agent/run", json=payload)
    assert r.status_code == 400
    assert errors("error", r.get_json()) == []


def test_run_requires_json(client):
    r = client.post("/agent/run", data="hello", content_type="text/plain")
    assert r.status_code == 415
    assert errors("error", r.get_json()) == []


def test_unknown_route_returns_sap_error(client):
    r = client.get("/nope")
    assert r.status_code == 404
    assert errors("error", r.get_json()) == []


def test_agent_failure_reported(client, monkeypatch):
    def boom(_):
        raise RuntimeError("upstream down")
    monkeypatch.setattr(agent_app, "perform_web_search", boom)
    body = client.post("/agent/run", json={"objective": "x"}).get_json()
    assert body["status"] == "failed"
    assert errors("run-response", body) == []


def test_bearer_auth(client, monkeypatch):
    monkeypatch.setenv("SAP_API_TOKEN", "s3cret")
    assert client.post("/agent/run", json={"objective": "x"}).status_code == 401
    r = client.post("/agent/run", json={"objective": "x"}, headers={"Authorization": "Bearer s3cret"})
    assert r.status_code == 200


# --- Conformance validator against a real HTTP server -----------------------
@pytest.fixture()
def live_server(monkeypatch):
    monkeypatch.delenv("SAP_API_TOKEN", raising=False)
    server = make_server("127.0.0.1", 0, agent_app.create_app())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_validator_passes_reference_agent(live_server):
    results = sap_validate.check_agent(live_server)
    failed = [r for r in results if not r.passed]
    assert failed == [], failed


def test_validator_cli_manifest():
    assert sap_validate.main(["manifest", str(ROOT / "manifest.yaml")]) == 0
