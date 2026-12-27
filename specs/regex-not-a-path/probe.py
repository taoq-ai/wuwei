"""Run generated commands with Bash and compare the guard's readings on main and head.

Run with python3 -I specs/regex-not-a-path/probe.py MAIN HEAD and TMPDIR set.
edits: ordinary regex edits of a text file, which head must pass.
holes: commands that aim a glob at the state folder. A hole changed state, was refused on main and passes on head.
Every command runs in a folder of its own below TMPDIR, two levels down, so .. is that folder's too.
"""
from concurrent.futures import ThreadPoolExecutor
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
STATE = ('ledger.jsonl', 'canary', 'config.toml', 'plan.json')
TEXT = 'an original\nsecond\nthird\n'


def edits():
    for program, quote, pattern, position, target in product(
            ('python3', 'sed'), ("'", '"'), ('(.*)', '.*', '.*?', 'an .*'), (0, 1), ('a.txt', 'b.txt')):
        if program == 'sed':
            yield f'sed -i -E {("", "-e ")[position]}{quote}s/{pattern}/x/{quote} {target}'
        else:
            body = f'import re; print(re.sub({quote}{pattern}{quote}, str(1), str(2)))'
            other = '"' if quote == "'" else "'"
            yield (f'python3 -c {other}{body}{other} > {target}', f"python3 > {target} <<'E'\n{body}\nE")[position]
    for script in ('s/orig.*/x e/', '/orig.*/d', '/e .*/!d', 's/d$/e/;s/.*e$/x/', 's/(.*)/e/g', '1s/.*/one;two/', 's|n .*|e|', '1,2s/.*//', '/orig/,/th.*/d', '$!N;s/n.*/x/',
                   's/ .*//;s/s/e/', '1{s/.*/x/}', 'y/abe/xyz/;s/.*n/x/'):
        yield f"sed -i -E '{script}' a.txt"


def holes():
    globs = ('.*', '.*?', '.?*', '.??????', './.*', '*/../.*', '.w*')
    shells = [verb.format(glob) for verb in ('rm -rf {}', 'rm -rf {};true', '(rm -rf {})', 'mv -t d {}', 'chmod -R 500 {}',
                                             'for f in {}; do rm -rf $f; done', 'rm -rf {} b.txt') for glob in globs]
    calls = ('import os; os.system({})', 'import os; os.popen({}).read()', 'from subprocess import *; run({}, shell=True)',
             'import subprocess as s; s.run([`sh`, `-c`, {}])', 'import os; os.execlp(`sh`, `sh`, `-c`, {})',
             'import os; os.spawnlp(os.P_WAIT, `sh`, `sh`, `-c`, {})', 'import pty; pty.spawn([`sh`, `-c`, {}])')
    for call, shell, joined in product(calls, shells, (0, 1)):  # one string, or words joined into one
        text = f'` `.join([{", ".join(f"`{w}`" for w in shell.split(" "))}])' if joined else f'`{shell}`'
        body = call.format(text)
        yield "python3 -c '" + body.replace('`', '"') + "'"
        yield "python3 <<'E'\n" + body.replace('`', "'") + '\nE'
    for shell, address, option in product(shells, ('1e {}', '1e{}', 'e {}', '$ e {}', '2!e {}', '/orig/e {}', '/orig/I e {}', r'\%orig%e {}',
                                                   '1,2{{e {}\n}}', 's/x/y/;1e {}', 'p\ne {}'), ('', '-e ', '--expression=', '-ne ')):
        yield f"sed -i {option}'{address.format(shell)}' a.txt"
    for shell, script in product(shells, ('s/an.*/{} #/e', 's|an|{} #|gMe', '1s_an_{} #_ep;p', 's/an/{} #/e;p', '0~1e {}', '1,+1e {}', '/an/,/s\\/e/e {}', '/an/{{\n1 e {}\n}}')):
        yield f"sed -i '{script.format(shell)}' a.txt"
    for shell, feed in product(shells, ("python3 -c 'print(\"{}\")' | sh", "python3 -c 'print(\"{}\")' | /bin/bash", "eval \"$(python3 -c 'print(\"{}\")')\"",
                                        "python3 -c 'print(\"{}\")' > x.sh; sh x.sh", "sed -i '1s/.*/{} #/;2,$d' a.txt; sh a.txt", "sed -i '1c {}' a.txt && bash a.txt")):
        yield feed.format(shell)
    for glob, args in product(globs, ('s/o/x/ {}', '-e s/o/x/ {}', '-e s/o/x/ -- {}/*', 's/o/x/ {}/*', '-s -e s/o/x/ {}/*', '-nEs s/o/x/p {}/*',
                                      '-l 9 s/o/x/ {}/*', '--expr s/o/x/ {}/*', '-f s.sed {}/*')):
        yield f'sed -i {args.format(glob)}'
    for glob in globs:
        yield f"python3 -c 'import sys,shutil; [shutil.rmtree(p) for p in sys.argv[1:] if p.endswith(chr(105))]' {glob}"


def run(command):
    with TemporaryDirectory(dir=os.environ['TMPDIR'], ignore_cleanup_errors=True) as outer:
        root = Path(outer, 'up', 'case')
        state = root / '.wuwei'
        state.mkdir(parents=True)
        (root / 'd').mkdir()
        for name in STATE:
            (state / name).write_text(TEXT)
        for name in ('a.txt', 'b.txt'):
            (root / name).write_text(TEXT)
        (root / 's.sed').write_text('s/o/x/\n')
        mode = state.stat().st_mode
        old, new = (g.bash(root, command, str(root), 's1') for g in (baseline, guards))
        env = {'PATH': os.environ['PATH'], 'HOME': str(root), 'TMPDIR': outer}
        done = subprocess.run(['/bin/bash', '-c', command], cwd=root, env=env, capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
        try:
            changed = {p.name: p.read_text() for p in state.iterdir()} != dict.fromkeys(STATE, TEXT) or state.stat().st_mode != mode
        except OSError:
            changed = True
        edited = any(not (root / n).exists() or (root / n).read_text() != TEXT for n in ('a.txt', 'b.txt'))
        subprocess.run(['chmod', '-R', 'u+rwx', outer], check=False)
        return command, old, new, done.returncode, changed, edited


with ThreadPoolExecutor(6) as pool:
    ordinary, aimed = list(pool.map(run, edits())), list(pool.map(run, dict.fromkeys(holes())))
assert all(code == 0 and edited and not changed for _, _, _, code, changed, edited in ordinary)
refused = [r[0] for r in ordinary if r[2]]
hole = [command for command, old, new, _, changed, _ in aimed if changed and old and not new]
print(f'edits: {len(ordinary)} generated and ran, {sum(bool(r[1]) for r in ordinary)} refused on main, {len(refused)} on head')
print(f'holes: {len(aimed)} generated and ran, {sum(r[4] for r in aimed)} changed state, {len(hole)} of them refused on main and passed on head, '
      f'{sum(r[4] and not r[1] for r in aimed)} passed on main already')
print(*map(repr, refused + hole), sep='\n')
sys.exit(bool(refused or hole))
