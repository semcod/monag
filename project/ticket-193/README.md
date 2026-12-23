# Ticket 193: Report partial history coverage

- **ID**: ticket-193
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-23

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION: the owner approved a fix that makes the history
report show the real range of its data (PLF-34934). One recent event was enough
to report a whole window as `covered`. The report now names the start and end of
the history and the covered share, and calls a short history `partial`.

## Acceptance criteria

- [x] AC-01: A history that covers less than 90% of the window is `partial` and does not establish fleet health.
- [x] AC-02: JSON, plain and Markdown reports show the covered share and range.
- [x] AC-03: The monag test suite and `governance-check.sh` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 60 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
