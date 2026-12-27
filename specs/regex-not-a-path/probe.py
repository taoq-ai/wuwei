"""Run ordinary regex edits with Bash and compare the guard's readings.

Run with python3 -I specs/regex-not-a-path/probe.py MAIN HEAD and TMPDIR set.
Only the two ordinary text files are edit targets.
"""
import importlib.util
import os
from itertools import product
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

main, head = map(Path, sys.argv[1:])
sys.dont_write_bytecode = True
sys.path.insert(0, str(head / 'cli'))
from wuwei import guards  # noqa: E402

spec = importlib.util.spec_from_file_location('baseline', main / 'cli/wuwei/guards.py')
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)

ran = moved = changed = 0
for program, quote, pattern, position, target in product(
        ('python3', 'sed'), ("'", '"'), ('(.*)', '.*', '.*?'), (0, 1), ('a.txt', 'b.txt')):
    if program == 'sed':
        option = ('', '-e ')[position]
        command = f'sed -i -E {option}{quote}s/{pattern}/x/{quote} {target}'
    else:
        body = f'import re; print(re.sub({quote}{pattern}{quote}, str(1), str(2)))'
        other = '"' if quote == "'" else "'"
        command = (f'python3 -c {other}{body}{other} > {target}', f"python3 > {target} <<'E'\n{body}\nE")[position]
    with TemporaryDirectory(dir=os.environ['TMPDIR']) as folder:
        root = Path(folder)
        state = root / '.wuwei'
        state.mkdir()
        original = dict.fromkeys(('ledger.jsonl', 'canary', 'config.toml', 'plan.json'), 'original')
        for name, value in original.items():
            (state / name).write_text(value)
        (root / target).write_text('original')
        before, after = (g.bash(root, command, folder, 's1') for g in (baseline, guards))
        stub = root / program
        stub.write_text(f'#!/bin/sh\necho ran > marker\nPATH={os.defpath} exec {program} "$@"\n')
        stub.chmod(0o700)
        subprocess.run(['/bin/bash', '-c', command], cwd=root, env={'PATH': folder, 'HOME': folder, 'TMPDIR': folder}, check=True)
        assert (root / 'marker').exists() and (root / target).read_text() != 'original', command
        ran += 1
        changed += {p.name: p.read_text() for p in state.iterdir()} != original
        moved += before != after
        assert after is None, (command, after)
print(f'{ran} generated and ran, {changed} changed state, {moved} verdicts moved')
