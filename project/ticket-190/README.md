# Ticket 190: Read large Planfile history files instead of blocking the repository

- **ID**: ticket-190
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

semcod/koru has three Planfile history files of 7 to 9 MB. The reader stopped at 5 MB and reported only `ValueError`, so fleet admission refused every new task there. The owner approved the fix on 2026-12-22.

## Acceptance criteria

- [x] AC-01: History and archive files up to 20 MB are read; the active list keeps its 5 MB limit.
- [x] AC-02: A file over its limit is still an error and names the limit.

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
