"""Publish one Monag diagnostic at a time through the owning Planfile store."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
from datetime import datetime
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .drift import diagnostic_finding

_REPOSITORY = re.compile(r"[a-z0-9][a-z0-9_.-]{0,99}/[a-z0-9][a-z0-9_.-]{0,99}")
_CODE = re.compile(r"[A-Z][A-Z0-9_-]{0,63}")
_TICKET = re.compile(r"[A-Z][A-Z0-9_-]{0,31}-[0-9]+")
_SHA256 = re.compile(r"[a-f0-9]{64}")
_RECEIPT_SCHEMA = "planfile.github-publication-status/v1"
_RESOURCE = re.compile(r"[a-z][a-z0-9_.-]{0,63}")
# Informational observations get no incident record.
_IMPACT = {"WARNING": "normal", "MEDIUM": "normal", "ERROR": "high", "HIGH": "high", "CRITICAL": "critical"}
_POLLABLE = {"queued", "sending", "retry_pending"}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _loopback_origin(value: str) -> str:
    parts = urlsplit(value)
    port = parts.port
    if (parts.scheme != "http" or parts.username is not None or parts.password is not None
            or parts.path not in ("", "/") or parts.query or parts.fragment or not port):
        raise ValueError("publication_origin_invalid")
    host = ipaddress.ip_address(parts.hostname or "")
    if not host.is_loopback:
        raise ValueError("publication_origin_invalid")
    address = f"[{host}]" if host.version == 6 else str(host)
    return f"http://{address}:{port}"


def _configured_routes() -> dict[str, str]:
    raw = os.environ.get("MONAG_PLANFILE_PUBLICATION_ROUTES", "{}")
    if len(raw) > 16_384:
        raise ValueError("publication_routes_invalid")
    routes = json.loads(raw)
    if not isinstance(routes, dict) or any(
        not _REPOSITORY.fullmatch(repo) or not isinstance(origin, str) for repo, origin in routes.items()
    ):
        raise ValueError("publication_routes_invalid")
    return {repo: _loopback_origin(origin) for repo, origin in routes.items()}


def _request(origin: str, path: str, payload: dict | None = None) -> tuple[Any, Any]:
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    headers = {"Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    body = json.dumps(payload, ensure_ascii=True).encode("utf-8") if payload is not None else None
    with opener.open(Request(origin + path, data=body, headers=headers), timeout=5) as response:
        raw = response.read(256 * 1024 + 1)
        if len(raw) > 256 * 1024:
            raise ValueError("planfile_response_too_large")
        return json.loads(raw), response.headers


def _verify_store(origin: str, repo: str) -> None:
    _, headers = _request(origin, "/tickets?view=summary&limit=1")
    if headers.get("X-Planfile-Repository", "").lower() != repo or not headers.get("X-Planfile-Store-Identity"):
        raise ValueError("planfile_repository_mismatch")


def _remote_issue(status: dict, repo: str) -> str | None:
    url = status.get("url")
    if isinstance(url, str) and re.fullmatch(r"https://github\.com/" + re.escape(repo) + r"/issues/[1-9][0-9]{0,19}", url):
        if _SHA256.fullmatch(str(status.get("receipt_id", ""))) and _SHA256.fullmatch(str(status.get("payload_digest", ""))):
            return url
    return None


def _finding(ticket: dict, repo: str, code: str, scope: str, dedupe: str) -> dict | None:
    """Shared D03 incident record for an observed diagnostic, or None.

    Only the probe's code, severity, scope and time are used, never model text.
    """
    impact = _IMPACT.get(str(ticket.get("severity", "")).upper())
    try:
        at = datetime.fromisoformat(str(ticket.get("created_at")))
    except ValueError:
        return None
    if impact is None or at.tzinfo is None:
        return None
    resource = scope or "repository"
    if not _RESOURCE.fullmatch(resource):
        resource = "scope-" + hashlib.sha256(scope.encode("utf-8")).hexdigest()
    cause = code.lower().replace("_", "-")
    record = diagnostic_finding(
        {"repository": repo, "resource": resource, "cause": cause}, dedupe,
        {"name": scope, "source": "monag.autodiagnosis", "expected": "no-finding", "observed": code}, at)
    return record and {**record, "impact": impact, "next_action": "inspect-" + resource}


def _submit(origin: str, repo: str, code: str, dedupe: str, sprint: str, priority: str,
            finding: dict | None = None) -> dict:
    result: dict[str, Any] = {
        "target": repo, "code": code, "dedupe_key": dedupe, "state": "create_unconfirmed",
    }
    try:
        # Keep inferred shell, runner settings, and raw evidence in the local
        # report. The external ticket carries a bounded diagnostic and source ID.
        payload = {
            "name": f"Monag diagnostic {code}",
            "description": (
                f"Monag observed `{code}` for `{repo}`. Review the local Monag evidence using"
                f" diagnostic key `{dedupe}`. Verify the cause and record the result before admitting repair work."
            ),
            "priority": priority if isinstance(priority, str) and priority in {
                "critical", "high", "normal", "low",
            } else "normal",
            "sprint": sprint,
            "labels": ["monag", "incident-observation", "repository:" + repo],
            "integration": ["github"],
            "auto_sync": True,
            "dedupe_key": dedupe,
            "source": {"tool": "monag", "context": {
                "code": code, "diagnostic_key": dedupe, **({"diagnostic_finding": finding} if finding else {})}},
            "executor": {"kind": "human", "mode": "interactive"},
            "execution": {"queue": "human", "state": "waiting_input", "max_attempts": 1},
        }
        ticket, _ = _request(origin, "/tickets", payload)
        ticket_id = ticket.get("id") if isinstance(ticket, dict) else None
        labels = ticket.get("labels") if isinstance(ticket, dict) else None
        if not isinstance(ticket_id, str) or not _TICKET.fullmatch(ticket_id) or (
            not isinstance(labels, list) or "dedupe:" + dedupe not in labels or "repository:" + repo not in labels
        ):
            raise ValueError("planfile_ticket_mismatch")
        result.update(ticket_id=ticket_id, state="saved_local")
        query = urlencode({"dedupe_key": dedupe, "expected_repository": repo})
        status, _ = _request(origin, f"/tickets/{ticket_id}/sync/github?{query}")
        if (not isinstance(status, dict) or status.get("schema") != _RECEIPT_SCHEMA
                or status.get("ticket_id") != ticket_id or status.get("repository") != repo):
            raise ValueError("planfile_receipt_mismatch")
        state = status.get("state")
        if state == "published":
            url = _remote_issue(status, repo)
            if url is None:
                raise ValueError("planfile_receipt_mismatch")
            result.update(state="published", url=url, receipt_id=status["receipt_id"],
                          payload_digest=status["payload_digest"])
        elif isinstance(state, str) and state in _POLLABLE:
            result["state"] = state
            if type(status.get("next_attempt_at")) in {float, int}:
                result["next_attempt_at"] = status["next_attempt_at"]
    except HTTPError as exc:
        result["error"] = "planfile_http_error"
        result["http_status"] = exc.code
        exc.close()
    except (OSError, ValueError, TypeError):
        result["error"] = "planfile_publication_unconfirmed"
    return result


def publish_diagnostics(tickets: list[dict], sprint: str) -> dict:
    """Return one publication result per observed diagnostic identity."""
    report: dict[str, Any] = {
        "total_tickets": len(tickets), "dispatched": 0, "repositories_updated": [],
        "tickets_by_repo": {}, "skipped_external_targets": [], "errors": [], "github_sync": [],
    }
    try:
        routes = _configured_routes()
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}", sprint):
            raise ValueError("publication_sprint_invalid")
    except (TypeError, ValueError):
        report["errors"].append("publication_configuration_invalid")
        return report

    verified: dict[str, bool] = {}
    seen: set[str] = set()
    for ticket in tickets:
        repo = ticket.get("observed_repository")
        code = ticket.get("code")
        scope = ticket.get("observation_scope") or ""
        if (not isinstance(repo, str) or repo not in routes or repo != ticket.get("target_repo")
                or not isinstance(code, str) or not _CODE.fullmatch(code)
                or not isinstance(scope, str) or len(scope) > 128):
            report["github_sync"].append({"state": "proposal", "error": "diagnostic_scope_unconfirmed"})
            report["errors"].append("diagnostic_scope_unconfirmed")
            continue
        key = "monag-" + hashlib.sha256(json.dumps([repo, code, scope]).encode("utf-8")).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        origin = routes[repo]
        if repo not in verified:
            try:
                _verify_store(origin, repo)
                verified[repo] = True
            except HTTPError as exc:
                exc.close()
                verified[repo] = False
            except (OSError, TypeError, ValueError):
                verified[repo] = False
        if not verified[repo]:
            report["github_sync"].append({"target": repo, "state": "proposal", "error": "planfile_store_unverified"})
            report["errors"].append("planfile_store_unverified")
            continue
        row = _submit(origin, repo, code, key, sprint, ticket.get("priority", "normal"),
                      _finding(ticket, repo, code, scope, key))
        report["github_sync"].append(row)
        if row.get("ticket_id"):
            report["dispatched"] += 1
            report["tickets_by_repo"].setdefault(repo, []).append(row["ticket_id"])
        if row.get("error"):
            report["errors"].append(row["error"])
    report["repositories_updated"] = sorted(report["tickets_by_repo"])
    return report
