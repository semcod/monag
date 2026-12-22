# Ticket 189: Record and deduplicate dispatched autodiagnosis tasks in autodiag_store (PLF-29797)

- **ID**: ticket-189
- **Planfile**: PLF-29797
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

`autodiag_store.record_dispatched_task()` and `autodiag_store.is_task_already_dispatched()` were implemented and unit-tested in `src/monag/autodiag_store.py`, but `dispatch_tickets_to_planfile()` never invoked them, leaving `dispatched_tasks` empty across 1509+ snapshots.

This ticket adds optional `db` support to `dispatch_tickets_to_planfile()` (recording only after a successful sprint YAML write, skipping already-dispatched fingerprints with `skipped_dispatched`), passes the already-open `database` from `src/monag/cli.py`, and adds regression tests covering recording, cross-sprint deduplication, and failed-write rollback accounting.

Note: no background systemd timer automatically invokes `monag autodiagnose --feed-planfile`; this change fixes persistence and deduplication whenever dispatch runs.

## Acceptance criteria

- [x] AC-01: `dispatch_tickets_to_planfile(..., db=...)` checks `is_task_already_dispatched()` before queueing and tracks `skipped_dispatched`.
- [x] AC-02: `record_dispatched_task()` runs only after `sprint_file.write_text()` succeeds; write failures decrement `dispatched` and leave `dispatched_tasks` unchanged.
- [x] AC-03: `src/monag/cli.py` passes `db=database` into `dispatch_tickets_to_planfile()`.
- [x] AC-04: Focused unit tests pass and `governance-check.sh` reports `GOV-PASS`.
