# Ticket 172: Create missing parent directory in delivery_snapshot.save_projection

- **ID**: ticket-172
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-11-30

## Goal and scope

Fix `monag.delivery_snapshot.save_projection` so unattended snapshot runs (including
`monag-worktree-continuation.service` writing into
`~/.local/state/worktree-completion-20260919/monag-resume-scheduled.json`) do not crash
with `FileNotFoundError` when `destination.parent` does not yet exist, while refusing
symlinked destinations or parent directories:
- Reject symlinked `destination` or `destination.parent` with `ValueError`.
- Create missing `destination.parent` directories with `mode=0o700` before staging the
  temporary file via `NamedTemporaryFile(..., dir=parent)`.
- Add regression unit tests in `tests/test_delivery_snapshot.py`.

## Acceptance criteria

- [x] AC-01: `delivery_snapshot.save_projection()` creates missing parent directories with `mode=0o700` and preserves atomic replacement semantics.
- [x] AC-02: `delivery_snapshot.save_projection()` rejects symlinked destinations and symlinked parent directories with `ValueError`.
- [x] AC-03: `tests/test_delivery_snapshot.py`, `./project/governance-check.sh` (`GOV-PASS`), and `wellman check` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
