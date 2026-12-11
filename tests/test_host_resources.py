"""Host pressure must be visible in `monag status`, not only in hostguard."""

from __future__ import annotations

from pathlib import Path

from monag.resources import host_pressure


def _proc(tmp_path: Path, *, meminfo: str, pressure: str | None) -> Path:
    proc = tmp_path / 'proc'
    proc.mkdir()
    (proc / 'meminfo').write_text(meminfo, encoding='ascii')
    if pressure is not None:
        directory = proc / 'pressure'
        directory.mkdir()
        (directory / 'memory').write_text(pressure, encoding='ascii')
    return proc


MEMINFO = (
    'MemTotal:       64000000 kB\n'
    'MemAvailable:   38000000 kB\n'
    'SwapTotal:      40000000 kB\n'
    'SwapFree:       4000000 kB\n'
    'CommitLimit:    75000000 kB\n'
    'Committed_AS:   134000000 kB\n'
)


def test_swap_commit_and_pressure_are_reported(tmp_path):
    proc = _proc(
        tmp_path,
        meminfo=MEMINFO,
        pressure='some avg10=25.00 avg60=20.00 avg300=10.00 total=1\nfull avg10=62.31 avg60=30.00 avg300=9.00 total=1\n',
    )
    host = host_pressure(proc)
    assert host['ramPercent'] == 40.62
    assert host['swapPercent'] == 90.0
    assert host['commitPercent'] == 178.67
    assert host['memoryPressureFull'] == 62.31
    assert host['signals'] == ['swap', 'commit', 'pressure']


def test_missing_pressure_file_is_not_invented(tmp_path):
    proc = _proc(tmp_path, meminfo=MEMINFO, pressure=None)
    host = host_pressure(proc)
    assert host['memoryPressureFull'] is None
    assert 'pressure' not in host['signals']


def test_healthy_host_has_no_signals(tmp_path):
    meminfo = (
        'MemTotal:       64000000 kB\n'
        'MemAvailable:   40000000 kB\n'
        'SwapTotal:      40000000 kB\n'
        'SwapFree:       36000000 kB\n'
        'CommitLimit:    75000000 kB\n'
        'Committed_AS:   30000000 kB\n'
    )
    proc = _proc(tmp_path, meminfo=meminfo, pressure='full avg10=0.50 avg60=0.40 avg300=0.30 total=1\n')
    host = host_pressure(proc)
    assert host['swapPercent'] == 10.0
    assert host['commitPercent'] == 40.0
    assert host['signals'] == []


def test_zero_swap_does_not_report_full_swap(tmp_path):
    meminfo = (
        'MemTotal:       64000000 kB\n'
        'MemAvailable:   40000000 kB\n'
        'SwapTotal:      0 kB\n'
        'SwapFree:       0 kB\n'
        'CommitLimit:    64000000 kB\n'
        'Committed_AS:   30000000 kB\n'
    )
    host = host_pressure(_proc(tmp_path, meminfo=meminfo, pressure=None))
    assert host['swapPercent'] == 0.0
    assert 'swap' not in host['signals']
