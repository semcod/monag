"""Declared drift incidents reach URTLog once per state, and a match closes them (cotutorial#253)."""
import json
from datetime import UTC, datetime, timedelta

import pytest

from monag import drift
from monag import drift_urtlog

NOW = datetime(2027, 1, 15, 8, 0, tzinfo=UTC)
INCIDENT = {'repository': 'semcod/demo', 'resource': 'lock-file', 'cause': 'pin-drift'}


@pytest.fixture(autouse=True)
def store_mod():
    # Inside a fixture, so the module still imports where unittest discovers it without URTLog.
    return pytest.importorskip('urtlog.store')


@pytest.fixture
def scope(monkeypatch):
    monkeypatch.setenv('URTLOG_INCIDENT_OWNER', 'subactor')
    monkeypatch.setenv('URTLOG_INCIDENT_ENVIRONMENT', 'workstation')


def spec(tmp_path, lock_version, incident=INCIDENT):
    (tmp_path / 'pyproject.toml').write_text('[project]\nversion = "1.2.3"\n')
    (tmp_path / 'lock.txt').write_text(f'version = "{lock_version}"\n')
    fact = {'id': 'demo.version', 'owner': {'text': 'pyproject.toml', 'key': 'version'},
            'copies': [{'name': 'uv.lock', 'text': 'lock.txt', 'key': 'version'}]}
    if incident is not None:
        fact['incident'] = incident
    path = tmp_path / 'drift.json'
    path.write_text(json.dumps({'schema': drift.SCHEMA, 'facts': [fact]}))
    return drift.load_spec(path)


def run(tmp_path, version, at, incident=INCIDENT):
    loaded = spec(tmp_path, version, incident)
    return drift_urtlog.record_drift(loaded, drift.check(loaded, now=at), tmp_path / 'log', now=at)


def events(tmp_path):
    store = pytest.importorskip('urtlog.store').UrtLogStore(tmp_path / 'log')
    try:
        return [(row[0], row[1], json.loads(row[2])['metadata']) for row in store.conn.execute(
            "SELECT status, repository, record_json FROM events WHERE source='monag' ORDER BY seq")]
    finally:
        store.close()


def test_mismatch_is_recorded_once_renewed_and_closed(tmp_path, scope) -> None:
    assert run(tmp_path, '1.2.2', NOW)['recorded'] == 1
    assert run(tmp_path, '1.2.2', NOW + timedelta(minutes=10)) == {'recorded': 0, 'resolved': 0, 'unchanged': 1, 'status': 'ok'}
    assert run(tmp_path, '1.2.2', NOW + timedelta(minutes=31))['recorded'] == 1  # still current for readers
    assert run(tmp_path, '1.2.3', NOW + timedelta(minutes=40))['resolved'] == 1
    assert run(tmp_path, '1.2.3', NOW + timedelta(minutes=50))['resolved'] == 0
    rows = events(tmp_path)
    assert [status for status, _, _ in rows] == ['failed', 'failed', 'succeeded']
    assert {repository for _, repository, _ in rows} == {'semcod/demo'}
    findings = [metadata['diagnostic_finding'] for _, _, metadata in rows]
    assert all(finding['producer'] == 'monag' and finding['owner'] == 'subactor' for finding in findings)
    assert len({(f['expected'], f['observed'], f['resource'], f['cause']) for f in findings}) == 1  # one fingerprint
    assert len({f['occurrence'] for f in findings}) == 3
    assert rows[-1][2]['resolved_cause'] == 'pin-drift'


def test_match_without_an_open_incident_writes_nothing(tmp_path, scope) -> None:
    assert run(tmp_path, '1.2.3', NOW) == {'recorded': 0, 'resolved': 0, 'unchanged': 0, 'status': 'ok'}
    assert events(tmp_path) == []


def test_unavailable_copy_writes_nothing(tmp_path, scope) -> None:
    loaded = spec(tmp_path, '1.2.2')
    (tmp_path / 'lock.txt').unlink()
    report = drift.check(loaded, now=NOW)
    assert drift_urtlog.record_drift(loaded, report, tmp_path / 'log', now=NOW)['recorded'] == 0
    assert events(tmp_path) == []


def test_fact_without_incident_writes_nothing(tmp_path, scope) -> None:
    assert run(tmp_path, '1.2.2', NOW, incident=None)['recorded'] == 0
    assert events(tmp_path) == []


def test_missing_configuration_writes_nothing(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv('URTLOG_INCIDENT_OWNER', raising=False)
    assert run(tmp_path, '1.2.2', NOW)['status'] == 'incident_scope_not_configured'
    loaded = spec(tmp_path, '1.2.2')
    assert drift_urtlog.record_drift(loaded, drift.check(loaded, now=NOW), '', now=NOW)['status'] == 'urtlog_not_configured'


def test_record_flag_writes_and_reports(tmp_path, scope, monkeypatch, capsys) -> None:
    from monag import cli

    spec(tmp_path, '1.2.2')
    monkeypatch.setenv('URTLOG_STATE_DIR', str(tmp_path / 'log'))
    code = cli.main(['--root', str(tmp_path), '--state-dir', str(tmp_path / 'state'), '--json', 'drift',
                     '--spec', str(tmp_path / 'drift.json'), '--record'])
    assert code == 1 and json.loads(capsys.readouterr().out)['urtlog']['recorded'] == 1
    assert cli.main(['--root', str(tmp_path), '--state-dir', str(tmp_path / 'state'), '--json', 'drift',
                     '--spec', str(tmp_path / 'drift.json')]) == 1
    assert 'urtlog' not in json.loads(capsys.readouterr().out)
    assert len(events(tmp_path)) == 1
