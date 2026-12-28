"""Measure the configured POSIX hook commands, including interpreter startup.

Cold is the first call for an event in a fresh workspace. Warm calls reuse
that workspace. The OS caches remain intact and every call is a new process.
With --baseline-root, alternate rounds against a pinned checkout on the same host.
A second measurement must confirm a slowdown for the same event and phase.

After an accepted slowdown lands on main, update the baseline checkout's
`ref` in the `hook-latency` job in `.github/workflows/tests.yml` to the full
SHA of the main commit that includes it. Run the job to verify the new baseline.
"""

import argparse
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def commands(plugin):
    hooks = json.loads((plugin / 'hooks/hooks.json').read_text(encoding='utf-8'))['hooks']
    return {event: [hook['command'] for group in groups for hook in group['hooks']]
            for event, groups in hooks.items()}


def payloads():
    routes = json.loads((ROOT / 'tests/fixtures/routes.json').read_text(encoding='utf-8'))['routes']
    command = next(route['command'] for route in routes
                   if route['verdict'] == 'pass' and route['command'].startswith('git diff '))
    tool = {'tool_name': 'Bash', 'tool_input': {'command': command}, 'tool_use_id': 'toolu_bench'}
    # Match the hook payload shapes in tests/test_hook.py. This seat has no locally available transcript.
    stop = {'stop_hook_active': False}
    return {
        'SessionStart': {'source': 'startup'},
        'PreToolUse': tool,
        'PostToolUse': {**tool, 'tool_response': {'stdout': 'diff --git a/README.md b/README.md\n',
                                                 'stderr': '', 'interrupted': False}},
        'Stop': stop,
        'SubagentStop': {**stop, 'agent_id': 'bench-agent', 'agent_type': 'wuwei:builder',
                         'last_assistant_message': 'Reviewed the diff and ran the tests.'},
    }


def percentiles(samples):
    return statistics.median(samples), sorted(samples)[math.ceil(.95 * len(samples)) - 1]


def invoke(workspace, event, hooks, payload, env):
    data = json.dumps({**payload, 'hook_event_name': event, 'session_id': 'bench-session',
                       'cwd': str(workspace)})
    start = time.perf_counter()
    for command in hooks:
        result = subprocess.run(command, shell=True, cwd=workspace, env=env, input=data,
                                capture_output=True, text=True, timeout=30, check=True)
        if result.stderr:
            raise RuntimeError(f'{event}: {result.stderr.strip()}')
    return (time.perf_counter() - start) * 1000


def measure(plugin, samples):
    registered, fixtures = commands(plugin), payloads()
    if missing := registered.keys() - fixtures.keys():
        raise ValueError(f'Add benchmark payloads for {", ".join(sorted(missing))}')
    with tempfile.TemporaryDirectory(prefix='wuwei-hook-bench-') as tmp:
        base = Path(tmp)
        stub = base / 'gh'
        stub.write_text('#!/bin/sh\nexit 1\n', encoding='utf-8')
        stub.chmod(0o755)
        env = {**os.environ, 'PATH': f'{base}{os.pathsep}{os.environ["PATH"]}',
               'CLAUDE_PLUGIN_ROOT': str(plugin), 'CLAUDE_CODE_REMOTE': 'false',
               'WUWEI_SYNC': '0', 'WUWEI_PYTHON': sys.executable}
        results = {}
        for event, hooks in registered.items():
            cold, warm = [], []
            for n in range(samples):
                workspace = base / event / str(n)
                state = workspace / '.wuwei'
                state.mkdir(parents=True)
                (state / 'config.toml').write_text('telemetry = true\n', encoding='utf-8')
                cold.append(invoke(workspace, event, hooks, fixtures[event], env))
            for _ in range(samples):
                warm.append(invoke(workspace, event, hooks, fixtures[event], env))
            results[event] = (*percentiles(cold), *percentiles(warm))
        return results


def summarize(rounds):
    return {event: tuple(map(statistics.median, zip(*(run[event] for run in rounds))))
            for event in rounds[0]}


def regressions(current, baseline):
    missing = current.keys() - baseline.keys()
    if missing:
        return {(event, None): f'{event}: no baseline' for event in sorted(missing)}
    failures = {}
    for event, stats in current.items():
        for phase, index in [('cold', 1), ('warm', 3)]:
            previous = baseline[event][index]
            limit = previous * 1.5
            if stats[index] > limit:
                failures[event, phase] = (f'{event} {phase} p95: {stats[index]:.2f} ms > {limit:.2f} ms '
                                          f'(baseline {previous:.2f} ms)')
    return failures


def report(results):
    print('Event Cold-p50-ms Cold-p95-ms Warm-p50-ms Warm-p95-ms', flush=True)
    for event, stats in results.items():
        print(event, *(f'{value:.2f}' for value in stats), flush=True)


def benchmark(roots, args):
    rounds = {root: [] for root in roots}
    for n in range(args.runs):
        for root in roots[::(-1 if n % 2 else 1)]:
            rounds[root].append(measure(root, args.samples))
    current = summarize(rounds[ROOT])
    report(current)
    if args.baseline_root:
        print('\nBaseline (same runner)', flush=True)
        baseline = summarize(rounds[roots[1]])
        report(baseline)
        return regressions(current, baseline)
    return {}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=3, help='independent timing rounds')
    parser.add_argument('--samples', type=int, default=20, help='calls per event, phase and round')
    parser.add_argument('--baseline-root', type=Path, help='pinned baseline checkout')
    args = parser.parse_args(argv)
    if args.runs < 1 or args.samples < 1:
        parser.error('--runs and --samples must be positive')
    roots = [ROOT]
    if args.baseline_root:
        roots.append(args.baseline_root.resolve())
    failures = benchmark(roots, args)
    if failures and all(phase is not None for event, phase in failures):
        print('\nRechecking latency', flush=True)
        second = benchmark(roots, args)
        failures = {key: message for key, message in second.items()
                    if key[1] is None or key in failures}
    for failure in failures.values():
        print(failure, file=sys.stderr)
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
