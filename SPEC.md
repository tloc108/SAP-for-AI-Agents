# Standard Agent Protocol (SAP) — Specification v1.0.0

**Status:** Draft  
**License:** Apache-2.0

The key words **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT** and **MAY** are to be interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

## 1. Goals

SAP defines a minimal HTTP + JSON contract that lets any AI agent, built with any framework, be **discovered**, **invoked** and **managed** the same way. SAP standardizes the *envelope* around an agent, not how the agent thinks.

Non-goals for v1.0: agent-to-agent negotiation, multi-turn sessions, and streaming. These are planned for later minor versions (see §9).

## 2. Endpoints

All endpoints are relative to the agent's base URL. Request and response bodies are `application/json; charset=utf-8`.

| Method | Path | Requirement | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/agent/manifest` | MUST | Discovery: returns the Agent Manifest (§3). |
| `POST` | `/agent/run` | MUST | Executes a task (§4). |
| `GET` | `/agent/health` | SHOULD | Liveness probe. Returns `200` with `{"status": "ok"}`. |

## 3. Agent Manifest

The manifest is authored as `manifest.yaml` and served as JSON. It MUST validate against [`schemas/manifest.schema.json`](schemas/manifest.schema.json).

| Field | Required | Description |
| :--- | :--- | :--- |
| `protocol_version` | yes | SAP version implemented, e.g. `"1.0.0"`. |
| `agent_id` | yes | Stable, URL-safe id (`[a-z0-9-]`, 3–64 chars). |
| `version` | yes | Semver of the agent implementation. |
| `display_name` | yes | Human-readable name. |
| `description` | yes | What the agent does. Written for humans *and* LLM routers. |
| `capabilities.tools[]` | yes | Tools the agent may use: `name`, `description`, optional JSON Schema `schema`. |
| `capabilities.input_types` | yes | Accepted MIME types. |
| `capabilities.output_types` | yes | Produced MIME types. |
| `capabilities.streaming` | no | Reserved for v1.1. Defaults to `false`. |
| `execution` | no | `framework`, `entrypoint`, `runtime_env`, `timeout_seconds`. |
| `auth.type` | no | `none` (default) or `bearer`. |
| `author`, `license`, `homepage`, `tags` | no | Metadata for registries and catalogs. |

**Extensions:** any top-level key beginning with `x-` (e.g. `x-acme-pricing`) is reserved for vendor extensions and MUST be ignored by consumers that don't understand it. Any other unknown key is invalid.

## 4. Running a task

### 4.1 Request — `POST /agent/run`

Validates against [`schemas/run-request.schema.json`](schemas/run-request.schema.json).

```json
{
  "objective": "Summarize this week's news about AI agent standards",
  "input": {"max_sources": 5},
  "context": {"locale": "en-US"},
  "run_id": "client-generated-id-123"
}
```

* `objective` (string, required): the task in natural language.
* `input` (object, optional): structured parameters.
* `context` (object, optional): caller context.
* `run_id` (string, optional): if supplied, the agent SHOULD echo it in the response.

### 4.2 Response

Validates against [`schemas/run-response.schema.json`](schemas/run-response.schema.json). An agent that *ran* returns HTTP `200` even if the task failed. Task failure is expressed by `status`.

```json
{
  "protocol_version": "1.0.0",
  "run_id": "client-generated-id-123",
  "status": "completed",
  "result": {"mime_type": "text/plain", "content": "..."},
  "log": [{"step": 1, "action": "Executed tool 'web_search'", "tool": "web_search", "timestamp": "2026-01-01T12:00:00Z"}],
  "usage": {"input_tokens": 812, "output_tokens": 240},
  "started_at": "2026-01-01T12:00:00Z",
  "finished_at": "2026-01-01T12:00:03Z"
}
```

* `status` is `completed` (then `result` is REQUIRED) or `failed` (then `error` is REQUIRED).
* `log` SHOULD record each tool call, for auditability.
* `usage` MAY report tokens, cost or other accounting.

## 5. Errors

Requests that cannot be processed MUST return a non-2xx status with a body matching [`schemas/error.schema.json`](schemas/error.schema.json):

```json
{"error": {"code": "invalid_request", "message": "objective is required", "details": ["..."]}}
```

| HTTP | `code` |
| :--- | :--- |
| 400 | `invalid_request` |
| 401 | `unauthorized` |
| 404 | `not_found` |
| 405 | `method_not_allowed` |
| 415 | `unsupported_media_type` |
| 500 | `internal_error` |
| 504 | `timeout` |

`agent_error` is used inside a `failed` run response (§4.2).

## 6. Authentication

If `auth.type` is `bearer`, `POST /agent/run` MUST require `Authorization: Bearer <token>` and respond `401` otherwise. `GET /agent/manifest` and `GET /agent/health` SHOULD remain unauthenticated so agents can be discovered. Production deployments MUST use TLS.

## 7. Versioning

SAP uses semantic versioning. Minor versions only add optional fields and endpoints. A consumer that supports `1.x` MUST accept any `1.y` manifest, ignoring fields it doesn't recognize from later minor versions.

## 8. Conformance

An implementation is **SAP-compliant** when `python sap_validate.py agent <url>` reports no MUST failures. Projects may display the badge:

```markdown
![SAP compliant](https://img.shields.io/badge/SAP-v1.0%20compliant-2ea44f)
```

## 9. Roadmap (non-normative)

* **v1.1:** Streaming via Server-Sent Events (`POST /agent/run` with `Accept: text/event-stream`). Async runs (`202` + `GET /agent/runs/{run_id}`).
* **v1.2:** Bridges: export a manifest as an MCP server description and as an A2A Agent Card, so SAP agents plug into those ecosystems unchanged.
* **v2.0:** Multi-turn sessions and agent-to-agent delegation.
