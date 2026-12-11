# Ticket 178: status: report host memory pressure so the agent dashboard explains slow sessions

- **ID**: ticket-178
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-11

## Goal and scope

`monag status` lists agents, checkouts and repositories, but nothing about the
host they run on. On 2026-12-11 that gap hid the cause of slow sessions: RAM
looked healthy while swap filled and `Committed_AS` reached 250% of
`CommitLimit`.

In scope: `src/monag/resources.py` reads `MemTotal`/`MemAvailable`/`Swap*`/
`CommitLimit`/`Committed_AS` and PSI memory `full avg10`, and
`monitor.snapshot` exposes it as `host` in the status payload.

Out of scope: rendering changes in `panel.py`, any kill or cleanup, and any
change to the repository scan deadline.

## Acceptance criteria

- [x] AC-01: `monag status --json` contains `host` with `ramPercent`,
  `swapPercent`, `commitPercent`, `memoryPressureFull` and the crossed
  `signals`.
- [x] AC-02: a missing `/proc/pressure/memory` reports `None` and adds no
  signal; a host without swap never reports full swap.
- [x] AC-03: every status snapshot publishes one bounded evaluation to the
  loopback UriBus as `MONAG_<SIGNAL>_PRESSURE` (or `MONAG_CLEAN`) through
  `proc://uribus/eval/record`, fail-open and opt-in via `MONAG_URIBUS_URL` /
  `MONAG_EMIT_URIBUS`.

## Session authorization

SESSION_EXECUTION_AUTHORIZATION: on 2026-12-11 the user asked ("zbadaj co
powoduje tak szybkie zajmowanie zasobów na bazie monag, reflex, hostguard,
fixos i zaktualizuj, popraw projekty, które mają za zadanie chronić PC przed
nagłym zawieszeniem na skutek braku zasobów").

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
| Estimated effort | 54 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
