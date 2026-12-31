# Ticket 202: Add an error catalog and an owner for the errors folder

- **ID**: ticket-202
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-31

## Goal and scope

`wellman check` reports GOV-LOGS-MISSING because the repository has no error catalog, and no
workstream owned `errors/**`. The governance workstream now owns it, like in the current
`wellmanifest/new-project` template.

The catalog starts with three runbooks for the publication to Planfile. Three more follow in
a separate ticket because of the size limit.
Requested by the owner on 2026-12-31 (PLF-39694).

## Acceptance criteria

- [x] AC-01: The catalog passes `logs_check.py error-adoption`.
- [x] AC-02: `wellman check` no longer reports GOV-LOGS-MISSING.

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
| Estimated effort | 44 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
