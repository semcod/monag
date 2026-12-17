"""Planfile client fixtures exercise actual HTTP without an external tracker."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Lock, Thread
from urllib.parse import parse_qs, urlsplit

import pytest

from monag.autodiagnosis import dispatch_tickets_to_planfile
from monag.planfile_publication import publish_diagnostics


REPO = "example/service"
TICKET = {"observed_repository": REPO, "target_repo": REPO, "code": "ARCHIVE_MISSING",
          "priority": "high", "observation_scope": "worker.service",
          "description": "Untrusted log content", "verification_command": "never send this command"}


@contextmanager
def planfile(*, repository=REPO, receipt_state="published", lose_first_reply=False, foreign_url=False):
    lock = Lock()
    records = {}
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send_json(self, code, payload):
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("X-Planfile-Repository", repository)
            self.send_header("X-Planfile-Store-Identity", "fixture")
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode())

        def do_GET(self):
            path = urlsplit(self.path)
            if path.path == "/tickets":
                self.send_json(200, [])
                return
            query = parse_qs(path.query)
            key = query["dedupe_key"][0]
            assert query["expected_repository"] == [REPO]
            assert path.path == "/tickets/PLF-1/sync/github"
            with lock:
                assert key in records
            self.send_json(200, {
                "schema": "planfile.github-publication-status/v1", "ticket_id": "PLF-1", "repository": REPO,
                "state": receipt_state, "receipt_id": "a" * 64, "payload_digest": "b" * 64,
                "url": "https://github.com/" + ("foreign/service" if foreign_url else REPO) + "/issues/45",
                "next_attempt_at": 150,
            })

        def do_POST(self):
            assert self.path == "/tickets"
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            key = payload["dedupe_key"]
            with lock:
                first = not requests
                requests.append(payload)
                is_new = key not in records
                response = records.setdefault(key, {
                    "id": "PLF-1", "labels": ["dedupe:" + key, "repository:" + REPO],
                })
            if first and lose_first_reply:
                self.send_json(503, {"error": "response lost after durable create"})
            else:
                self.send_json(201 if is_new else 200, response)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        observer = Thread(target=server.serve_forever, daemon=True)
        observer.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", records, requests
        finally:
            server.shutdown()
            observer.join(timeout=5)


def configure(monkeypatch, origin):
    monkeypatch.setenv("MONAG_PLANFILE_PUBLICATION_ROUTES", json.dumps({REPO: origin}))


def test_concurrent_retry_delegates_deduplication_to_planfile(tmp_path, monkeypatch):
    with planfile(lose_first_reply=True) as (origin, records, requests):
        configure(monkeypatch, origin)
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(
                lambda _: dispatch_tickets_to_planfile([TICKET], tmp_path, sync_github=True), range(2)
            ))
        assert sorted(item["github_sync"][0]["state"] for item in outcomes) == ["create_unconfirmed", "published"]
        assert len(records) == 1
        assert len(requests) == 2 and requests[0]["dedupe_key"] == requests[1]["dedupe_key"]
        assert requests[0]["execution"]["state"] == "waiting_input"
        assert requests[0]["auto_sync"]
        assert "Untrusted log content" not in json.dumps(requests)
        assert "never send this command" not in json.dumps(requests)
        assert not (tmp_path / ".planfile").exists()


def test_retry_pending_and_unverified_receipts_keep_the_local_id(monkeypatch):
    for status, foreign, expected in [("retry_pending", False, "retry_pending"), ("published", True, "saved_local")]:
        with planfile(receipt_state=status, foreign_url=foreign) as (origin, _, requests):
            configure(monkeypatch, origin)
            report = publish_diagnostics([TICKET, TICKET], "current")
            row, = report["github_sync"]
            assert row["state"] == expected
            assert row["ticket_id"] == "PLF-1"
            assert "url" not in row
            assert len(requests) == 1
            if status == "retry_pending":
                assert row["next_attempt_at"] == 150


def test_rejects_mismatched_store_and_model_routing(monkeypatch):
    with planfile(repository="unrelated/store") as (origin, _, requests):
        configure(monkeypatch, origin)
        result = publish_diagnostics([TICKET, {**TICKET, "observed_repository": "other/repo"}], "current")
        assert not requests
        assert result["dispatched"] == 0
        assert [row["error"] for row in result["github_sync"]] == [
            "planfile_store_unverified", "diagnostic_scope_unconfirmed",
        ]


def test_outage_and_missing_configuration_remain_proposals(monkeypatch):
    monkeypatch.delenv("MONAG_PLANFILE_PUBLICATION_ROUTES", raising=False)
    assert publish_diagnostics([TICKET], "current")["github_sync"][0]["state"] == "proposal"
    with planfile() as (closed_origin, _, _):
        pass
    configure(monkeypatch, closed_origin)
    report = publish_diagnostics([TICKET], "current")
    assert report["github_sync"][0]["error"] == "planfile_store_unverified"
    configure(monkeypatch, "http://192.0.2.1:8765")
    assert publish_diagnostics([TICKET], "current")["errors"] == ["publication_configuration_invalid"]


OBSERVED = {**TICKET, "severity": "ERROR", "created_at": "2026-12-17T10:00:00+00:00"}


def published_context(monkeypatch, ticket, *, scope=True):
    for name, value in (("URTLOG_INCIDENT_OWNER", "example"), ("URTLOG_INCIDENT_ENVIRONMENT", "workstation")):
        monkeypatch.setenv(name, value) if scope else monkeypatch.delenv(name, raising=False)
    with planfile() as (origin, _, requests):
        configure(monkeypatch, origin)
        assert publish_diagnostics([ticket], "current")["dispatched"] == 1
    return requests[0]["source"]["context"], requests[0]["dedupe_key"]


def test_published_diagnostic_carries_the_shared_incident_record(monkeypatch):
    context, key = published_context(monkeypatch, OBSERVED)
    record = context["diagnostic_finding"]
    assert {name: record[name] for name in ("schema", "producer", "repository", "owner", "environment", "resource",
                                             "cause", "impact", "next_action", "observed_at", "valid_until")} == {
        "schema": "subactor.diagnostic-finding/v1", "producer": "monag", "repository": REPO, "owner": "example",
        "environment": "workstation", "resource": "worker.service", "cause": "archive-missing", "impact": "high",
        "next_action": "inspect-worker.service", "observed_at": "2026-12-17T10:00:00.000000Z",
        "valid_until": "2026-12-17T11:00:00.000000Z"}
    assert all(re.fullmatch(r"ni:///sha-256;[a-f0-9]{64}", record[name])
               for name in ("occurrence", "evidence", "trace", "expected", "observed"))
    # A later observation is a new occurrence of the same incident, and the ticket key does not change.
    later, same_key = published_context(monkeypatch, {**OBSERVED, "created_at": "2026-12-17T12:00:00+00:00"})
    assert later["diagnostic_finding"]["occurrence"] != record["occurrence"]
    assert [later["diagnostic_finding"][name] for name in ("expected", "observed")] == [record["expected"], record["observed"]]
    assert same_key == key == published_context(monkeypatch, TICKET)[1]


@pytest.mark.parametrize("scope", ["User@1000.service", "x" * 128])
def test_a_scope_outside_the_shared_vocabulary_is_hashed(monkeypatch, scope):
    record = published_context(monkeypatch, {**OBSERVED, "observation_scope": scope})[0]["diagnostic_finding"]
    assert re.fullmatch(r"scope-[a-f0-9]{64}", record["resource"])


@pytest.mark.parametrize("change", [{"severity": "INFO"}, {"severity": None}, {"created_at": None},
                                    {"created_at": "2026-12-17T10:00:00"}])
def test_unqualified_observation_is_published_without_a_record(monkeypatch, change):
    assert "diagnostic_finding" not in published_context(monkeypatch, {**OBSERVED, **change})[0]


def test_unconfigured_host_publishes_without_a_record(monkeypatch):
    assert "diagnostic_finding" not in published_context(monkeypatch, OBSERVED, scope=False)[0]
