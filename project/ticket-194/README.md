# Ticket 194: Add canonical poa.process/v1 .governance/poa.json for monag

- **ID**: ticket-194
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-23

## Goal and scope

Add the canonical `poa.process/v1` contract at `.governance/poa.json` for `semcod/monag` to clear `GOV-POA-MISSING`.
Leave `.governance/manifest.json` untouched so `.governance/standard-adoption.json` managed projection digests stay intact.

## Acceptance criteria

- [x] AC-01: `.governance/poa.json` added with canonical `poa.process/v1` schema.
- [x] AC-02: `.governance/standard_pack_check.py`, `./project/governance-check.sh`, and `pytest` pass.
