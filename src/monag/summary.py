"""Daily 24h operational delta (`day`) and portfolio/queue snapshot (`summary`).

Aggregates completed work, active queues, local agent task runs, active leases,
GitHub PR metrics, and explicit source/scope/filter labels across a workspace.
"""
from __future__ import annotations

from contextlib import closing
from datetime import date, datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
from typing import Any, Dict, List, Optional

SCHEMA = "monag.summary/v1"

# `gh search prs` caps a single query at 1000 results. A lower page limit turns
# a 24h total into a floor that reads like an exact count.
GITHUB_SEARCH_LIMIT = 1000
# A 1000-result search pages through the API; the 15s default is too short, and
# a failed or timed-out query must not look like an empty window.
GITHUB_SEARCH_TIMEOUT = 60


from functools import lru_cache


@lru_cache(maxsize=64)
def _load_yaml_cached(path_str: str, mtime_ns: int) -> Any:
    del mtime_ns
    import yaml
    return yaml.safe_load(Path(path_str).read_text(encoding="utf-8"))


def _sprint_tickets(path: Path) -> dict[str, dict]:
    """Read sprint records, falling back to YAML when the fast cache is stale or invalid."""
    fast = path.with_suffix(".yaml.fast.json")
    try:
        document = json.loads(fast.read_text(encoding="utf-8"))
        cache_mtime = document.get("yaml_mtime_ns")
        if cache_mtime is None or not path.exists() or cache_mtime == path.stat().st_mtime_ns:
            tickets = document["data"]["sprint"]["tickets"]
            if isinstance(tickets, dict):
                return {key: row for key, row in tickets.items() if isinstance(row, dict)}
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError, KeyError):
        pass
    if not path.is_file():
        return {}
    try:
        data = _load_yaml_cached(str(path), path.stat().st_mtime_ns)
    except Exception:
        # A single unreadable or malformed sprint should not suppress sibling repositories.
        return {}
    if not isinstance(data, dict):
        return {}
    sprint = data.get("sprint")
    if isinstance(sprint, dict) and isinstance(sprint.get("tickets"), dict):
        return {str(key): row for key, row in sprint["tickets"].items() if isinstance(row, dict)}
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        return {}
    return {str(row["id"]): row for row in tasks if isinstance(row, dict) and row.get("id")}


def _report_time(value: Any, archive_day: Optional[date]) -> Optional[tuple[date, str]]:
    display = value.isoformat() if isinstance(value, (datetime, date, time)) else str(value)
    stamp = display.strip().replace("Z", "+00:00")
    try:
        observed = datetime.fromisoformat(stamp)
    except ValueError:
        if archive_day is None:
            return None
        try:
            observed = datetime.combine(archive_day, time.fromisoformat(stamp))
        except ValueError:
            return None
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=timezone.utc)
    return observed.astimezone(timezone.utc).date(), display


def _completion_time(row: dict, archived: Optional[dict], day: date) -> tuple[Optional[date], str, str]:
    """Prefer explicit finishes from either copy over a terminal record's update time."""
    copies = [(row, row is archived)]
    if archived and archived is not row and archived.get("status") in ("done", "completed"):
        copies.append((archived, True))
    for fields in (("execution.finished_at", "finished_at"), ("updated_at",)):
        for ticket, in_history in copies:
            for field in fields:
                record = ticket.get("execution") if field == "execution.finished_at" else ticket
                value = record.get(field.rsplit(".", 1)[-1]) if isinstance(record, dict) else None
                if value:
                    result = _report_time(value, day if in_history else None)
                    if result:
                        return result[0], result[1], field
    return None, "", ""


def _normalize_origin(url: str) -> str:
    """Reduce HTTPS, SSH and SCP-like origin URLs to `host/owner/repository`."""
    value = url.strip().rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]
    if value.startswith("git@"):
        value = value[len("git@"):].replace(":", "/", 1)
    for prefix in ("https://", "http://", "ssh://", "git://"):
        if value.startswith(prefix):
            value = value[len(prefix):]
            break
    host, _, path = value.partition("/")
    if "@" in host:
        host = host.split("@", 1)[1]
    return f"{host.lower()}/{path}".rstrip("/")


def _origin_url(repo: Path) -> str:
    """Read the `origin` URL of a checkout or linked worktree without invoking Git."""
    git_dir = repo / ".git"
    config_path = git_dir / "config"
    if git_dir.is_file():
        try:
            pointer = git_dir.read_text(encoding="utf-8").strip()
        except OSError:
            return ""
        if not pointer.startswith("gitdir:"):
            return ""
        worktree_dir = Path(pointer.split(":", 1)[1].strip())
        if not worktree_dir.is_absolute():
            worktree_dir = repo / worktree_dir
        config_path = worktree_dir / "config"
        if not config_path.is_file():
            try:
                common = (worktree_dir / "commondir").read_text(encoding="utf-8").strip()
            except OSError:
                return ""
            common_dir = Path(common)
            if not common_dir.is_absolute():
                common_dir = worktree_dir / common_dir
            config_path = common_dir / "config"
    try:
        text = config_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            continue
        if section == 'remote "origin"' and line.lower().startswith("url"):
            _, _, value = line.partition("=")
            return value.strip()
    return ""


def _repo_identity(repo: Path) -> str:
    """Identify a repository by origin so duplicate checkouts share one identity.

    Unrelated repositories that merely share a directory name keep distinct
    identities, and a checkout without a readable origin falls back to its path.
    """
    url = _origin_url(repo)
    return f"origin:{_normalize_origin(url)}" if url else f"path:{repo}"


def _collapse_duplicate_completions(rows: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], int]:
    """Collapse one finished ticket observed in several checkouts of one repository.

    Duplicate local checkouts report the same Planfile record, so counting each
    checkout inflates the delta. The first observation is kept and the remaining
    checkout paths are recorded as evidence. Tickets of different repositories
    are never merged, even when id, title and finish stamp coincide.
    """
    seen: Dict[tuple, Dict[str, Any]] = {}
    collapsed = 0
    for row in rows:
        identity = row.pop("_repo_identity", None) or row.get("repo")
        key = (identity, row.get("id"))
        first = seen.get(key)
        if first is None:
            seen[key] = row
            continue
        collapsed += 1
        others = first.setdefault("duplicate_checkouts", [])
        repo = row.get("repo")
        if repo and repo != first.get("repo") and repo not in others:
            others.append(repo)
    return list(seen.values()), collapsed


