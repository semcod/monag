# Ticket 184: Record declared drift incidents in URTLog

- **ID**: ticket-184
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-17

## Goal and scope

PLF for cotutorial/cotutorial#253.

SESSION_EXECUTION_AUTHORIZATION: User told the session to continue with rollout step 3 and the incident path.

## Acceptance criteria

- [x] AC-01: A mismatch of a fact with an incident declaration becomes a failed URTLog event of source monag with the shared incident record; a repeated check within half of the record's validity adds nothing, and a later match adds one resolved event with the same fingerprint.
- [x] AC-02: An unavailable copy, a fact without a declaration and a host without incident scope or URTLOG_STATE_DIR write nothing; drift without --record stays read-only.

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
| Estimated effort | 54 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
