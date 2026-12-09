# Ticket 175: Fix day report integrity: collapse duplicate checkouts, true PR totals, telemetry status

- **ID**: ticket-175
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-09

## Goal and scope

`monag day` is the 24h operational delta used for fleet analysis. The
2026-12-09 fleet analysis (diagit audit, `monag day`, reflex URTLog triage)
showed three reporting defects in that report:

1. Completed Planfile tickets are counted once per checkout path. One ticket
   observed in two duplicate checkouts (`heyasa/app-heyasa-com` and
   `paxlet-com/app-heyasa-com`) was counted twice (9 instead of 7).
2. Merged and opened Pull Request totals stop at the `gh search prs` page
   limit of 100, and the `day` labels do not disclose that the number is a
   floor rather than a count.
3. Agent-run counts report `0` completed / `0` failed when the task
   telemetry directory is missing or empty, which reads as "nothing ran"
   instead of "not measured".

Scope: `src/monag/summary.py` and its tests. No change to Planfile, GitHub or
URTLog data sources, and no change to the queue metrics.

## Acceptance criteria

- [x] AC-01: Completed tickets of one repository (identified by its
  normalized `origin`) observed with the same id in several checkouts collapse
  into one entry that records the other checkout paths; tickets of different
  repositories are never merged, and checkouts without an origin are never
  merged.
- [x] AC-02: Merged and opened PR queries use the full `gh search prs` limit
  with a timeout that fits it, every PR count label discloses the limit and the
  truncation state, and a failed or timed-out query is reported as unavailable
  instead of `0`.
- [x] AC-03: Missing or empty agent-run telemetry is reported as unavailable
  instead of `0` completed / `0` failed, in JSON and Markdown.
- [x] AC-04: `pytest` and `./project/governance-check.sh` pass.

## Session authority

`SESSION_EXECUTION_AUTHORIZATION`: in the session of 2026-12-09 the repository
owner asked to analyze the last 24h with diagit, monag and reflex and to start
fixing the defects found in these three tools, and selected the "defects of
the three tools" scope. This authorizes local implementation on this ticket
branch only. It is not human-owner scope approval, review, merge or publication
approval. Lease owner: `agent:mcode`
(`.subactor/leases/ticket-175--fix-day-report-integrity.json`).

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
