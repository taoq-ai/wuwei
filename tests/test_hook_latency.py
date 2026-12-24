"""Contract checks for the hook latency benchmark."""

import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import hook_latency


@pytest.mark.skipif(os.name == 'nt', reason='the benchmark measures the POSIX hook launcher')
def test_benchmark_measures_every_configured_hook(capsys):
    assert hook_latency.main(['--runs', '1', '--samples', '1']) == 0
    lines = capsys.readouterr().out.splitlines()
    assert set(line.split()[0] for line in lines[1:]) == set(hook_latency.commands(hook_latency.ROOT))
    assert all(len(line.split()) == 5 for line in lines[1:])


def test_p95_regression_uses_a_strict_fifty_percent_threshold_for_both_phases():
    baseline = {'Stop': (5, 10, 5, 20)}
    assert hook_latency.regressions({'Stop': (99, 15, 99, 30)}, baseline) == []
    assert hook_latency.regressions({'Stop': (5, 16, 5, 31)}, baseline) == [
        'Stop cold p95: 16.00 ms > 15.00 ms (baseline 10.00 ms)',
        'Stop warm p95: 31.00 ms > 30.00 ms (baseline 20.00 ms)',
    ]


def test_percentiles_use_nearest_rank_for_p95():
    assert hook_latency.percentiles(range(1, 21)) == (10.5, 19)


def test_baseline_comparison_returns_failure_only_for_a_regression(monkeypatch, tmp_path):
    baseline = {'Stop': (5, 10, 5, 20)}
    timings = {
        tmp_path.resolve(): baseline,
        hook_latency.ROOT: {'Stop': (8, 16, 16, 32)},
    }
    monkeypatch.setattr(hook_latency, 'measure', lambda root, samples: timings[root])
    args = ['--runs', '1', '--samples', '1', '--baseline-root', str(tmp_path)]

    assert hook_latency.main(args) == 1
    timings[hook_latency.ROOT] = baseline
    assert hook_latency.main(args) == 0


def test_missing_payload_names_the_uncovered_event(monkeypatch):
    monkeypatch.setattr(hook_latency, 'commands', lambda root: {'NewEvent': []})

    with pytest.raises(ValueError, match='^Add benchmark payloads for NewEvent$'):
        hook_latency.measure(hook_latency.ROOT, 1)


def test_session_end_uses_stop_budget_until_baseline_has_both():
    base = {'Stop': (5, 10, 5, 20)}
    assert hook_latency.regressions({'SessionEnd': (5, 10, 5, 20)}, base) == []
    assert hook_latency.regressions({'SessionEnd': (5, 16, 5, 20)}, base) == [
        'SessionEnd cold p95: 16.00 ms > 15.00 ms (baseline 10.00 ms)']
    assert hook_latency.regressions({'NewEvent': (5, 10, 5, 20)}, base) == ['NewEvent: no baseline']
