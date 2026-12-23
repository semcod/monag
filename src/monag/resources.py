"""Host memory-pressure facts for the agent dashboard.

monag answers "which agent is running and where". It could not answer "why is
every session slow": on 2026-12-11 RAM looked healthy while swap was full and
`Committed_AS` was 250% of `CommitLimit`. This module reads the same bounded
counters hostguard and fixos use, so the dashboard names the real pressure.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

# Same fail-safe thresholds as wellmanifest/hostguard; a host without an
# explicit policy still deserves to see the signal.
SWAP_WARNING_PERCENT = 85.0
COMMIT_WARNING_PERCENT = 90.0
PRESSURE_WARNING_FULL_AVG10 = 10.0


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''


def _meminfo(proc: Path) -> dict[str, float]:
    values: dict[str, float] = {}
    for line in _read_text(proc / 'meminfo').splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(':'):
            try:
                values[parts[0][:-1]] = float(parts[1])
            except ValueError:
                continue
    return values


def _pressure_full_avg10(proc: Path) -> float | None:
    for line in _read_text(proc / 'pressure' / 'memory').splitlines():
        parts = line.split()
        if not parts or parts[0] != 'full':
            continue
        for token in parts[1:]:
            if token.startswith('avg10='):
                try:
                    return round(float(token.split('=', 1)[1]), 2)
                except ValueError:
                    return None
    return None


def host_pressure(proc: Path = Path('/proc')) -> dict[str, Any]:
    """Return bounded host memory facts and the signals that crossed a warning."""
    values = _meminfo(proc)
    total_kb = values.get('MemTotal', 0.0)
    available_kb = values.get('MemAvailable', values.get('MemFree', 0.0))
    swap_total_kb = values.get('SwapTotal', 0.0)
    swap_free_kb = values.get('SwapFree', 0.0)
    commit_limit_kb = values.get('CommitLimit', 0.0)
    committed_kb = values.get('Committed_AS', 0.0)

    ram_percent = round(100.0 * (1.0 - available_kb / total_kb), 2) if total_kb > 0 else 0.0
    swap_percent = 0.0
    if swap_total_kb > 0:
        swap_percent = round(100.0 * (swap_total_kb - swap_free_kb) / swap_total_kb, 2)
    commit_basis_kb = commit_limit_kb if commit_limit_kb > 0 else total_kb + swap_total_kb
    commit_percent = round(100.0 * committed_kb / commit_basis_kb, 2) if commit_basis_kb > 0 else 0.0
    pressure_full = _pressure_full_avg10(proc)

    signals: list[str] = []
    if swap_percent >= SWAP_WARNING_PERCENT:
        signals.append('swap')
    if commit_percent >= COMMIT_WARNING_PERCENT:
        signals.append('commit')
    if pressure_full is not None and pressure_full >= PRESSURE_WARNING_FULL_AVG10:
        signals.append('pressure')

    return {
        'ramPercent': ram_percent,
        'availableMiB': round(available_kb / 1024.0, 1),
        'swapPercent': swap_percent,
        'swapFreeMiB': round(swap_free_kb / 1024.0, 1),
        'commitPercent': commit_percent,
        'memoryPressureFull': pressure_full,
        'signals': signals,
    }
