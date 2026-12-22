# Ticket 187: Handle gh api rate_limit call in cooldown test

- **ID**: ticket-187
- **Planfile**: `PLF-29799`
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

Update `TestProcacheIntegration.test_rate_limit_triggers_cooldown` in `tests/test_procache_integration.py` so the mock separates `gh api rate_limit` probes issued by `procache` after HTTP 429 from `gh pr list` calls. Both `subactor-procache 0.1.0` and `procache 0.2.0` still issue only 1 `gh pr list` call and fail locally during cooldown.

## Acceptance criteria

- [x] AC-01: `test_rate_limit_triggers_cooldown` counts `gh api rate_limit` probes separately and asserts `api_calls == 1` before and during cooldown.
- [x] AC-02: `tests/test_procache_integration.py` passes on both system Python (`19 passed, 8 subtests passed`) and isolated `procache==0.2.0` (`18 passed, 1 deselected, 8 subtests passed`), and `./project/governance-check.sh --base origin/main` passes (`0 errors, 0 warnings`).

## Authorization

`SESSION_EXECUTION_AUTHORIZATION` granted by the user's explicit request to fix dependencies and execute Planfile tickets.
