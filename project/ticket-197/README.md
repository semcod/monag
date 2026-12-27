# Ticket 197: Do not report a Planfile blocker when another service answers on the default port

- **ID**: ticket-197
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-27

## Goal and scope

`monag triage` listed "Planfile /tickets/discovery unhealthy (404)" as its first
P0 blocker on every run. The default URL uses port 8765, where the Koru dashboard
answers on this host. Planfile itself was healthy on another port.

A 404 from the unconfigured default URL now means that no Planfile is installed
there, like a refused connection. A configured URL is judged as before.

## Authorization

`SESSION_EXECUTION_AUTHORIZATION`: the owner asked on 2026-12-27 to create and
carry out tickets for problems that recurred in the last 12 hours.

## Acceptance criteria

- [x] AC-01: A 404 from the unconfigured default port yields no blocker; a configured URL and a stale index still do.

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
