"""`monag day` must not report floors, duplicates or unmeasured zeros (ticket-175)."""

from __future__ import annotations

import json
import subprocess
import time
from datetime import date
from pathlib import Path
from unittest.mock import patch

from monag import summary

_EMPTY_PRS = {
    "open_prs_count": 0,
    "merged_prs_count": 0,
    "opened_prs_count": 0,
    "open_prs": [],
    "merged_prs": [],
    "opened_prs": [],
}

_DAY = date(2026, 12, 9)
_FINISHED = "2026-12-09T07:58:26.356405+00:00"


def _write_sprint(repo: Path, ticket: dict) -> None:
    sprints = repo / ".planfile" / "sprints"
    sprints.mkdir(parents=True, exist_ok=True)
    (sprints / "current.yaml").write_text(
        json.dumps({"sprint": {"tickets": {"PLF-001": ticket}}}), encoding="utf-8"
    )


def _done_ticket(title: str, finished_at: str = _FINISHED) -> dict:
    return {"status": "done", "name": title, "execution": {"finished_at": finished_at}}


def _write_origin(repo: Path, url: str) -> None:
    git_dir = repo / ".git"
    git_dir.mkdir(parents=True, exist_ok=True)
    (git_dir / "config").write_text(f'[remote "origin"]\n\turl = {url}\n', encoding="utf-8")


def test_duplicate_checkouts_collapse_one_completed_ticket(tmp_path: Path) -> None:
    first = tmp_path / "heyasa" / "app-heyasa-com"
    second = tmp_path / "paxlet-com" / "app-heyasa-com"
    _write_sprint(first, _done_ticket("Retire legacy OTP proxy"))
    _write_sprint(second, _done_ticket("Retire legacy OTP proxy"))
    _write_origin(first, "git@github.com:heyasa/app-heyasa-com.git")
    _write_origin(second, "https://github.com/heyasa/app-heyasa-com.git")

    data = summary.gather_planfile_daily(tmp_path, target_date=_DAY)

    assert data["completed_count"] == 1
    assert data["duplicates_collapsed"] == 1
    kept = data["completed_tickets"][0]
    assert kept["id"] == "PLF-001"
    assert kept["duplicate_checkouts"] == ["paxlet-com/app-heyasa-com"]
    assert "_repo_identity" not in kept


def test_same_ticket_id_in_repositories_with_different_origins_stays_separate(tmp_path: Path) -> None:
    first = tmp_path / "oqllm" / "user"
    second = tmp_path / "cotutorial" / "user"
    for repo in (first, second):
        _write_sprint(repo, _done_ticket("Upgrade dependencies"))
    _write_origin(first, "git@github.com:oqllm/user.git")
    _write_origin(second, "git@github.com:cotutorial/user.git")

    data = summary.gather_planfile_daily(tmp_path, target_date=_DAY)

    assert data["completed_count"] == 2
    assert data["duplicates_collapsed"] == 0


def test_checkouts_without_origin_are_never_merged(tmp_path: Path) -> None:
    _write_sprint(tmp_path / "first", _done_ticket("A"))
    _write_sprint(tmp_path / "second", _done_ticket("A"))

    data = summary.gather_planfile_daily(tmp_path, target_date=_DAY)

    assert data["completed_count"] == 2
    assert data["duplicates_collapsed"] == 0


def test_origin_normalization_covers_ssh_https_and_scp_forms() -> None:
    expected = "github.com/heyasa/app-heyasa-com"
    assert summary._normalize_origin("git@github.com:heyasa/app-heyasa-com.git") == expected
    assert summary._normalize_origin("https://github.com/heyasa/app-heyasa-com.git") == expected
    assert summary._normalize_origin("ssh://git@github.com/heyasa/app-heyasa-com") == expected
    assert summary._normalize_origin("https://GitHub.com/heyasa/app-heyasa-com/") == expected


