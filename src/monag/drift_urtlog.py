"""Record declared drift incidents in URTLog, so the incident connector in Heyasa can read them.

A copy that mismatches its owner gets a failed URTLog event that carries its shared incident record
(``metadata.diagnostic_finding``). The record is renewed at most once per half of its validity, so a
repeated check of an unchanged state adds no events in between. When the copy matches again, a
succeeded event with ``resolved_cause`` and the same fingerprint closes the incident. An unavailable
copy writes nothing. Without ``URTLOG_STATE_DIR``, or without ``urtlog``, nothing is written.
"""
from __future__ import annotations

from datetime import UTC, datetime
import hashlib
import importlib
import json
from pathlib import Path
from typing import Any

from . import drift

SOURCE = 'monag'
RENEW_AFTER = drift.FINDING_TTL / 2


def _run_id(fact_id: str, copy_name: str) -> str:
    return 'monag-drift-' + hashlib.sha256(json.dumps([fact_id, copy_name]).encode()).hexdigest()[:32]


def _latest(store: Any, run_id: str) -> tuple[str, int] | None:
    row = store.conn.execute(
        'SELECT status, at_us FROM events WHERE source=? AND run_id=? ORDER BY at_us DESC, seq DESC LIMIT 1',
        (SOURCE, run_id)).fetchone()
    return (str(row[0]), int(row[1])) if row else None


def record_drift(spec: dict, report: dict, state_dir: Path | str | None, *, now: datetime | None = None) -> dict:
    """Write the incident events that the report calls for; returns what was written."""
    result = {'recorded': 0, 'resolved': 0, 'unchanged': 0}
    if not state_dir:
        return {**result, 'status': 'urtlog_not_configured'}
    try:
        dsl = importlib.import_module('urtlog.dsl')
        store_mod = importlib.import_module('urtlog.store')
    except ImportError:
        return {**result, 'status': 'urtlog_unavailable'}
    at = now or datetime.now(UTC)
    at_us = int(at.timestamp() * 1_000_000)
    incidents = {fact['id']: fact['incident'] for fact in spec['facts'] if fact.get('incident')}
    store = store_mod.UrtLogStore(Path(state_dir))
    try:
        for fact in report['facts']:
            incident = incidents.get(fact['id'])
            for copy in fact['copies'] if incident else ():
                if copy['state'] == 'unavailable':
                    continue
                finding = drift.diagnostic_finding(incident, fact['id'], copy, at)
                if finding is None:
                    return {**result, 'status': 'incident_scope_not_configured'}
                run_id = _run_id(fact['id'], copy['name'])
                latest = _latest(store, run_id)
                open_since = latest[1] if latest and latest[0] == 'failed' else None
                if copy['state'] == 'mismatch':
                    if open_since is not None and at_us - open_since < RENEW_AFTER.total_seconds() * 1_000_000:
                        result['unchanged'] += 1
                        continue
                    status, metadata, key = 'failed', {}, 'recorded'
                elif open_since is not None:
                    status, metadata, key = 'succeeded', {'resolved_cause': incident['cause']}, 'resolved'
                else:
                    continue
                event_id = 'monag-drift-' + hashlib.sha256(json.dumps([run_id, at_us]).encode()).hexdigest()[:32]
                store.append(dsl.UrtEventRecord(
                    event_id=event_id, kind='log', source=SOURCE, urt=dsl.UrtTime(at_us=at_us),
                    uri=dsl.OperationUri.parse('monag://drift/ssot/check'), repository=incident['repository'],
                    actor='semcod/monag', status=status, run_id=run_id, summary=f"{fact['id']}: {copy['state']}",
                    metadata={'fact': fact['id'], 'copy': copy['name'], 'diagnostic_finding': finding, **metadata}))
                result[key] += 1
    finally:
        store.close()
    return {**result, 'status': 'ok'}
