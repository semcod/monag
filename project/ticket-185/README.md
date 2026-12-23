# Ticket 185: Prepare a disabled timer that records drift incidents in URTLog

- **ID**: ticket-185
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-17

## Goal and scope

Prepare, without enabling, a systemd user service and timer that run
`monag drift --record` (ticket-184), so declared drift incidents reach URTLog
for the Heyasa incident connector (cotutorial/cotutorial#253).

SESSION_EXECUTION_AUTHORIZATION: the owner approved rollout step 3 and the #253 plan, which names a prepared, not enabled timer (2026-12-17).

## Acceptance criteria

- [x] AC-01: Both units parse; the service records drift and treats exit status 1 (drift found) as success.
- [x] AC-02: The precheck stops the run when the executable, spec, journal directory, incident owner or environment is missing.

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
| Estimated effort | 53 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
