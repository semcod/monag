# Ticket 196: Enable enqueue_on_done in monag github.planfile.yaml

- **ID**: ticket-196
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-23

## Goal and scope

Declare `integrations.github.sync.enqueue_on_done: true` in `.planfile/github.planfile.yaml` under the `integration` workstream to clear `GOV-PLANFILE-SYNC-002` without modifying `.governance/manifest.json`.

## Acceptance criteria

- [x] AC-01: `.planfile/github.planfile.yaml` declares `integrations.github.sync.enqueue_on_done: true` and passes `governance-check`, `standard_pack_check`, and `pytest`.
