# Ticket 181: Publish diagnosed incidents through scoped Planfile requests

- **ID**: ticket-181
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION under CoTutorial PLF-025 / #185. Route explicitly requested incident publication through the repository-bound Planfile API. Retain the local proposal and distinguish confirmed GitHub evidence from queued work.

## Acceptance criteria

- [x] AC-01: Securely route one incident to a configured Planfile repository with stable deduplication and proof readback.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 60 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Publication contract

Configure `MONAG_PLANFILE_PUBLICATION_ROUTES` as a JSON object mapping an allowed GitHub repository to its loopback Planfile origin, for example `{"example/service":"http://127.0.0.1:8765"}`. Use `monag autodiagnose --feed-planfile --sync-github` for explicitly requested publication. The selected store must provide its repository identity and the ticket publication status endpoint introduced in Planfile #602. See the JSON output for the diagnostic key, local ticket state and confirmed issue URL.

The incident carries a diagnostic code for human review and a stable key. The local report retains the original evidence and suggestions.
