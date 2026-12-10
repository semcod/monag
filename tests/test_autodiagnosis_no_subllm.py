"""``autodiagnose --no-subllm`` must never discover or call a SubLLM runner."""
from unittest.mock import patch

from monag import autodiagnosis
from monag.cli import main

ANOMALY = {"code": "REPO_DIRTY", "target": "willman", "severity": "medium", "message": "dirty tree"}


def test_use_subllm_false_never_discovers_a_runner():
    with patch.object(autodiagnosis, "_find_subllm_runner", side_effect=AssertionError("discovered")):
        tickets = autodiagnosis.synthesize_tickets_with_subllm({"anomalies": [ANOMALY]}, use_subllm=False)
    assert len(tickets) == 1


def test_use_subllm_false_ignores_an_explicit_runner():
    calls = []
    autodiagnosis.synthesize_tickets_with_subllm([ANOMALY], runner=lambda p: calls.append(p) or "{}",
                                                 use_subllm=False)
    assert calls == []


def test_runner_none_still_auto_discovers_by_default():
    calls = []
    with patch.object(autodiagnosis, "_find_subllm_runner", return_value=lambda p: calls.append(p) or "{}"):
        autodiagnosis.synthesize_tickets_with_subllm([ANOMALY])
    assert len(calls) == 1


def test_cli_no_subllm_makes_no_llm_call(capsys):
    report = {"schema": "monag.autodiagnosis/v1", "timestamp": "2026-12-10T09:00:00+00:00", "root": "/w",
              "repositories_checked": 1, "repositories_cached": 0, "anomalies_count": 1, "anomalies": [ANOMALY]}
    with patch("monag.autoupdate.check_for_updates"), \
            patch("monag.autodiagnosis.diagnose_fleet", return_value=report), \
            patch.object(autodiagnosis, "_find_subllm_runner", side_effect=AssertionError("discovered")):
        assert main(["--json", "autodiagnose", "--no-subllm"]) == 0
    assert '"tickets"' in capsys.readouterr().out
