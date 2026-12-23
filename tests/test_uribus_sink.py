"""monag publishes host pressure to the loopback UriBus (advisory only)."""

from __future__ import annotations

from monag.uribus_sink import (
    build_snapshot_eval_arguments,
    emit_snapshot_to_uribus,
    resolve_uribus_url,
)


def _snapshot(**host):
    return {
        'observed_at': '2026-12-11T16:20:00+00:00',
        'agent_count': 8,
        'repositories_discovered': 1597,
        'duration_seconds': 14.45,
        'host': {
            'ramPercent': 48.9,
            'swapPercent': 65.04,
            'commitPercent': 177.47,
            'memoryPressureFull': 0.0,
            'signals': ['commit'],
            **host,
        },
    }


def test_commit_pressure_becomes_monag_commit_pressure():
    args = build_snapshot_eval_arguments(_snapshot())
    assert args['reason_code'] == 'MONAG_COMMIT_PRESSURE'
    assert args['outcome'] == 'failed'
    assert args['state_clean'] is False
    assert args['failure_class'] == 'transient_infra'
    assert args['target_urn'].startswith('urn:monag:host:')
    assert 'agents=8' in args['detail']


def test_swap_outranks_pressure_in_the_reason_code():
    args = build_snapshot_eval_arguments(_snapshot(signals=['pressure', 'swap']))
    assert args['reason_code'] == 'MONAG_SWAP_PRESSURE'


def test_healthy_host_is_monag_clean():
    args = build_snapshot_eval_arguments(_snapshot(signals=[]))
    assert args['reason_code'] == 'MONAG_CLEAN'
    assert args['outcome'] == 'succeeded'
    assert 'failure_class' not in args


def test_emission_is_opt_in_and_fails_open():
    assert resolve_uribus_url(None, environ={}) is None
    assert resolve_uribus_url(None, environ={'MONAG_EMIT_URIBUS': '1'}) == 'http://127.0.0.1:18799'
    assert emit_snapshot_to_uribus(_snapshot(), environ={}) == {'enabled': False, 'sent': False}
    result = emit_snapshot_to_uribus(_snapshot(), uribus_url='http://127.0.0.1:1', timeout_seconds=0.5)
    assert result['enabled'] is True and result['sent'] is False
