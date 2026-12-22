# Ticket 186: Depend on procache 0.2.0 from PyPI

- **ID**: ticket-186
- **Issue**: https://github.com/semcod/monag/issues/218 (`PLF-29798`)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

Replace the git-commit pin `subactor-procache @ git+https://github.com/dockuri/procache.git@72538629383fdd74ef0d8f9744a5b889af6ba0db` in `pyproject.toml` `[dependency-groups] test` with `procache>=0.2.0` from PyPI.

Note: `uv.lock` is not tracked in Git in this repository, and full `uv lock` currently fails on Python 3.10 split because the existing optional `urtlog` extra depends on `uritime-urtlog` (`requires-python >=3.11`). Changing `requires-python` or `urtlog` is out of scope for this ticket.

## Acceptance criteria

- [x] AC-01: `pyproject.toml` replaces `subactor-procache` git URL with `procache>=0.2.0`.
- [ ] AC-02: `./project/governance-check.sh --base origin/main` passes (`0 errors, 0 warnings`); note that `tests/test_procache_integration.py::test_rate_limit_triggers_cooldown` already fails with `assert 2 == 1` on both `subactor-procache 0.1.0` and `procache 0.2.0` because `procache` invokes `gh api rate_limit` after HTTP 429 and the mock counts it (`tests/**` is outside `governance` workstream scope).

## Authorization

`SESSION_EXECUTION_AUTHORIZATION` granted by the user's explicit sequential request to execute `monag #218`.
