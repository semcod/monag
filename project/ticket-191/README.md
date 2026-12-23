# Ticket 191: feat(drift): support RFC 6901 JSON Pointer paths for dotted JSON keys

- **ID**: ticket-191
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-22

## Goal and scope

Support RFC 6901 JSON Pointer resolution in `monag.drift._json_path` when `source["json"]` begins with `/` (unescaping `~1` before `~0`), so flat dotted JSON keys such as `"/configured/sensor.ai01.zero"` from `http://displaynet.local:8100/api/v3/hardware/stacknet/configuration` resolve without breaking existing dotted-path (`a.b.c`) specs. Unblocks `oqlos/oql-scenario#29` Proposal 2.

## Acceptance criteria

- [x] AC-01: `source["json"]` starting with `/` resolves keys containing literal dots, empty keys, list indices, and `~1`/`~0` escapes per RFC 6901 (`~1` unescaped before `~0`).
- [x] AC-02: Existing dotted paths (`a.b.c`) and missing-path `SourceError` behavior remain unchanged.
- [x] AC-03: Unit tests in `tests/test_drift.py` cover HTTP and `jsonfile` sources, dotted keys, escaped keys, list indices, empty key, and error cases.
