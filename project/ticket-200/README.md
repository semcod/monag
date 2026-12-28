# Ticket 200: Use the native Reactor queue measurement envelope

- **ID**: ticket-200
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Emit the native queue envelope required by the deployed Reactor reader in the private measurement output. Its seen_at equals the timestamp of that measurement. The incident checkpoint retains its established recovery protocol.

## Acceptance criteria

- [x] AC-01: The protected Reactor reader accepts the original Monag measurement bytes, with the original measurement time.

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