def test_distinct_tickets_in_two_repositories_stay_separate(tmp_path: Path) -> None:
    _write_sprint(tmp_path / "heyasa" / "app-heyasa-com", _done_ticket("Retire legacy OTP proxy"))
    _write_sprint(
        tmp_path / "maskservice" / "viewer",
        _done_ticket("Resolve viewer syntax error", "2026-12-09T08:59:05.370097+00:00"),
    )

    data = summary.gather_planfile_daily(tmp_path, target_date=_DAY)

    assert data["completed_count"] == 2
    assert data["duplicates_collapsed"] == 0
    assert all("duplicate_checkouts" not in row for row in data["completed_tickets"])


def _fake_gh(count: int):
    calls: list[list[str]] = []

    def _run(argv: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        payload = [
            {
                "number": i,
                "title": f"pr-{i}",
                "repository": {"nameWithOwner": "o/r"},
                "url": f"https://example/{i}",
                "state": "merged",
            }
            for i in range(count)
        ]
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(payload), stderr="")

    return calls, _run


def test_github_search_uses_full_limit_and_flags_truncation() -> None:
    calls, runner = _fake_gh(1000)
    with patch("monag.summary.shutil.which", return_value="/usr/bin/gh"), patch(
        "monag.summary.subprocess.run", side_effect=runner
    ):
        result = summary.query_github_pr_metrics(target_date=_DAY)

    merged_call = next(argv for argv in calls if "--merged" in argv)
    assert merged_call[merged_call.index("--limit") + 1] == "1000"
    assert result["merged_prs_count"] == 1000
    assert result["merged_prs_truncated"] is True

    calls, runner = _fake_gh(3)
    with patch("monag.summary.shutil.which", return_value="/usr/bin/gh"), patch(
        "monag.summary.subprocess.run", side_effect=runner
    ):
        result = summary.query_github_pr_metrics(target_date=_DAY)
    assert result["merged_prs_count"] == 3
    assert result["merged_prs_truncated"] is False


def test_day_labels_disclose_pr_limit(tmp_path: Path) -> None:
    prs = dict(
        _EMPTY_PRS,
        merged_prs_count=1000,
        merged_prs_truncated=True,
        opened_prs_count=5,
        opened_prs_truncated=False,
    )
    with patch("monag.summary.query_github_pr_metrics", return_value=prs):
        data = summary.gather_summary(tmp_path, github=True, mode="day", state_dir=tmp_path)

    labels = data["counts_labeled"]
    assert labels["github_merged_prs_24h"]["filter"].endswith("(limit<=1000, truncated>=1000)")
    assert labels["github_opened_prs_24h"]["filter"].endswith("(limit<=1000)")
    md = summary.format_markdown(data)
    assert "(limit<=1000, truncated>=1000)" in md


def test_missing_agent_telemetry_is_not_reported_as_zero(tmp_path: Path) -> None:
    data = summary.gather_summary(tmp_path, github=False, mode="day", state_dir=tmp_path / "absent")

    assert data["delta_24h"]["agent_runs_telemetry"] == "missing"
    assert data["agent_runs"]["telemetry_status"] == "missing"
    md = summary.format_markdown(data)
    assert "brak telemetrii" in md
    assert "`0` ukończonych" not in md
    assert "`0` błędnych" not in md


def test_empty_agent_telemetry_directory_is_not_reported_as_zero(tmp_path: Path) -> None:
    (tmp_path / "tasks").mkdir()
    data = summary.gather_summary(tmp_path, github=False, mode="day", state_dir=tmp_path)

    assert data["delta_24h"]["agent_runs_telemetry"] == "empty"
    assert "brak telemetrii" in summary.format_markdown(data)


def test_observed_agent_telemetry_reports_counts(tmp_path: Path) -> None:
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / "run-1.json").write_text(
        json.dumps({"updated": time.time(), "status": "completed", "task": "fix day report"}),
        encoding="utf-8",
    )

    data = summary.gather_summary(tmp_path, github=False, mode="day", state_dir=tmp_path)

    assert data["delta_24h"]["agent_runs_telemetry"] == "observed"
    assert data["delta_24h"]["agent_runs_completed"] == 1
    md = summary.format_markdown(data)
    assert "`1` ukończonych" in md
    assert "brak telemetrii" not in md


