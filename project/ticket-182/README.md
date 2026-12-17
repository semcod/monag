# Ticket 182: Attach the shared incident record to declared drift mismatches

- **ID**: ticket-182
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-17

## Goal and scope

PLF-058 (cotutorial/cotutorial#245), part of PLF-055 (#241). A monag drift
mismatch carried no shared subactor.diagnostic-finding/v1 record (D03), so the
PLF-032 acceptance built one in a test. A drift fact may now declare the
incident it represents (`incident`: repository, resource, cause).

Carrying the record in monag's Planfile publication is left out: Planfile
validates incident intake strictly (PLF-054) and that format is still open.

## Acceptance criteria

- [x] AC-01: A mismatch of a fact with an incident declaration carries a D03 record when URTLOG_INCIDENT_OWNER and URTLOG_INCIDENT_ENVIRONMENT are valid.
- [x] AC-02: Its fingerprint equals Observability's incident-evidence.mjs and the semcod/diagit record for the same lock-file/pin-drift conflict.
- [x] AC-03: Matches, undeclared facts and unconfigured hosts get no record; an invalid declaration is rejected when the spec loads.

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