def gather_planfile_daily(root: Path, target_date: Optional[date] = None, depth: int = 2) -> Dict[str, Any]:
    """Count distinct terminal tickets on the UTC report day and list the current queue."""
    day = target_date or datetime.now(timezone.utc).date()
    completed = []
    queued = []
    unknown = 0
    identities: Dict[Path, str] = {}
    for directory in _discover_sprint_dirs(root, depth):
        repo = directory.parent.parent
        repo_name = str(repo.relative_to(root)) if repo != root else root.name
        history = _sprint_tickets(directory / f"history-{day}.yaml")
        current = _sprint_tickets(directory / "current.yaml")
        for tid, row in (history | current).items():
            status = row.get("status", "open")
            item = {"repo": repo_name, "id": tid, "status": status,
                    "title": row.get("name") or row.get("title") or str(row.get("description") or "")[:80]}
            if status in ("done", "completed"):
                finished_day, stamp, source = _completion_time(row, history.get(tid), day)
                if finished_day is None:
                    unknown += 1
                elif finished_day == day:
                    identity = identities.get(repo)
                    if identity is None:
                        identity = identities[repo] = _repo_identity(repo)
                    completed.append({
                        **item,
                        "finished_at": stamp,
                        "finished_at_source": source,
                        "_repo_identity": identity,
                    })
            elif tid in current and status in ("todo", "open", "in_progress", "planned"):
                seconds = row.get("estimated_duration_seconds")
                try:
                    minutes = max(1, round(float(seconds) / 60)) if seconds else 5
                except (TypeError, ValueError, OverflowError):
                    minutes = 5
                queued.append({**item, "priority": row.get("priority", "normal"), "estimated_minutes": minutes})
    completed, duplicates_collapsed = _collapse_duplicate_completions(completed)
    return {
        "date": day.isoformat(),
        "completed_count": len(completed),
        "duplicates_collapsed": duplicates_collapsed,
        "unknown_completion_time_count": unknown,
        "queued_count": len(queued),
        "total_estimated_minutes": sum(row["estimated_minutes"] for row in queued),
        "completed_tickets": completed,
        "queued_tickets": queued,
    }


def _completed_filter(day_str: str) -> str:
    """Filter label for distinct finished tickets across duplicate checkouts."""
    return (
        "distinct repository origin + ticket id across duplicate checkouts, "
        f"status in {{done,completed}}, UTC finish date=={day_str} (updated_at fallback)"
    )


def _pr_filter(expr: str, truncated: Any) -> str:
    """Disclose the search page limit so a capped total never reads as exact."""
    limit = GITHUB_SEARCH_LIMIT
    suffix = f"(limit<={limit}, truncated>={limit})" if truncated else f"(limit<={limit})"
    return f"{expr} {suffix}"