def test_failed_github_query_is_not_reported_as_zero(tmp_path: Path) -> None:
    def _run(argv: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="HTTP 403: secondary rate limit")

    with patch("monag.summary.shutil.which", return_value="/usr/bin/gh"), patch(
        "monag.summary.subprocess.run", side_effect=_run
    ):
        data = summary.gather_summary(tmp_path, github=True, mode="day", state_dir=tmp_path)

    assert data["delta_24h"]["merged_prs_status"] == "failed"
    assert data["delta_24h"]["opened_prs_status"] == "failed"
    assert data["delta_24h"]["merged_prs_count"] is None
    assert data["delta_24h"]["opened_prs_count"] is None
    assert data["github"]["merged_prs_count"] is None
    labels = data["counts_labeled"]
    assert labels["github_merged_prs_24h"]["value"] is None
    assert labels["github_merged_prs_24h"]["status"] == "failed"
    assert labels["github_opened_prs_24h"]["value"] is None
    assert labels["github_opened_prs_24h"]["status"] == "failed"
    md = summary.format_markdown(data)
    assert "brak danych" in md
    assert "`0`" not in md.split("## 2.")[1]


def test_disabled_github_is_not_reported_as_zero(tmp_path: Path) -> None:
    data = summary.gather_summary(tmp_path, github=False, mode="day", state_dir=tmp_path)

    assert data["delta_24h"]["merged_prs_status"] == "disabled"
    assert data["delta_24h"]["opened_prs_status"] == "disabled"
    assert data["delta_24h"]["merged_prs_count"] is None
    assert data["delta_24h"]["opened_prs_count"] is None
    assert data["counts_labeled"]["github_merged_prs_24h"]["value"] is None
    md = summary.format_markdown(data)
    assert "brak danych (GitHub wyłączony" in md
    assert "`0`" not in md.split("## 2.")[1]


def test_observed_pr_counts_stay_numbers_with_status(tmp_path: Path) -> None:
    prs = dict(
        _EMPTY_PRS,
        merged_prs_count=7,
        opened_prs_count=2,
        open_prs_status="observed",
        merged_prs_status="observed",
        opened_prs_status="observed",
    )
    with patch("monag.summary.query_github_pr_metrics", return_value=prs):
        data = summary.gather_summary(tmp_path, github=True, mode="day", state_dir=tmp_path)

    assert data["delta_24h"]["merged_prs_count"] == 7
    assert data["delta_24h"]["opened_prs_count"] == 2
    labels = data["counts_labeled"]
    assert labels["github_merged_prs_24h"]["value"] == 7
    assert labels["github_merged_prs_24h"]["status"] == "observed"
    assert labels["github_opened_prs_24h"]["value"] == 2
    assert "`7`" in summary.format_markdown(data)


def test_timed_out_github_query_is_reported_as_failed() -> None:
    def _run(argv: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(argv, 60)

    with patch("monag.summary.shutil.which", return_value="/usr/bin/gh"), patch(
        "monag.summary.subprocess.run", side_effect=_run
    ):
        result = summary.query_github_pr_metrics(target_date=_DAY)

    assert result["merged_prs_status"] == "failed"
    assert result["opened_prs_status"] == "failed"
    assert result["open_prs_status"] == "failed"


def test_full_limit_queries_use_extended_timeout() -> None:
    seen: list[tuple[list[str], int]] = []

    def _run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.append((argv, int(kwargs.get("timeout", 0))))  # type: ignore[arg-type]
        return subprocess.CompletedProcess(argv, 0, stdout="[]", stderr="")

    with patch("monag.summary.shutil.which", return_value="/usr/bin/gh"), patch(
        "monag.summary.subprocess.run", side_effect=_run
    ):
        summary.query_github_pr_metrics(target_date=_DAY, timeout=15)

    merged = next(item for item in seen if "--merged" in item[0])
    opened = next(item for item in seen if "--created" in item[0])
    assert merged[1] == 60
    assert opened[1] == 60
