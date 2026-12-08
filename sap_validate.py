#!/usr/bin/env python3
"""SAP conformance validator.

Usage:
    python sap_validate.py manifest path/to/manifest.yaml
    python sap_validate.py agent http://localhost:8080 [--token TOKEN]

Exit code 0 means every MUST-level check passed.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

from sap_common import errors, load_manifest

GREEN, RED, YELLOW, RESET = "\033[32m", "\033[31m", "\033[33m", "\033[0m"


@dataclass
class Check:
    name: str
    passed: bool
    level: str = "MUST"  # MUST failures fail the run; SHOULD failures only warn
    detail: str = ""


def _print(results: list[Check], color: bool) -> bool:
    def c(code, text):
        return f"{code}{text}{RESET}" if color else text

    ok = True
    for r in results:
        if r.passed:
            tag = c(GREEN, "PASS")
        elif r.level == "MUST":
            tag, ok = c(RED, "FAIL"), False
        else:
            tag = c(YELLOW, "WARN")
        print(f"[{tag}] {r.level:<6} {r.name}")
        if r.detail and not r.passed:
            for line in r.detail.splitlines():
                print(f"         {line}")
    total_must = sum(r.level == "MUST" for r in results)
    passed_must = sum(r.level == "MUST" and r.passed for r in results)
    print()
    print(c(GREEN if ok else RED,
            f"{'SAP-COMPLIANT' if ok else 'NOT COMPLIANT'}: {passed_must}/{total_must} required checks passed"))
    return ok


def check_manifest_file(path: str) -> list[Check]:
    try:
        manifest = load_manifest(path)
    except Exception as exc:  # noqa: BLE001
        return [Check("Manifest is readable YAML", False, detail=str(exc))]
    probs = errors("manifest", manifest)
    return [
        Check("Manifest is readable YAML", True),
        Check("Manifest matches SAP manifest schema", not probs, detail="\n".join(probs)),
    ]


def check_agent(base_url: str, token: str | None = None, timeout: float = 30.0) -> list[Check]:
    import requests

    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    results: list[Check] = []

    def get_json(resp):
        try:
            return resp.json()
        except ValueError:
            return None

    # 1. Manifest discovery
    try:
        r = requests.get(f"{base}/agent/manifest", headers=headers, timeout=timeout)
    except requests.RequestException as exc:
        return [Check("GET /agent/manifest reachable", False, detail=str(exc))]
    body = get_json(r)
    results.append(Check("GET /agent/manifest returns 200 JSON",
                         r.status_code == 200 and isinstance(body, dict),
                         detail=f"HTTP {r.status_code}"))
    if isinstance(body, dict):
        probs = errors("manifest", body)
        results.append(Check("Manifest matches SAP manifest schema", not probs, detail="\n".join(probs)))

    # 2. Health
    r = requests.get(f"{base}/agent/health", timeout=timeout)
    results.append(Check("GET /agent/health returns 200", r.status_code == 200,
                         level="SHOULD", detail=f"HTTP {r.status_code}"))

    # 3. Valid run
    r = requests.post(f"{base}/agent/run", json={"objective": "SAP conformance probe", "run_id": "sap-probe-1"},
                      headers=headers, timeout=timeout)
    body = get_json(r)
    results.append(Check("POST /agent/run returns 200 JSON", r.status_code == 200 and isinstance(body, dict),
                         detail=f"HTTP {r.status_code}: {r.text[:300]}"))
    if isinstance(body, dict):
        probs = errors("run-response", body)
        results.append(Check("Run response matches SAP run-response schema", not probs,
                             detail="\n".join(probs)))
        results.append(Check("Run response echoes caller run_id", body.get("run_id") == "sap-probe-1",
                             level="SHOULD", detail=f"got {body.get('run_id')!r}"))

    # 4. Invalid run is rejected with a standard error
    r = requests.post(f"{base}/agent/run", json={"not_objective": 1}, headers=headers, timeout=timeout)
    body = get_json(r)
    results.append(Check("Invalid run request is rejected with HTTP 400", r.status_code == 400,
                         detail=f"HTTP {r.status_code}"))
    probs = errors("error", body) if body is not None else ["response is not JSON"]
    results.append(Check("Error body matches SAP error schema", not probs, detail="\n".join(probs)))

    # 5. Auth enforcement (only meaningful when a token was supplied)
    if token:
        r = requests.post(f"{base}/agent/run", json={"objective": "unauthenticated probe"}, timeout=timeout)
        results.append(Check("Unauthenticated run is rejected with HTTP 401", r.status_code == 401,
                             detail=f"HTTP {r.status_code}"))

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate SAP manifests and live agents.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest", help="validate a manifest file")
    m.add_argument("path")
    a = sub.add_parser("agent", help="run conformance checks against a live agent")
    a.add_argument("url")
    a.add_argument("--token", help="bearer token, if the agent requires auth")
    a.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args(argv)

    if args.cmd == "manifest":
        results = check_manifest_file(args.path)
    else:
        results = check_agent(args.url, args.token, args.timeout)
    color = sys.stdout.isatty() and not args.no_color
    return 0 if _print(results, color) else 1


if __name__ == "__main__":
    sys.exit(main())
