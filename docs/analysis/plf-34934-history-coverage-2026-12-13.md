---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "plf-34934-history-coverage-2026-12-13",
  "kind": "analysis",
  "scope": "repository",
  "version": 1,
  "title": "Monag history coverage is not window coverage (PLF-34934, 2026-12-13)",
  "status": "accepted",
  "owner": "semcod/monag",
  "created": "2026-12-13",
  "updated": "2026-12-23",
  "review_after": "2027-01-23",
  "source_revision": "d7795ce1a7e2b68bd4ccf8a08ecd26c6d803abfb",
  "affected_repositories": [
    "semcod/monag"
  ],
  "evidence": [
    "repo://semcod/monag/src/monag/history.py",
    "repo://semcod/monag/src/monag/cli.py"
  ]
}
---

# Monag history coverage is not window coverage

<!-- docs:section question -->
## Question

Does `history.coverage(hours=12)` show how much of the requested window the
history store really covers, and why is the stored history so short?

<!-- docs:section scope -->
## Scope

The history store on one workstation, observed on 2026-12-13 and again on
2026-12-23, and `src/monag/history.py` at the source revision above. No code or
test changes here.

<!-- docs:section method -->
## Method

1. Count events by kind and read the first and last event time in the store,
   opened read-only.
2. Compare the span with the 12-hour window and with the coverage status.
3. Read the retention rules in the code and repeat the count ten days later.

<!-- docs:section evidence -->
## Evidence

Observed on 2026-12-13 at 23:38 UTC:

- 598 events in one scope, from 23:03:55 to 23:37:27 UTC: a span of 33m32s.
- 496 file-churn events (361 `file_observed`, 135 `file_no_longer_dirty`),
  48 `commit_observed`, 29 `child_observed`, 17 `child_disappeared`,
  6 `agent_changed`, 1 `agent_observed` and 1 `agent_disappeared`.
- No `task_observed` events.

Observed on 2026-12-23 at 17:08 UTC:

- 330 events from 16:24:26 to 16:57:29 UTC: a span of 33m03s, in three samples
  about 16 minutes apart. Event ids run from 75944 to 76273.
- No `task_observed` events.
- The scheduled recorder finished at 16:57:29 UTC, but the store file was
  modified again at 16:58:54 UTC.

<!-- docs:section facts -->
## Facts

- `coverage()` returns `coverage_status=covered` as soon as one event falls in
  the window. On 2026-12-13 the store covered 4.7% of the 12-hour window and
  still counted as covered.
- `record()` deletes events older than `retention_days` (7 by default; the
  command line accepts 1 to 365) and keeps at most 100,000 events and 64 scopes.
  None of these limits explains a history of about 33 minutes.
- The ids show that about 76,000 events were inserted over time, so older
  events were removed from the store.
- Without `task_observed` events, `task_telemetry_status` is `missing`.

<!-- docs:section hypotheses -->
## Hypotheses

- Something other than the scheduled recorder writes to the store and may
  remove older events. The late modification on 2026-12-23 fits this, but the
  process was not identified.
- The equal span on both days suggests a repeated trim to the last few samples
  rather than a single reset.

<!-- docs:section limitations -->
## Limitations

- Two observations on one computer. No deletion was watched as it happened.
- The first version of this note said that the store has no time-based
  retention. That was wrong and is corrected above.
- Reflex snapshots live in the Reflex state, not in this store, and were not
  compared with executor results.

<!-- docs:section recommendations -->
## Recommendations

1. Report the first and last event, the covered share of the window and its
   gaps, and do not return `covered` for a short history.
2. Keep sample freshness, history span and task telemetry as separate fields.
3. Find the process that shortens the store before relying on any 12-hour
   history report.
