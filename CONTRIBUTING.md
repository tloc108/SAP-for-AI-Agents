# Contributing to SAP

Thanks for helping build an open standard for AI agents.

## Ways to contribute

- **Spec proposals:** open an issue titled `[spec] ...` describing the problem, the proposed change and whether it is backwards compatible (see SPEC.md §7).
- **Framework adapters:** wrappers that make LangChain, CrewAI, AutoGen, ADK and other frameworks SAP-compliant with minimal code.
- **Bug reports:** include the output of `python sap_validate.py ...`.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

All pull requests must keep `pytest` green. Changes to `schemas/` must be reflected in `SPEC.md` and covered by a test.
