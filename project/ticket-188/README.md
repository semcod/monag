# Ticket 188: Add Python 3.11 marker to urtlog extra

- **ID**: ticket-188
- **Planfile**: `PLF-29800`
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

`uv lock` failed on the Python 3.10 resolution split because the optional `urtlog` extra (`uritime-urtlog>=0.3.0`) requires Python `>=3.11`. Add `; python_version >= '3.11'` to match the existing markers for `goal`, `costs`, and `pfix` in `pyproject.toml`.

## Acceptance criteria

- [x] AC-01: `urtlog` extra declares `uritime-urtlog>=0.3.0; python_version >= '3.11'`.
- [x] AC-02: `uv lock --dry-run` (resolves `uritime-urtlog v0.4.3` across Python 3.10+ splits) and `./project/governance-check.sh --base origin/main` (`GOV-PASS: passed (0 errors, 0 warnings)`) pass.

## Authorization

`SESSION_EXECUTION_AUTHORIZATION` granted by the user's explicit request to fix dependencies and execute Planfile tickets.
