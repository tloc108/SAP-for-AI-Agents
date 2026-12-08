# Standard Agent Protocol (SAP)

[![CI](https://github.com/tloc108/SAP-for-AI-Agents/actions/workflows/ci.yml/badge.svg)](https://github.com/tloc108/SAP-for-AI-Agents/actions/workflows/ci.yml)
[![SAP v1.0](https://img.shields.io/badge/SAP-v1.0%20compliant-2ea44f)](SPEC.md)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

**One contract to deploy, discover and run any AI agent, whatever framework it's built on.**

LangChain, AutoGen, CrewAI, ADK and in-house agents all expose themselves differently. Every new agent means new glue code, new deployment scripts and new monitoring. SAP is **not another agent framework**. It is a small, testable contract that any agent can implement in an afternoon:

```
GET  /agent/manifest   → who I am and what I can do
POST /agent/run        → do this task, return a standard result
GET  /agent/health     → am I alive?
```

If your agent speaks SAP, any SAP-aware platform can host, route to, audit and swap it without custom code.

## Why SAP

| | Without SAP | With SAP |
| :--- | :--- | :--- |
| **Integrating a new agent** | Read its docs, write an adapter | Point at its URL |
| **Swapping frameworks** | Rewrite callers | Change nothing upstream |
| **Auditing what an agent did** | Framework-specific logs | Standard `log[]` of every tool call |
| **Proving compatibility** | "Trust us" | `sap_validate.py` pass/fail report |

## Quickstart (2 minutes)

```bash
git clone https://github.com/tloc108/SAP-for-AI-Agents.git
cd SAP-for-AI-Agents
pip install -r requirements.txt
python agent_app.py
```

In another terminal:

```bash
curl -s localhost:8080/agent/manifest
curl -s -X POST localhost:8080/agent/run \
  -H 'Content-Type: application/json' \
  -d '{"objective": "latest AI framework"}'
```

Or with Docker:

```bash
docker build -t sap-agent . && docker run -p 8080:8080 sap-agent
```

## Is my agent compliant?

```bash
python sap_validate.py manifest path/to/manifest.yaml
python sap_validate.py agent http://localhost:8080
```

```
[PASS] MUST   GET /agent/manifest returns 200 JSON
[PASS] MUST   Manifest matches SAP manifest schema
[PASS] SHOULD GET /agent/health returns 200
[PASS] MUST   POST /agent/run returns 200 JSON
[PASS] MUST   Run response matches SAP run-response schema
[PASS] SHOULD Run response echoes caller run_id
[PASS] MUST   Invalid run request is rejected with HTTP 400
[PASS] MUST   Error body matches SAP error schema

SAP-COMPLIANT: 6/6 required checks passed
```

Passing agents can display the badge: `![SAP compliant](https://img.shields.io/badge/SAP-v1.0%20compliant-2ea44f)`

## Wrap your own agent

1. Copy `agent_app.py` and `manifest.yaml`.
2. Replace `perform_web_search()` with a call into your agent (LangChain chain, CrewAI crew, raw LLM call, anything).
3. Edit `manifest.yaml` to describe your agent's id, tools and MIME types.
4. Run `python sap_validate.py agent http://localhost:8080` until it's green.

See [`examples/`](examples/) for a manifest describing a LangChain-based agent.

## What's in this repo

| Path | Purpose |
| :--- | :--- |
| [`SPEC.md`](SPEC.md) | The normative v1.0 protocol specification |
| [`schemas/`](schemas/) | JSON Schemas for manifest, run request/response and errors |
| [`agent_app.py`](agent_app.py) | Reference agent (Flask), with optional bearer auth via `SAP_API_TOKEN` |
| [`sap_validate.py`](sap_validate.py) | Conformance checker for manifests and live agents |
| [`tests/`](tests/) | Test suite (`pytest`) |

## How SAP relates to MCP and A2A

* **MCP** (Model Context Protocol) standardizes how a model calls *tools*. SAP standardizes how a platform calls a whole *agent*. An SAP agent can use MCP tools internally.
* **A2A** (Agent2Agent) targets rich agent-to-agent conversations. SAP is deliberately smaller: one request, one result, aimed at deploying and operating agents. Bridges to MCP and A2A are on the [roadmap](SPEC.md#9-roadmap-non-normative).

## Roadmap

- [x] v1.0 spec, JSON Schemas, reference agent, conformance validator
- [ ] Streaming (SSE) and async runs
- [ ] `pip install` package and TypeScript SDK
- [ ] Export to MCP / A2A Agent Card
- [ ] Public registry of compliant agents

## Contributing

SAP is meant to be shaped by the people who build agents. Open an issue to propose spec changes, or add an adapter for your favourite framework. See [CONTRIBUTING.md](CONTRIBUTING.md).

Licensed under [Apache-2.0](LICENSE).
