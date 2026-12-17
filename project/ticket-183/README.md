# Ticket 183: Carry the shared incident record in published diagnostics

- **ID**: ticket-183
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-17

## Goal and scope

Closes the part of PLF-058 (cotutorial/cotutorial#245, #241) that ticket-182 left out.

SESSION_EXECUTION_AUTHORIZATION: User approved the work on cotutorial/cotutorial#241.

## Acceptance criteria

- [x] AC-01: A diagnostic published to Planfile carries a D03 record that Observability accepts, when the incident owner and environment are configured.
- [x] AC-02: Informational or undated observations and unconfigured hosts are published as before, without a record.
- [x] AC-03: The deduplication key does not change and no model text enters the record.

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
