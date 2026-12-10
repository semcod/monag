# Ticket 176: autodiagnose --no-subllm still synthesizes tickets through SubLLM because runner None means auto-discover

- **ID**: ticket-176
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-10

## Goal and scope

`autodiagnose --no-subllm` passed `runner=None` to `synthesize_tickets_with_subllm()`, which treats `None` as "discover a runner". So SubLLM was still called once per anomaly. On .212, `willman-observation-collect` runs it for two repos every ~5 min. The calls went through route `koru-agent/nl-to-koru-dsl` to the local GPU Ollama (`qwen3-coder:30b`), against the owner rule "only d1 on the local GPU". New parameter `use_subllm`: when it is `False`, synthesis is deterministic only. The CLI passes it, and `runner=None` still auto-discovers by default.

## Acceptance criteria

- [x] AC-01: `tests/test_autodiagnosis_no_subllm.py` (4 tests). Without the fix, 3 of them fail.
- [x] AC-02: Live: before the fix, one `monag autodiagnose --no-subllm` run for willman added 1 chat request in the local Ollama log.
- [x] AC-03: Full suite 730 passed, 1 skipped. `./project/governance-check.sh`: GOV-PASS.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 54 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
