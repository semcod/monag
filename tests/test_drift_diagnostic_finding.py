"""A declared drift mismatch carries the shared D03 incident record (PLF-058 / ticket-182)."""
import hashlib
import json
from datetime import UTC, datetime

import pytest

from monag import drift

NOW = datetime(2027, 1, 15, 8, 0, tzinfo=UTC)
INCIDENT = {'repository': 'semcod/demo', 'resource': 'lock-file', 'cause': 'pin-drift'}
# The same lock-file drift as semcod/diagit reports it (PYTHON_UV_LOCK_VERSION_DRIFT).
PIN_DRIFT = {
    'expected': 'ni:///sha-256;' + hashlib.sha256(b'["lock-file","no-finding"]').hexdigest(),
    'observed': 'ni:///sha-256;' + hashlib.sha256(b'["lock-file","pin-drift"]').hexdigest(),
}
# subactor/observability incident-evidence.mjs diagnosticFindingIdentity().fingerprint for
# owner semcod, environment workstation, repository semcod/demo, lock-file/pin-drift;
# semcod/diagit gives the same value for PYTHON_UV_LOCK_VERSION_DRIFT in that scope.
OBSERVABILITY_FINGERPRINT = '83c0695a4396192bc5cbd8229cfbb8b0614164ee469b0f43b2b03da251f721b9'


def fingerprint(record):
    values = [record[k] for k in ('schema', 'owner', 'repository', 'environment',
                                  'resource', 'cause', 'expected', 'observed')]
    return hashlib.sha256(json.dumps(values, separators=(',', ':')).encode()).hexdigest()


@pytest.fixture
def scope(monkeypatch):
    monkeypatch.setenv('URTLOG_INCIDENT_OWNER', 'semcod')
    monkeypatch.setenv('URTLOG_INCIDENT_ENVIRONMENT', 'workstation')


def version_spec(tmp_path, lock_version, incident=INCIDENT):
    (tmp_path / 'pyproject.toml').write_text('[project]\nversion = "1.2.3"\n')
    (tmp_path / 'lock.txt').write_text(f'version = "{lock_version}"\n')
    fact = {'id': 'demo.version', 'owner': {'text': 'pyproject.toml', 'key': 'version'},
            'copies': [{'name': 'uv.lock', 'text': 'lock.txt', 'key': 'version'}]}
    if incident is not None:
        fact['incident'] = incident
    path = tmp_path / 'drift.json'
    path.write_text(json.dumps({'schema': drift.SCHEMA, 'name': 'demo', 'facts': [fact]}))
    return drift.load_spec(path)


def copy_of(report):
    return report['facts'][0]['copies'][0]


def test_declared_mismatch_carries_the_shared_record(tmp_path, scope):
    row = copy_of(drift.check(version_spec(tmp_path, '1.2.0'), now=NOW))
    record = row['diagnostic_finding']
    assert row['state'] == 'mismatch'
    assert (record['producer'], record['repository'], record['resource'], record['cause']) == (
        'monag', 'semcod/demo', 'lock-file', 'pin-drift')
    assert {k: record[k] for k in PIN_DRIFT} == PIN_DRIFT
    assert (record['observed_at'], record['valid_until']) == (
        '2027-01-15T08:00:00.000000Z', '2027-01-15T09:00:00.000000Z')
    assert fingerprint(record) == OBSERVABILITY_FINGERPRINT


def test_diagit_report_of_the_same_conflict_shares_the_fingerprint(tmp_path, scope):
    record = copy_of(drift.check(version_spec(tmp_path, '1.2.0'), now=NOW))['diagnostic_finding']
    diagit = {**record, 'producer': 'diagit', 'occurrence': 'ni:///sha-256;' + '0' * 64}
    assert fingerprint(diagit) == fingerprint(record)


def test_no_record_for_matches_undeclared_facts_or_unconfigured_hosts(tmp_path, scope, monkeypatch):
    assert 'diagnostic_finding' not in copy_of(drift.check(version_spec(tmp_path, '1.2.3'), now=NOW))
    assert 'diagnostic_finding' not in copy_of(drift.check(version_spec(tmp_path, '1.2.0', None), now=NOW))
    monkeypatch.delenv('URTLOG_INCIDENT_OWNER')
    assert 'diagnostic_finding' not in copy_of(drift.check(version_spec(tmp_path, '1.2.0'), now=NOW))


@pytest.mark.parametrize('incident', [
    {'repository': 'semcod/demo', 'resource': 'lock-file'},
    {'repository': 'Semcod/Demo', 'resource': 'lock-file', 'cause': 'pin-drift'},
    {'repository': 'semcod/demo', 'resource': 'Lock File', 'cause': 'pin-drift'},
    'lock-file',
])
def test_invalid_incident_declarations_are_rejected(tmp_path, incident):
    with pytest.raises(ValueError, match='incident needs'):
        version_spec(tmp_path, '1.2.0', incident)
