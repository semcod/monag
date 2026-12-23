"""Single-source-of-truth drift: every fact has one owner, every copy must match.

A drift specification (``monag.ssot-drift/v1``) lists facts. Each fact names
one *owner* source and any number of *copies*. ``monag drift`` reads all of
them read-only and reports, per copy, ``match``, ``mismatch`` or
``unavailable``. A mismatch means somebody changed a copy (or the owner)
without the other: the case that repeatedly broke a hardware rig when the
same pin, profile or address lived in several files and devices.

Sources (all read-only):

- ``{"oql": PATH, "key": K}``: value of ``SET 'K' 'V'`` in an OQL file;
- ``{"env": PATH, "key": K}``: ``K=V`` in a dotenv file;
- ``{"quadlet": PATH, "key": K}``: ``Environment=K=V`` in a systemd/quadlet unit;
- ``{"text": PATH, "key": K}``: alias of ``env`` for plain ``K=V`` files;
- ``{"http": URL, "json": "a.b.c"}``: GET, then a dotted path into the JSON
  (or an RFC 6901 JSON Pointer when starting with ``/``, e.g.
  ``"/configured/sensor.ai01.zero"``, for keys containing literal dots);
- ``{"jsonfile": PATH, "json": "a.b.c"}``: the same dotted path or JSON Pointer
  into a JSON file.

File sources accept ``"ssh": "user@host"``; the file is read with ``cat``
over SSH (BatchMode, no command other than ``cat``). ``"expect"`` on a copy
replaces equality with the owner by a fixed expected value, for copies that
derive a different representation (for example a status string).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

SCHEMA = 'monag.ssot-drift/v1'
FILE_KINDS = ('oql', 'env', 'quadlet', 'text', 'jsonfile')
HTTP_TIMEOUT = 8
SSH_TIMEOUT = 15
FINDING_SCHEMA = 'subactor.diagnostic-finding/v1'
FINDING_TTL = timedelta(hours=1)
_KEY = re.compile(r'[a-z][a-z0-9_.-]{0,99}')
_REPO = re.compile(r'[a-z0-9][a-z0-9_.-]{0,99}/[a-z0-9][a-z0-9_.-]{0,99}')


def resolve_spec_path(explicit: Path | None = None, *, root: Path | None = None,
                      state_dir: Path | None = None) -> Path | None:
    """Resolve explicit --spec or discover default monag.ssot-drift/v1 specification."""
    if explicit is not None:
        return Path(explicit).expanduser()
    env_spec = os.environ.get('MONAG_DRIFT_SPEC', '').strip()
    if env_spec:
        return Path(env_spec).expanduser()
    candidates: list[Path] = [Path.home() / '.config' / 'monag' / 'drift.json']
    if root is not None:
        candidates.append(Path(root).expanduser() / '.monag' / 'drift.json')
    if state_dir is not None:
        candidates.append(Path(state_dir).expanduser() / 'drift.json')
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


class SourceError(Exception):
    """A source could not be read; the copy is reported unavailable."""


def _read_file(source: dict, kind: str, reader=None) -> str:
    path = source[kind]
    host = source.get('ssh')
    if reader is not None:
        return reader(host, path)
    if host:
        if not re.fullmatch(r'[A-Za-z0-9_.@-]+', host):
            raise SourceError(f'invalid ssh target {host!r}')
        result = subprocess.run(
            ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', host, 'cat', '--', shlex.quote(path)],
            capture_output=True, text=True, timeout=SSH_TIMEOUT, check=False)
        if result.returncode != 0:
            raise SourceError((result.stderr.strip() or f'ssh cat failed ({result.returncode})')[:200])
        return result.stdout
    local = Path(path).expanduser()
    if not local.is_absolute() and source.get('_base'):
        local = Path(source['_base']) / local
    try:
        return local.read_text(encoding='utf-8')
    except OSError as exc:
        raise SourceError(str(exc)) from exc


def _oql_value(text: str, key: str):
    for line in text.splitlines():
        try:
            tokens = shlex.split(line, comments=True)
        except ValueError:
            continue
        if len(tokens) == 3 and tokens[0] == 'SET' and tokens[1] == key:
            return tokens[2]
    raise SourceError(f'SET {key!r} not found')


def _env_value(text: str, key: str):
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('#') or '=' not in line:
            continue
        name, value = line.split('=', 1)
        if name.strip() == key:
            return value.strip().strip('"').strip("'")
    raise SourceError(f'{key} not set')


def _quadlet_value(text: str, key: str):
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith('Environment='):
            continue
        for item in shlex.split(line[len('Environment='):]):
            if '=' in item and item.split('=', 1)[0] == key:
                return item.split('=', 1)[1]
    raise SourceError(f'Environment={key} not set')


def _json_path(payload, source: dict):
    path = source.get('json', '')
    if not path:
        return payload
    if path.startswith('/'):
        # RFC 6901: unescape ~1 before ~0 so ~01 becomes ~1 rather than /.
        parts = [part.replace('~1', '/').replace('~0', '~') for part in path[1:].split('/')]
    else:
        parts = path.split('.')
    value = payload
    for part in parts:
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            raise SourceError(f'json path {path!r} not found')
    return value


def _http_value(source: dict, fetch=None):
    url = source['http']
    if fetch is not None:
        payload = fetch(url)
    else:
        try:
            with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT) as response:  # noqa: S310 - spec-declared GET
                payload = json.loads(response.read())
        except (OSError, ValueError) as exc:
            raise SourceError(str(exc)[:200]) from exc
    return _json_path(payload, source)


def read_source(source: dict, *, reader=None, fetch=None):
    """Return the normalised string value of one source or raise SourceError."""
    if 'http' in source:
        value = _http_value(source, fetch)
    else:
        kind = next((k for k in FILE_KINDS if k in source), None)
        if kind == 'jsonfile':
            try:
                payload = json.loads(_read_file(source, kind, reader))
            except ValueError as exc:
                raise SourceError(f'invalid JSON: {exc}') from exc
            return normalise(_json_path(payload, source))
        if kind is None or 'key' not in source:
            raise SourceError('source needs oql/env/quadlet/text + key, jsonfile + json, or http')
        text = _read_file(source, kind, reader)
        parse = {'oql': _oql_value, 'quadlet': _quadlet_value}.get(kind, _env_value)
        value = parse(text, source['key'])
    return normalise(value)


def normalise(value) -> str:
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def describe(source: dict) -> str:
    kind = 'http' if 'http' in source else next((k for k in FILE_KINDS if k in source), '?')
    where = source.get(kind, '')
    host = f"{source['ssh']}:" if source.get('ssh') else ''
    detail = source.get('json') or source.get('key') or ''
    return f'{kind} {host}{where} [{detail}]'


def load_spec(path: Path) -> dict:
    spec = json.loads(Path(path).read_text(encoding='utf-8'))
    if spec.get('schema') != SCHEMA or not isinstance(spec.get('facts'), list) or not spec['facts']:
        raise ValueError(f'drift spec must be {SCHEMA} with a non-empty facts list')
    ids = [fact.get('id') for fact in spec['facts']]
    if any(not isinstance(i, str) or not i for i in ids) or len(ids) != len(set(ids)):
        raise ValueError('every fact needs a unique id')
    base = str(Path(path).expanduser().resolve().parent)
    for fact in spec['facts']:
        if not isinstance(fact.get('owner'), dict) or not isinstance(fact.get('copies'), list):
            raise ValueError(f'fact {fact["id"]}: owner object and copies list are required')
        incident = fact.get('incident')
        if incident is not None and not (
            isinstance(incident, dict) and set(incident) == {'repository', 'resource', 'cause'}
            and _REPO.fullmatch(str(incident['repository']))
            and _KEY.fullmatch(str(incident['resource'])) and _KEY.fullmatch(str(incident['cause']))
        ):
            raise ValueError(f'fact {fact["id"]}: incident needs repository, resource and cause')
        # Relative local paths resolve against the specification's directory.
        for source in [fact['owner'], *fact['copies']]:
            if not source.get('ssh'):
                source.setdefault('_base', base)
    return spec


def _ni(*values) -> str:
    # Observability canonical(): equal to JSON.stringify for these values.
    encoded = json.dumps(list(values), ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return 'ni:///sha-256;' + hashlib.sha256(encoded.encode()).hexdigest()


def diagnostic_finding(incident: dict, fact_id: str, copy: dict, at: datetime) -> dict | None:
    """Shared D03 incident record for a declared fact whose copy mismatches, or None.

    Owner and environment come from URTLOG_INCIDENT_OWNER and
    URTLOG_INCIDENT_ENVIRONMENT, as in uritime/urtlog and semcod/diagit.
    expected/observed use only the declared resource and cause, so another
    monitor (diagit: lock-file/pin-drift) reporting the same conflict gives the
    same fingerprint (subactor/observability incident-evidence.mjs).
    """
    owner = os.environ.get('URTLOG_INCIDENT_OWNER', '')
    environment = os.environ.get('URTLOG_INCIDENT_ENVIRONMENT', '')
    if not (_KEY.fullmatch(owner) and _KEY.fullmatch(environment)):
        return None
    resource, cause = incident['resource'], incident['cause']
    stamp = at.astimezone(UTC)
    return {
        'schema': FINDING_SCHEMA, 'producer': 'monag', 'repository': incident['repository'],
        'owner': owner, 'environment': environment, 'resource': resource, 'cause': cause,
        'impact': 'normal', 'next_action': 'reconcile-' + resource,
        'observed_at': stamp.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
        'valid_until': (stamp + FINDING_TTL).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
        'occurrence': _ni(fact_id, copy['name'], stamp.isoformat()),
        'evidence': _ni(fact_id, copy['source'], copy['expected'], copy['observed']),
        'trace': _ni(fact_id, copy['source']),
        'expected': _ni(resource, 'no-finding'), 'observed': _ni(resource, cause),
    }


def check(spec: dict, *, reader=None, fetch=None, now: datetime | None = None) -> dict:
    """Compare every copy with its owner; never writes anything."""
    at = now or datetime.now(UTC)
    facts = []
    counts = {'match': 0, 'mismatch': 0, 'unavailable': 0}
    for fact in spec['facts']:
        try:
            owner_value, owner_error = read_source(fact['owner'], reader=reader, fetch=fetch), None
        except SourceError as exc:
            owner_value, owner_error = None, str(exc)
        copies = []
        for copy in fact['copies']:
            name = copy.get('name') or describe(copy)
            expected = normalise(copy['expect']) if 'expect' in copy else owner_value
            try:
                observed = read_source(copy, reader=reader, fetch=fetch)
            except SourceError as exc:
                state, observed, error = 'unavailable', None, str(exc)
            else:
                error = None
                if expected is None:
                    state, error = 'unavailable', f'owner unreadable: {owner_error}'
                else:
                    state = 'match' if observed == expected else 'mismatch'
            counts[state] += 1
            row = {'name': name, 'source': describe(copy), 'expected': expected,
                   'observed': observed, 'state': state, 'error': error}
            if state == 'mismatch' and fact.get('incident'):
                finding = diagnostic_finding(fact['incident'], fact['id'], row, at)
                if finding is not None:
                    row['diagnostic_finding'] = finding
            copies.append(row)
        facts.append({'id': fact['id'], 'description': fact.get('description', ''),
                      'owner': describe(fact['owner']), 'owner_value': owner_value,
                      'owner_error': owner_error, 'copies': copies})
    return {'schema': 'monag.ssot-drift-report/v1', 'spec': spec.get('name', ''),
            'summary': counts, 'drift': counts['mismatch'] > 0, 'facts': facts}


def markdown(report: dict) -> str:
    s = report['summary']
    lines = [f"# SSOT drift: {report.get('spec') or 'specification'}", '',
             f"match **{s['match']}** · mismatch **{s['mismatch']}** · unavailable **{s['unavailable']}**", '']
    for fact in report['facts']:
        owner = fact['owner_value'] if fact['owner_error'] is None else f"unreadable ({fact['owner_error']})"
        lines.append(f"## {fact['id']} = `{owner}`")
        lines.append(f"Owner: {fact['owner']}" + (f" — {fact['description']}" if fact['description'] else ''))
        lines.append('')
        lines.append('| Copy | State | Observed | Expected |')
        lines.append('| --- | --- | --- | --- |')
        for copy in fact['copies']:
            observed = copy['observed'] if copy['error'] is None else copy['error']
            mark = {'match': 'match', 'mismatch': '**MISMATCH**', 'unavailable': 'unavailable'}[copy['state']]
            lines.append(f"| {copy['name']} | {mark} | `{observed}` | `{copy['expected']}` |")
        lines.append('')
    return '\n'.join(lines)
