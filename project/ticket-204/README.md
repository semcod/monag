# Ticket 204: Read strategy tasks in planfile.yaml as templates

- **ID**: ticket-204
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2027-01-02

## Goal and scope

Fix issue #237. The owner approved this work on 2027-01-02.

## Acceptance criteria

- [x] AC-01: Strategy tasks without an ID are reported as templates and do not block.
- [x] AC-02: A real ticket without a stable ID still blocks in tickets, in the sprint store and when only some tasks have an ID.
- [x] AC-03: The recognition rule is written in strategy_templates and a file that does not match it stays blocking.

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
