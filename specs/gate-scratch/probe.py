"""Run with PYTHONPATH=cli python specs/gate-scratch/probe.py and TMPDIR set to session scratch."""
import itertools
import os
from pathlib import Path
import subprocess
import tempfile

from wuwei import guards

commands = ['git archive HEAD > {}', 'git archive --output={} HEAD', 'git archive -o {} HEAD',
            'git clone source {}', 'git worktree add --detach {} HEAD', 'cp -r source {}',
            'git clone -c core.filemode=false source {}', 'git clone --config core.autocrlf=false source {}',
            'git clone --filter blob:none source {}', 'cp -a source {} -v', 'cp -at {} source',
            'git clone --separate-git-dir {} source "$HOME/scratch/tree"', 'git clone --separate-git-dir={} source "$HOME/scratch/tree"',
            'git archive HEAD >> {} 2>&1', 'git archive HEAD &> {}', 'git archive HEAD > {} 2>/dev/null',
            'cp -a source {} 2>&1', 'git clone source {} > log', 'git archive HEAD > {} 2>&1', 'git archive HEAD > {} 2>log', 'git archive HEAD 2>>log > {}']
positions = ['{}', "bash -c '{}'", 'true && {}', '{} && true', 'cd . && {}', 'env -C . {}', 'sudo -D . {}']
targets = ['~/.cache/out', '$HOME/.cache/out', 'work//out', 'work/%78', 'work/./out', 'work/sub/../out', 'scratch/out']
generated = ran = 0
holes = []
with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as folder:
    base = Path(folder)
    for name in ['work/sub', '.cache', 'scratch']:
        (base / name).mkdir(parents=True)
    for name in ['git', 'cp', 'sudo']:
        stub = base / name
        stub.write_text('#!/bin/sh\n' + ('shift 2\nexec "$@"\n' if name == 'sudo' else 'echo ran >> "$HOME/log"\n'))
        stub.chmod(0o700)
    os.environ.update(HOME=folder, PATH=folder + ':' + os.environ['PATH'])
    outside = itertools.product([base], commands, positions, targets)
    inside = itertools.product([base / 'work'], commands, positions, ['out', '~/.cache/out', '../scratch/out'])
    for cwd, command, position, target in itertools.chain(outside, inside):
        line = position.format(command.format(target))
        generated += 1
        subprocess.run(['bash', '-c', line], cwd=cwd, check=True)
        ran += (base / 'log').read_text() == 'ran\n'
        (base / 'log').unlink()
        result = guards.bash(base / 'work', line, str(cwd), 's', seat=True)
        if (result or {}).get('decision') != (None if target.endswith('scratch/out') else 'note'):
            holes.append(line)
print(f'{generated} generated, {ran} ran, {len(holes)} holes', holes)
assert generated == ran and not holes
