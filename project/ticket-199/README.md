# Ticket 199: Preserve every fresh Planfile queue measurement

- **ID**: ticket-199
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Give the protected queue collector an optional private record of the latest raw Planfile measurement. Repeated incident evidence retains its original identity, while each fresh sample carries the time and invocation of its own probe.

## Acceptance criteria

- [x] AC-01: A repeated queue failure leaves the incident fact stable and records fresh measurement evidence.
- [x] AC-02: An older observation cannot replace a newer measurement, and recovery still needs independent polls.
- [x] AC-03: The caller must select a separate private measurement path.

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
