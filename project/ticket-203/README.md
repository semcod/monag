# Ticket 203: Add the remaining Planfile publication runbooks

- **ID**: ticket-203
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-31

## Goal and scope

The error catalog of ticket-202 has one runbook because of the size limit. This ticket adds the
other three for the publication of diagnostics to Planfile: the store is not verified, the
publication is not confirmed, and the scope is not confirmed.
Requested by the owner on 2026-12-31 (PLF-39694).

## Acceptance criteria

- [x] AC-01: The catalog passes `logs_check.py error-adoption` with four codes.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
