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