def _pr_count(pr_summary: Dict[str, Any], key: str) -> Optional[int]:
    """Return a PR count only when its query was observed; never an unobserved query as `0`."""
    status_key = f"{key[: -len('_count')]}_status" if key.endswith("_count") else f"{key}_status"
    if pr_summary.get(status_key, "observed") != "observed":
        return None
    value = pr_summary.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _labeled_count(
    value: Optional[int],
    source: str,
    scope: str,
    filter_expr: str,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    """Attach explicit source, scope, filter and observation status to a reported count.

    `value` stays `None` when the underlying query was not observed, so an
    unavailable count never reads as `0`.
    """
    label: Dict[str, Any] = {
        "value": None if value is None else int(value),
        "source": source,
        "scope": scope,
        "filter": filter_expr,
    }
    if status is not None:
        label["status"] = status
    return label


def _discover_sprint_dirs(root: Path, depth: int = 2) -> List[Path]:
    sprint_dirs: List[Path] = []
    if (root / ".planfile" / "sprints").is_dir():
        sprint_dirs.append(root / ".planfile" / "sprints")
    if depth >= 1:
        sprint_dirs.extend(root.glob("*/.planfile/sprints"))
    if depth >= 2:
        sprint_dirs.extend(root.glob("*/*/.planfile/sprints"))
    return sorted(set(sprint_dirs))


def _scan_planfile_portfolio_and_blockers(
    root: Path,
    target_date: Optional[date] = None,
    hours: int = 24,
    depth: int = 2,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Collect current sprint status breakdown and newly blocked tasks without mutating gather_planfile_daily."""
    target_date = target_date or date.today()
    today_str = target_date.strftime("%Y-%m-%d")
    ref_now = now or datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(hours=max(1.0, float(hours)))
    sprint_dirs = _discover_sprint_dirs(root, depth=depth)

    open_or_todo = 0
    in_progress = 0
    planned = 0
    blocked_total = 0
    done_in_current = 0
    canceled_or_other = 0
    all_entries = 0
    new_blockers: List[Dict[str, Any]] = []

    def _is_within_window(ts_raw: Any) -> bool:
        if not ts_raw:
            return False
        ts_str = str(ts_raw).strip()
        if ts_str[:10] == today_str:
            return True
        try:
            dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt >= cutoff
        except ValueError:
            return False

    for sprints_dir in sprint_dirs:
        try:
            repo_rel = str(sprints_dir.parent.parent.relative_to(root)) if sprints_dir.parent.parent != root else root.name
        except Exception:
            repo_rel = sprints_dir.parent.parent.name

        for tid, t in _sprint_tickets(sprints_dir / "current.yaml").items():
            all_entries += 1
            status = str(t.get("status", "open")).lower()
            title = t.get("name") or t.get("title") or str(t.get("description", ""))[:80]
            updated_raw = t.get("updated_at") or t.get("created_at") or ""
            if status in ("todo", "open", "ready"):
                open_or_todo += 1
            elif status == "in_progress":
                in_progress += 1
            elif status == "planned":
                planned += 1
            elif status == "blocked":
                blocked_total += 1
                if _is_within_window(updated_raw):
                    new_blockers.append({
                        "repo": repo_rel,
                        "id": tid,
                        "title": title,
                        "updated_at": str(updated_raw),
                        "reason": str(t.get("blocked_reason") or t.get("reason") or "status=blocked"),
                    })
            elif status in ("done", "completed"):
                done_in_current += 1
            else:
                canceled_or_other += 1

    return {
        "repositories_with_planfile": len(sprint_dirs),
        "open_or_todo_count": open_or_todo,
        "in_progress_count": in_progress,
        "planned_count": planned,
        "blocked_total_count": blocked_total,
        "done_in_current_count": done_in_current,
        "canceled_or_other_count": canceled_or_other,
        "all_current_sprint_entries": all_entries,
        "new_blockers_count": len(new_blockers),
        "new_blockers": new_blockers,
    }


def _scan_agent_runs_window(
    root: Path,
    state_dir: Optional[Path] = None,
    hours: int = 24,
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """Scan local <state_dir>/tasks/*.json records updated within the last `hours` hours."""
    resolved_state = Path(
        state_dir
        or os.environ.get("MONAG_STATE_DIR")
        or (Path.home() / ".local" / "state" / "monag")
    )
    tasks_dir = resolved_state / "tasks"
    ref_epoch = now_epoch if now_epoch is not None else datetime.now(timezone.utc).timestamp()
    cutoff_epoch = ref_epoch - float(max(1, hours)) * 3600.0

    completed = 0
    failed = 0
    running = 0
    records_seen = 0
    samples: List[Dict[str, Any]] = []

    if tasks_dir.is_dir():
        try:
            root_resolved = root.resolve()
        except OSError:
            root_resolved = root

        for tf in sorted(tasks_dir.glob("*.json")):
            records_seen += 1
            try:
                row = json.loads(tf.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(row, dict):
                continue
            updated = row.get("updated")
            if not isinstance(updated, (int, float)) or float(updated) < cutoff_epoch:
                continue
            cwd_str = str(row.get("cwd") or "")
            if cwd_str:
                try:
                    cwd_p = Path(cwd_str).resolve()
                    if cwd_p != root_resolved and root_resolved not in cwd_p.parents:
                        continue
                except OSError:
                    pass
            status = str(row.get("status") or row.get("outcome") or "").lower()
            if status in ("completed", "done", "ok", "success"):
                completed += 1
            elif status in ("failed", "error", "stale"):
                failed += 1
            elif status == "running":
                running += 1
            else:
                continue
            samples.append({
                "id": tf.stem,
                "status": status,
                "task": str(row.get("task") or "")[:100],
                "ticket": row.get("ticket"),
                "cwd": cwd_str,
                "updated": float(updated),
            })

    samples.sort(key=lambda item: item["updated"], reverse=True)
    if not tasks_dir.is_dir():
        telemetry_status = "missing"
    elif records_seen == 0:
        telemetry_status = "empty"
    else:
        telemetry_status = "observed"
    return {
        "state_tasks_dir": str(tasks_dir),
        "telemetry_status": telemetry_status,
        "completed_runs_count": completed,
        "failed_runs_count": failed,
        "running_runs_count": running,
        "total_runs_in_window": completed + failed + running,
        "recent_runs": samples[:10],
    }


def _scan_active_leases_snapshot(root: Path, depth: int = 2) -> Dict[str, Any]:
    """Count active vs terminal .subactor/leases/*.json records across workspace repositories."""
    from . import worktrees

    lease_dirs: List[Path] = []
    if (root / ".subactor" / "leases").is_dir():
        lease_dirs.append(root / ".subactor" / "leases")
    if depth >= 1:
        lease_dirs.extend(root.glob("*/.subactor/leases"))
    if depth >= 2:
        lease_dirs.extend(root.glob("*/*/.subactor/leases"))
    lease_dirs = sorted(set(lease_dirs))

    active_count = 0
    active_live_count = 0
    expired_non_terminal_count = 0
    terminal_count = 0
    now_utc = datetime.now(timezone.utc)
    for ldir in lease_dirs:
        for lf in sorted(ldir.glob("*.json")):
            try:
                parsed = json.loads(lf.read_text(encoding="utf-8"))
                data = parsed if isinstance(parsed, dict) else {"schema": "malformed"}
            except (OSError, ValueError):
                data = {"schema": "unreadable"}
            is_act, _ = worktrees.is_lease_active(data)
            if is_act:
                active_count += 1
                raw_exp = str(data.get("expiresAt") or "").strip()
                is_expired = False
                if raw_exp:
                    try:
                        exp_dt = datetime.fromisoformat(raw_exp.replace("Z", "+00:00"))
                        if exp_dt.tzinfo is None:
                            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                        is_expired = exp_dt < now_utc
                    except ValueError:
                        is_expired = False
                if is_expired:
                    expired_non_terminal_count += 1
                else:
                    active_live_count += 1
            else:
                terminal_count += 1

    return {
        "repositories_with_leases": len(lease_dirs),
        "active_leases_count": active_count,
        "active_live_leases_count": active_live_count,
        "expired_non_terminal_leases_count": expired_non_terminal_count,
        "terminal_leases_count": terminal_count,
    }


def query_github_pr_metrics(
    target_date: Optional[date] = None,
    timeout: int = 15,
    since: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Fast query of open, newly opened, and merged Pull Requests using gh search prs.

    ``since`` selects a rolling UTC window (``>=YYYY-MM-DDTHH:MM:SSZ``); without
    it the merged/opened lists start at ``target_date`` 00:00.
    """
    target_date = target_date or date.today()
    today_str = _github_window_start(target_date, since)

    result: Dict[str, Any] = {
        "open_prs_count": 0,
        "merged_prs_count": 0,
        "opened_prs_count": 0,
        "open_prs_truncated": False,
        "merged_prs_truncated": False,
        "opened_prs_truncated": False,
        "open_prs": [],
        "merged_prs": [],
        "opened_prs": [],
    }

    result.update({
        "open_prs_status": "unavailable",
        "merged_prs_status": "unavailable",
        "opened_prs_status": "unavailable",
    })

    gh_bin = shutil.which("gh")
    if not gh_bin:
        return result

    def _search(argv: List[str], limit_seconds: int) -> tuple[str, List[Dict[str, Any]]]:
        """Run one `gh search prs` query; a failed query is never an empty result."""
        try:
            proc = subprocess.run(argv, capture_output=True, text=True, timeout=limit_seconds)
        except Exception:
            return "failed", []
        if proc.returncode != 0 or not proc.stdout.strip():
            return "failed", []
        try:
            payload = json.loads(proc.stdout)
        except ValueError:
            return "failed", []
        if not isinstance(payload, list):
            return "failed", []
        return "observed", payload

    # 1. Open PRs (current queue snapshot)
    status, raw_open = _search(
        [gh_bin, "search", "prs", "--author", "@me", "--state", "open",
         "--json", "number,title,repository,url", "--limit", "50"],
        timeout,
    )
    result["open_prs_status"] = status
    if status == "observed":
        result["open_prs_count"] = len(raw_open)
        result["open_prs_truncated"] = len(raw_open) >= 50
        result["open_prs"] = [
            {
                "repo": p.get("repository", {}).get("nameWithOwner", ""),
                "number": p.get("number"),
                "title": p.get("title"),
                "url": p.get("url"),
            }
            for p in raw_open
        ]

    # 2. Merged PRs in window (>= target_date)
    status, raw_merged = _search(
        [gh_bin, "search", "prs", "--author", "@me", "--state", "closed", "--merged",
         "--merged-at", f">={today_str}", "--json", "number,title,repository,url", "--limit", str(GITHUB_SEARCH_LIMIT)],
        max(timeout, GITHUB_SEARCH_TIMEOUT),
    )
    result["merged_prs_status"] = status
    if status == "observed":
        result["merged_prs_count"] = len(raw_merged)
        result["merged_prs_truncated"] = len(raw_merged) >= GITHUB_SEARCH_LIMIT
        result["merged_prs"] = [
            {
                "repo": p.get("repository", {}).get("nameWithOwner", ""),
                "number": p.get("number"),
                "title": p.get("title"),
                "url": p.get("url"),
            }
            for p in raw_merged
        ]

    # 3. Newly opened PRs in window (>= target_date)
    status, raw_opened = _search(
        [gh_bin, "search", "prs", "--author", "@me",
         "--created", f">={today_str}", "--json", "number,title,repository,url,state", "--limit", str(GITHUB_SEARCH_LIMIT)],
        max(timeout, GITHUB_SEARCH_TIMEOUT),
    )
    result["opened_prs_status"] = status
    if status == "observed":
        result["opened_prs_count"] = len(raw_opened)
        result["opened_prs_truncated"] = len(raw_opened) >= GITHUB_SEARCH_LIMIT
        result["opened_prs"] = [
            {
                "repo": p.get("repository", {}).get("nameWithOwner", ""),
                "number": p.get("number"),
                "title": p.get("title"),
                "state": p.get("state"),
                "url": p.get("url"),
            }
            for p in raw_opened
        ]

    return result


def _github_window_start(target_date: date, since: Optional[datetime]) -> str:
    if since is None:
        return target_date.strftime("%Y-%m-%d")
    return since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_urtlog_window(db: Path, start_us: int, end_us: int) -> tuple[int, int, str]:
    """Return total events, failures and the coverage of the selected journal."""
    try:
        if not db.is_file():
            return 0, 0, "missing"
        with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True, timeout=1.0)) as conn:
            for table in ("events", "runs"):
                columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
                if columns:
                    break
            if "at_us" in columns:
                window = "at_us BETWEEN ? AND ?"
                bounds = (start_us, end_us)
            else:
                ts = next((c for c in ("occurred_at", "created_at", "ts", "timestamp") if c in columns), None)
                if ts is None:
                    return 0, 0, "unsupported_schema"
                # Legacy journals store Unix seconds or ISO timestamps, sometimes in TEXT columns.
                timestamp = f"COALESCE(julianday({ts}), julianday({ts}, 'unixepoch'))"
                window = f"{timestamp} BETWEEN julianday(?, 'unixepoch') AND julianday(?, 'unixepoch')"
                bounds = (start_us / 1_000_000, end_us / 1_000_000)
            status = next((c for c in ("status", "outcome") if c in columns), None)
            failures = "0"
            if status:
                failures = f"COUNT(CASE WHEN lower({status}) IN ('failed','error','canceled','timeout') THEN 1 END)"
            total, failed = conn.execute(f"SELECT COUNT(*), {failures} FROM {table} WHERE {window}", bounds).fetchone()
            return total, failed, "observed" if status else "status_unavailable"
    except (OSError, sqlite3.Error):
        return 0, 0, "unreadable"


def _collect_runtime_telemetry_24h(
    hours: int,
    telemetry_paths: Optional[Dict[str, Path]] = None,
) -> Dict[str, Any]:
    """Optional read-only 24h runtime telemetry adapter for Willman, URTLog, and Heyasa."""
    if os.environ.get("PYTEST_CURRENT_TEST") and telemetry_paths is None:
        return {"enabled": False, "reason": "skipped_in_pytest"}
    paths = telemetry_paths or {}
    xdg_state = Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state"))
    willman_db = Path(paths.get("willman_db") or (xdg_state / "subactor" / "willman-project-jobs" / "projects.sqlite"))
    urtlog_db = paths.get("urtlog_db")
    if urtlog_db is None:
        state_dir = os.environ.get("URTLOG_STATE_DIR", "").strip()
        urtlog_db = (Path(state_dir) if state_dir else xdg_state / "urtlog") / "urilog.sqlite3"
        if not state_dir and not urtlog_db.is_file():
            urtlog_db = xdg_state / "uritime" / "urtlog" / "urilog.sqlite3"
    heyasa_plans = Path(paths.get("heyasa_plans") or (xdg_state / "heyasa" / "plans.json"))

    now = datetime.now(timezone.utc)
    end_us = int(now.timestamp()) * 1_000_000 + now.microsecond
    start_us = end_us - int(max(1.0, float(hours)) * 3_600_000_000)
    cutoff = start_us / 1_000_000
    events, failures, read_status = _read_urtlog_window(Path(urtlog_db), start_us, end_us)
    out: Dict[str, Any] = {
        "enabled": True,
        "willman_jobs_24h": 0,
        "willman_uncertain_jobs": 0,
        "urtlog_events_24h": events,
        "urtlog_failed_events_24h": failures,
        "urtlog_read_status": read_status,
        "heyasa_paused_plans": 0,
    }
    if willman_db.is_file():
        try:
            conn = sqlite3.connect(f"file:{willman_db}?mode=ro", uri=True, timeout=1.0)
            out["willman_jobs_24h"] = int(conn.execute("SELECT count(*) FROM jobs WHERE updated >= ?", (cutoff,)).fetchone()[0])
            out["willman_uncertain_jobs"] = int(conn.execute("SELECT count(*) FROM jobs WHERE phase='uncertain'").fetchone()[0])
            conn.close()
        except Exception:
            pass
    if heyasa_plans.is_file():
        try:
            pdata = json.loads(heyasa_plans.read_text(encoding="utf-8"))
            plans = pdata.get("plans", pdata) if isinstance(pdata, dict) else pdata
            if isinstance(plans, list):
                out["heyasa_paused_plans"] = sum(
                    1 for p in plans if isinstance(p, dict) and str(p.get("status", "")).lower() in {"paused", "blocked"}
                )
        except Exception:
            pass
    return out


def gather_summary(
    root: Path,
    hours: int = 24,
    github: bool = True,
    target_date: Optional[date] = None,
    depth: int = 2,
    state_dir: Optional[Path] = None,
    mode: str = "summary",
    telemetry_paths: Optional[Dict[str, Path]] = None,
) -> Dict[str, Any]:
    """Compile either current portfolio/queue snapshot (`summary`) or 24h operational delta (`day`)."""
    normalized_mode = "day" if str(mode).lower() == "day" else "summary"
    started = datetime.now(timezone.utc)
    planfile_data = gather_planfile_daily(root, target_date=target_date, depth=depth)
    day_str = planfile_data["date"]
    pf_extended = _scan_planfile_portfolio_and_blockers(
        root,
        target_date=target_date,
        hours=hours,
        depth=depth,
        now=started,
    )

    pr_summary: Dict[str, Any] = {
        "open_prs_count": 0,
        "merged_prs_count": 0,
        "opened_prs_count": 0,
        "open_prs": [],
        "merged_prs": [],
        "opened_prs": [],
    }
    if not github:
        # No query ran: the counts are not measured and must not read as `0`
        # or as an observed result.
        pr_summary.update({
            "open_prs_status": "disabled",
            "merged_prs_status": "disabled",
            "opened_prs_status": "disabled",
        })
    # `day` is a rolling delta over the requested hours unless a calendar date
    # was pinned; `summary` keeps its "today" PR lists.
    gh_since: Optional[datetime] = (
        started - timedelta(hours=max(1.0, float(hours)))
        if normalized_mode == "day" and target_date is None
        else None
    )
    gh_window = _github_window_start(
        target_date or datetime.strptime(day_str, "%Y-%m-%d").date(), gh_since
    )
    if github:
        queried_prs = query_github_pr_metrics(target_date=target_date, since=gh_since)
        pr_summary.update(queried_prs)
        pr_summary.setdefault("opened_prs_count", len(pr_summary.get("opened_prs", [])))
        pr_summary.setdefault("opened_prs", [])

    scope_str = f"workspace:{root} (depth<={depth})"
    gh_scope = "github:author=@me" if github else "github:disabled(--no-github)"

    if normalized_mode == "day":
        agent_runs = _scan_agent_runs_window(root, state_dir=state_dir, hours=hours)
        counts_labeled = {
            "planfile_completed_24h": _labeled_count(
                planfile_data["completed_count"],
                source=".planfile/sprints/{history-YYYY-MM-DD,current}.yaml(.fast.json)",
                scope=scope_str,
                filter_expr=_completed_filter(day_str),
            ),
            "planfile_new_blockers_24h": _labeled_count(
                pf_extended["new_blockers_count"],
                source=".planfile/sprints/current.yaml(.fast.json)",
                scope=scope_str,
                filter_expr=f"status==blocked & updated_within_last_{int(hours)}h",
            ),
            "agent_runs_completed_24h": _labeled_count(
                agent_runs["completed_runs_count"],
                source=f"{agent_runs['state_tasks_dir']}/*.json",
                scope=scope_str,
                filter_expr=f"status in {{completed,done,ok,success}} & updated_within_last_{int(hours)}h",
            ),
            "agent_runs_failed_24h": _labeled_count(
                agent_runs["failed_runs_count"],
                source=f"{agent_runs['state_tasks_dir']}/*.json",
                scope=scope_str,
                filter_expr=f"status in {{failed,error,stale}} & updated_within_last_{int(hours)}h",
            ),
            "github_merged_prs_24h": _labeled_count(
                _pr_count(pr_summary, "merged_prs_count"),
                source="gh search prs",
                scope=gh_scope,
                filter_expr=_pr_filter(
                    f"author:@me state:closed is:merged merged:>={gh_window}",
                    pr_summary.get("merged_prs_truncated"),
                ),
                status=pr_summary.get("merged_prs_status", "observed"),
            ),
            "github_opened_prs_24h": _labeled_count(
                _pr_count(pr_summary, "opened_prs_count"),
                source="gh search prs",
                scope=gh_scope,
                filter_expr=_pr_filter(
                    f"author:@me created:>={gh_window}",
                    pr_summary.get("opened_prs_truncated"),
                ),
                status=pr_summary.get("opened_prs_status", "observed"),
            ),
        }
        runtime_telemetry = _collect_runtime_telemetry_24h(hours, telemetry_paths=telemetry_paths)
        return {
            "schema": SCHEMA,
            "mode": "day",
            "report_kind": "day_24h_delta",
            "root": str(root),
            "hours": hours,
            "depth": depth,
            "timestamp": started.isoformat(),
            "date": day_str,
            "github_window_since": gh_window,
            "delta_24h": {
                "window_hours": hours,
                "completed_tasks_count": planfile_data["completed_count"],
                "completed_tickets": planfile_data["completed_tickets"],
                "new_blockers_count": pf_extended["new_blockers_count"],
                "new_blockers": pf_extended["new_blockers"][:20],
                "agent_runs_telemetry": agent_runs["telemetry_status"],
                "agent_runs_completed": agent_runs["completed_runs_count"],
                "agent_runs_failed": agent_runs["failed_runs_count"],
                "agent_runs_running": agent_runs["running_runs_count"],
                "recent_agent_runs": agent_runs["recent_runs"],
                "runtime_telemetry_24h": runtime_telemetry,
                "merged_prs_count": _pr_count(pr_summary, "merged_prs_count"),
                "merged_prs_truncated": bool(pr_summary.get("merged_prs_truncated")),
                "merged_prs_status": pr_summary.get("merged_prs_status", "observed"),
                "merged_prs": pr_summary.get("merged_prs", []),
                "opened_prs_count": _pr_count(pr_summary, "opened_prs_count"),
                "opened_prs_truncated": bool(pr_summary.get("opened_prs_truncated")),
                "opened_prs_status": pr_summary.get("opened_prs_status", "observed"),
                "opened_prs": pr_summary.get("opened_prs", []),
            },
            "planfile": {
                "completed_today": planfile_data["completed_count"],
                "duplicates_collapsed": planfile_data.get("duplicates_collapsed", 0),
                "unknown_completion_time_count": planfile_data.get("unknown_completion_time_count", 0),
                "new_blockers_24h": pf_extended["new_blockers_count"],
                "completed_tickets": planfile_data["completed_tickets"],
                "new_blockers": pf_extended["new_blockers"][:20],
            },
            "agent_runs": agent_runs,
            "github": {
                "merged_prs_count": _pr_count(pr_summary, "merged_prs_count"),
                "opened_prs_count": _pr_count(pr_summary, "opened_prs_count"),
                "merged_prs_truncated": bool(pr_summary.get("merged_prs_truncated")),
                "opened_prs_truncated": bool(pr_summary.get("opened_prs_truncated")),
                "merged_prs_status": pr_summary.get("merged_prs_status", "observed"),
                "opened_prs_status": pr_summary.get("opened_prs_status", "observed"),
                "merged_prs": pr_summary.get("merged_prs", []),
                "opened_prs": pr_summary.get("opened_prs", []),
            },
            "counts_labeled": counts_labeled,
        }

    leases_snap = _scan_active_leases_snapshot(root, depth=depth)
    counts_labeled = {
        "planfile_queued_actionable": _labeled_count(
            planfile_data["queued_count"],
            source=".planfile/sprints/current.yaml(.fast.json)",
            scope=scope_str,
            filter_expr="status in {todo,open,in_progress,planned} (current sprint only; excludes blocked/done/history)",
        ),
        "planfile_in_progress": _labeled_count(
            pf_extended["in_progress_count"],
            source=".planfile/sprints/current.yaml(.fast.json)",
            scope=scope_str,
            filter_expr="status == in_progress (current sprint)",
        ),
        "planfile_blocked_total": _labeled_count(
            pf_extended["blocked_total_count"],
            source=".planfile/sprints/current.yaml(.fast.json)",
            scope=scope_str,
            filter_expr="status == blocked (current sprint)",
        ),
        "planfile_current_sprint_all_entries": _labeled_count(
            pf_extended["all_current_sprint_entries"],
            source=".planfile/sprints/current.yaml(.fast.json)",
            scope=scope_str,
            filter_expr="all statuses in current sprint (excludes archived history-*.yaml)",
        ),
        "planfile_completed_today": _labeled_count(
            planfile_data["completed_count"],
            source=".planfile/sprints/{history-YYYY-MM-DD,current}.yaml(.fast.json)",
            scope=scope_str,
            filter_expr=_completed_filter(day_str),
        ),
        "subactor_active_leases": _labeled_count(
            leases_snap["active_leases_count"],
            source=".subactor/leases/*.json",
            scope=scope_str,
            filter_expr="phase not in {released,merged,closed,cancelled}",
        ),
        "subactor_active_live_leases": _labeled_count(
            leases_snap["active_live_leases_count"],
            source=".subactor/leases/*.json",
            scope=scope_str,
            filter_expr="non-terminal and expiresAt >= now",
        ),
        "subactor_expired_non_terminal_leases": _labeled_count(
            leases_snap["expired_non_terminal_leases_count"],
            source=".subactor/leases/*.json",
            scope=scope_str,
            filter_expr="non-terminal and expiresAt < now",
        ),
        "github_open_prs_queue": _labeled_count(
            _pr_count(pr_summary, "open_prs_count"),
            source="gh search prs",
            scope=gh_scope,
            filter_expr="author:@me state:open (limit<=50, truncated>=50)" if pr_summary.get("open_prs_truncated") else "author:@me state:open (limit<=50)",
            status=pr_summary.get("open_prs_status", "observed"),
        ),
        "github_merged_prs_today": _labeled_count(
            _pr_count(pr_summary, "merged_prs_count"),
            source="gh search prs",
            scope=gh_scope,
            filter_expr=_pr_filter(
                f"author:@me state:closed is:merged merged:>={day_str}",
                pr_summary.get("merged_prs_truncated"),
            ),
            status=pr_summary.get("merged_prs_status", "observed"),
        ),
    }

    return {
        "schema": SCHEMA,
        "mode": "summary",
        "report_kind": "portfolio_queue_snapshot",
        "root": str(root),
        "hours": hours,
        "depth": depth,
        "timestamp": started.isoformat(),
        "date": day_str,
        "portfolio_snapshot": {
            "repositories_with_planfile": pf_extended["repositories_with_planfile"],
            "queued_actionable": planfile_data["queued_count"],
            "open_or_todo": pf_extended["open_or_todo_count"],
            "in_progress": pf_extended["in_progress_count"],
            "planned": pf_extended["planned_count"],
            "blocked_total": pf_extended["blocked_total_count"],
            "all_current_sprint_entries": pf_extended["all_current_sprint_entries"],
            "estimated_minutes": planfile_data["total_estimated_minutes"],
            "active_leases_count": leases_snap["active_leases_count"],
            "active_live_leases_count": leases_snap["active_live_leases_count"],
            "expired_non_terminal_leases_count": leases_snap["expired_non_terminal_leases_count"],
            "terminal_leases_count": leases_snap["terminal_leases_count"],
            "open_prs_count": _pr_count(pr_summary, "open_prs_count"),
            "open_prs_truncated": bool(pr_summary.get("open_prs_truncated")),
            "open_prs_status": pr_summary.get("open_prs_status", "observed"),
        },
        "planfile": {
            "completed_today": planfile_data["completed_count"],
            "duplicates_collapsed": planfile_data.get("duplicates_collapsed", 0),
            "unknown_completion_time_count": planfile_data.get("unknown_completion_time_count", 0),
            "queued": planfile_data["queued_count"],
            "in_progress": pf_extended["in_progress_count"],
            "blocked": pf_extended["blocked_total_count"],
            "all_current_sprint_entries": pf_extended["all_current_sprint_entries"],
            "estimated_minutes": planfile_data["total_estimated_minutes"],
            "completed_tickets": planfile_data["completed_tickets"],
            "queued_tickets": planfile_data["queued_tickets"][:20],
        },
        "leases": leases_snap,
        "github": {
            **pr_summary,
            **{
                key: _pr_count(pr_summary, key)
                for key in ("open_prs_count", "merged_prs_count", "opened_prs_count")
            },
        },
        "counts_labeled": counts_labeled,
    }


def gather_day(
    root: Path,
    hours: int = 24,
    github: bool = True,
    target_date: Optional[date] = None,
    depth: int = 2,
    state_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Compile 24h operational delta (`monag day`)."""
    return gather_summary(
        root=root,
        hours=hours,
        github=github,
        target_date=target_date,
        depth=depth,
        state_dir=state_dir,
        mode="day",
    )


def _fmt_label_suffix(labeled: Optional[Dict[str, Any]], default_source: str, default_filter: str) -> str:
    if isinstance(labeled, dict):
        src = labeled.get("source") or default_source
        scope = labeled.get("scope") or "workspace"
        flt = labeled.get("filter") or default_filter
        return f" *(źródło: `{src}`, zakres: `{scope}`, filtr: `{flt}`)*"
    return f" *(źródło: `{default_source}`, filtr: `{default_filter}`)*"


def format_markdown(data: Dict[str, Any]) -> str:
    """Format `day` (24h operational delta) or `summary` (portfolio/queue snapshot) into Markdown."""
    mode = str(data.get("mode") or "summary").lower()
    day = data.get("date", str(date.today()))
    labels = data.get("counts_labeled") or {}

    undated = (data.get("planfile") or {}).get("unknown_completion_time_count", 0)
    time_note = f" (pominięte zadania bez daty ukończenia: {undated})" if undated else ""
    dups = (data.get("planfile") or {}).get("duplicates_collapsed", 0)
    dup_note = f" (zdeduplikowane kopie w innych checkoutach: {dups})" if dups else ""

    def _pr_value(count: Any, status: Any) -> str:
        """Render a PR count, or the absence of one; never an unobserved query as `0`."""
        if status in (None, "observed") and count is not None:
            return f"`{count}`"
        if status == "disabled":
            return "brak danych (GitHub wyłączony: `--no-github`)"
        if status == "unavailable":
            return "brak danych (źródło GitHub niedostępne)"
        return "brak danych (zapytanie `gh search prs` nie powiodło się)"

    if mode == "day":
        delta = data.get("delta_24h") or {}
        gh = data.get("github") or {}
        hours = data.get("hours", 24)
        if isinstance(hours, float) and hours.is_integer():
            hours = int(hours)
        gh_window = data.get("github_window_since") or day
        comp_cnt = delta.get("completed_tasks_count", (data.get("planfile") or {}).get("completed_today", 0))
        blk_cnt = delta.get("new_blockers_count", 0)
        runs_ok = delta.get("agent_runs_completed", 0)
        runs_fail = delta.get("agent_runs_failed", 0)
        runs_state = data.get("agent_runs") or {}
        telemetry_status = delta.get("agent_runs_telemetry") or runs_state.get("telemetry_status") or "observed"
        runs_dir = runs_state.get("state_tasks_dir", "state_dir/tasks")
        if telemetry_status == "observed":
            run_lines = [
                (
                    f"- **Zakończone przebiegi agentów (ostatnie {hours}h)**: `{runs_ok}` ukończonych"
                    + _fmt_label_suffix(labels.get("agent_runs_completed_24h"), "state_dir/tasks/*.json", f"status==completed & updated<={hours}h")
                ),
                (
                    f"- **Nieudane / przerwane przebiegi agentów (ostatnie {hours}h)**: `{runs_fail}` błędnych"
                    + _fmt_label_suffix(labels.get("agent_runs_failed_24h"), "state_dir/tasks/*.json", f"status in {{failed,stale}} & updated<={hours}h")
                ),
            ]
        else:
            reason = "katalog zadań nie istnieje" if telemetry_status == "missing" else "katalog zadań jest pusty"
            run_lines = [
                (
                    f"- **Przebiegi agentów (ostatnie {hours}h)**: brak telemetrii ({reason}: `{runs_dir}`); liczby nie są mierzone"
                    + _fmt_label_suffix(labels.get("agent_runs_completed_24h"), "state_dir/tasks/*.json", f"status==completed & updated<={hours}h")
                ),
            ]
        merged_cnt = delta.get("merged_prs_count", gh.get("merged_prs_count", 0))
        opened_cnt = delta.get("opened_prs_count", gh.get("opened_prs_count", 0))
        merged_status = delta.get("merged_prs_status", gh.get("merged_prs_status"))
        opened_status = delta.get("opened_prs_status", gh.get("opened_prs_status"))

        lines = [
            f"# MONAG {hours}h Operational Delta (`day` — {day}, okno: {hours}h)",
            "",
            f"## 1. {hours}h Delta — Planfile & Uruchomienia Agentów",
            (
                f"- **Ukończone zadania (dzień kalendarzowy {day})**: `{comp_cnt}` zadań{time_note}{dup_note}"
                + _fmt_label_suffix(labels.get("planfile_completed_24h"), ".planfile/sprints", f"date=={day}")
            ),
            (
                f"- **Nowe blokery (ostatnie {hours}h)**: `{blk_cnt}` zadań"
                + _fmt_label_suffix(labels.get("planfile_new_blockers_24h"), ".planfile/sprints/current.yaml", f"status==blocked & updated<={hours}h")
            ),
            *run_lines,
            "",
            f"## 2. {hours}h Delta — GitHub Pull Requests",
            (
                f"- **Zmergowane PR (>= {gh_window})**: " + _pr_value(merged_cnt, merged_status)
                + _fmt_label_suffix(labels.get("github_merged_prs_24h"), "gh search prs", f"is:merged merged:>={gh_window}")
            ),
            (
                f"- **Nowo otwarte PR (>= {gh_window})**: " + _pr_value(opened_cnt, opened_status)
                + _fmt_label_suffix(labels.get("github_opened_prs_24h"), "gh search prs", f"created:>={gh_window}")
            ),
            "",
        ]

        telemetry = delta.get("runtime_telemetry_24h") or {}
        coverage = telemetry.get("urtlog_read_status")
        if coverage:
            lines.append(f"### Dziennik URTLog z ostatnich {hours}h")
            if coverage == "observed":
                lines.append(f"Zdarzenia ogółem {telemetry['urtlog_events_24h']}, w tym błędne {telemetry['urtlog_failed_events_24h']}.")
            elif coverage == "status_unavailable":
                lines.append(f"Zdarzenia ogółem {telemetry['urtlog_events_24h']}. Dziennik nie podaje statusu zdarzeń.")
            else:
                reasons = {"missing": "Brak pliku dziennika.", "unreadable": "Odczyt dziennika nie powiódł się.",
                           "unsupported_schema": "Schemat dziennika nie zawiera obsługiwanej kolumny czasu."}
                lines.append(reasons.get(coverage, "Brak danych o zdarzeniach."))
            lines.append("")

        new_blockers = delta.get("new_blockers") or []
        if new_blockers:
            lines.append(f"### Nowe blokery wykryte w oknie {hours}h:")
            for b in new_blockers[:5]:
                lines.append(f"- 🛑 **[{b.get('repo')}]** `{b.get('id')}`: {b.get('title')} ({b.get('reason')})")
            lines.append("")

        recent_runs = delta.get("recent_agent_runs") or []
        if recent_runs:
            lines.append(f"### Ostatnie przebiegi agentów ({hours}h):")
            for r in recent_runs[:5]:
                icon = "✓" if r.get("status") in ("completed", "done", "ok", "success") else "✗"
                tkt = f" (`{r.get('ticket')}`)" if r.get("ticket") else ""
                lines.append(f"- {icon} **[{r.get('status')}]** `{r.get('id')}`{tkt}: {r.get('task')}")
            lines.append("")

        merged_prs = delta.get("merged_prs") or gh.get("merged_prs", [])
        if merged_prs:
            lines.append(f"### Zmergowane Pull Requesty w oknie {hours}h:")
            for pr in merged_prs[:5]:
                lines.append(f"- ✓ **[{pr.get('repo')}]** `#{pr.get('number')}`: {pr.get('title')}")
            lines.append("")

        opened_prs = delta.get("opened_prs") or gh.get("opened_prs", [])
        if opened_prs:
            lines.append(f"### Nowo otwarte Pull Requesty w oknie {hours}h:")
            for pr in opened_prs[:5]:
                lines.append(f"- ➕ **[{pr.get('repo')}]** `#{pr.get('number')}`: {pr.get('title')}")
            lines.append("")

        completed = delta.get("completed_tickets") or (data.get("planfile") or {}).get("completed_tickets", [])
        if completed:
            lines.append(f"### Ukończone zadania Planfile (dzień kalendarzowy {day}):")
            for t in completed[:5]:
                lines.append(f"- ✓ **[{t.get('repo')}]** `{t.get('id')}`: {t.get('title')}")
            lines.append("")

        return "\n".join(lines)

    # mode == "summary": Current Portfolio & Queue Snapshot
    pf = data.get("planfile", {})
    gh = data.get("github", {})
    snap = data.get("portfolio_snapshot") or {}

    est_mins = pf.get("estimated_minutes", 0)
    est_hours = round(est_mins / 60.0, 1)
    queued_cnt = pf.get("queued", 0)
    in_prog_cnt = pf.get("in_progress", snap.get("in_progress", 0))
    blocked_cnt = pf.get("blocked", snap.get("blocked_total", 0))
    all_curr_cnt = pf.get("all_current_sprint_entries", snap.get("all_current_sprint_entries", queued_cnt))
    active_leases = snap.get("active_leases_count", (data.get("leases") or {}).get("active_leases_count", 0))

    lines = [
        f"# MONAG Portfolio & Queue Summary ({day})",
        "",
        "## 1. Bieżący Stan Kolejki i Portfela (Snapshot)",
        (
            f"- **Oczekujące w kolejce**: `{queued_cnt}` zadań (szacunkowo `{est_mins} min` / `~{est_hours}h`)"
            + _fmt_label_suffix(
                labels.get("planfile_queued_actionable"),
                ".planfile/sprints/current.yaml",
                "status in {todo,open,in_progress,planned}",
            )
        ),
        (
            f"- **W trakcie realizacji (in_progress)**: `{in_prog_cnt}` zadań"
            + _fmt_label_suffix(
                labels.get("planfile_in_progress"),
                ".planfile/sprints/current.yaml",
                "status == in_progress",
            )
        ),
        (
            f"- **Zablokowane w bieżącym sprincie**: `{blocked_cnt}` zadań"
            + _fmt_label_suffix(
                labels.get("planfile_blocked_total"),
                ".planfile/sprints/current.yaml",
                "status == blocked",
            )
        ),
        (
            f"- **Wszystkie wpisy bieżącego sprintu**: `{all_curr_cnt}` rekordów"
            + _fmt_label_suffix(
                labels.get("planfile_current_sprint_all_entries"),
                ".planfile/sprints/current.yaml",
                "all statuses in current sprint (excl. archived history-*.yaml)",
            )
        ),
        (
            f"- **Aktywne dzierżawy robocze (.subactor/leases)**: `{active_leases}`"
            + _fmt_label_suffix(
                labels.get("subactor_active_leases"),
                ".subactor/leases/*.json",
                "phase not in {released,merged,closed,cancelled}",
            )
        ),
        (
            f"- **Wykonane dzisiaj**: `{pf.get('completed_today', 0)}` zadań{time_note}{dup_note}"
            + _fmt_label_suffix(
                labels.get("planfile_completed_today"),
                ".planfile/sprints/{history,current}.yaml",
                f"completed on {day}",
            )
        ),
        "",
        "## 2. Kolejka GitHub Pull Requests",
        (
            "- **Otwarte PR w kolejce**: " + _pr_value(gh.get("open_prs_count", 0), gh.get("open_prs_status"))
            + _fmt_label_suffix(
                labels.get("github_open_prs_queue"),
                "gh search prs",
                "author:@me state:open",
            )
        ),
        (
            f"- **Zmergowane dzisiaj (>= {day})**: " + _pr_value(gh.get("merged_prs_count", 0), gh.get("merged_prs_status"))
            + _fmt_label_suffix(
                labels.get("github_merged_prs_today"),
                "gh search prs",
                f"author:@me is:merged merged:>={day}",
            )
        ),
        "",
    ]

    open_prs = gh.get("open_prs", [])
    if open_prs:
        lines.append("### Otwarte Pull Requesty w kolejce do zmergowania:")
        for pr in open_prs[:5]:
            lines.append(f"- ⏳ **[{pr.get('repo')}]** `#{pr.get('number')}`: {pr.get('title')}")
        if len(open_prs) > 5:
            lines.append(f"  *...oraz {len(open_prs) - 5} kolejnych otwartych PR.*")
        lines.append("")

    completed = pf.get("completed_tickets", [])
    if completed:
        lines.append("### Ostatnio ukończone zadania Planfile dzisiaj:")
        for t in completed[:5]:
            lines.append(f"- ✓ **[{t.get('repo')}]** `{t.get('id')}`: {t.get('title')}")
        if len(completed) > 5:
            lines.append(f"  *...oraz {len(completed) - 5} kolejnych zrealizowanych dzisiaj zadań.*")
        lines.append("")

    queued = pf.get("queued_tickets", [])
    if queued:
        lines.append("### Przykładowe zadania w kolejce:")
        for t in queued[:5]:
            prio = t.get("priority", "normal")
            lines.append(f"- ⏳ **[{t.get('repo')}]** `[{prio}]` `{t.get('id')}`: {t.get('title')}")
        if len(queued) > 5:
            lines.append(f"  *...oraz {pf.get('queued', len(queued)) - 5} kolejnych zadań oczekujących w kolejce.*")
        lines.append("")

    return "\n".join(lines)
