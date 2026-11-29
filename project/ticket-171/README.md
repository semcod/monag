# Ticket 171: Use a bounded response window for Planfile readiness facts

- **ID**: ticket-171
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-11-29

## Goal and scope

Continue the authorized autonomy diagnosis and repair work (SESSION_EXECUTION_AUTHORIZATION). The live central Planfile returned a typed HTTP 503 after about 4.5 seconds. Allow the scheduled queue-readiness check enough time to report the response code within its service budget.

## Acceptance criteria

- [x] AC-01: A bounded Planfile readiness probe preserves delayed provider evidence, including `ticket_index_stale`, and accepts scoped HTTP 200 responses.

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
| Estimated effort | 47 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
