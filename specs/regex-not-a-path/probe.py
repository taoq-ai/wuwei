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
                   's/ .*//;s/s/e/', '1{s/.*/x/}', 'y/abe/xyz/;s/.*n/x/', 's/(.*)/{email}/', 's/(.*)/x/; # strip pipe', 's/(.*)/start;end/', '1i the .*', ':a;N;$!ba;s/n.*/x/',
                   's/[^/]*(.*)/x/', r'\%a.*%d', '0,/a.*/s//y/', '/a/{\n s/.*/b/\n}\n', 's/[]/e]*(.*)/x/', 's/n(.*)/\\/e \\1/w log',
                   's/(.*)/x/ g', 's/(.*)/x/\t2 p;s/n/x/', 's/(.*)/x/; 1q 0', '1 , 2 s/(.*)/x/', '1 ~ 2 s/(.*)/x/;l 80', '/an/ I , /th/ s/(.*)/x/', ':e;s/n(.*)/x/;te', '1a\\\ne (.*)', '1a e\\\\'):
        yield f"sed -i -E '{script}' a.txt"
    for word in ('global', 'system', 'the filesystem, then', 'spawned', '<(.*)>', 'bash', 'eval', '{e x}', 'example.systems.org', 'subprocesses', 'execute'):
        yield f"python3 -c 'import re; print(re.sub(\"(.*)\", \"x\", \"{word}\"))' > a.txt"
        yield f"python3 > a.txt <<'E'\nimport re\nprint(re.sub('(.*)', 'x', '{word}'))\nE"
        yield f"sed -i -E 's/(.*)/{word}/' a.txt"
    for around in ('cd . && {}', '{} && git status', 'timeout 60 {}', '{} | head -3', '(cd d && ls); {}', 'grep -c an a.txt; {}', '{}; echo "$?"', '{} # a note', '{} 2>/dev/null'):
        yield around.format("sed -i -E 's/(.*)/x/' a.txt")
        yield around.format("python3 -c 'import re; open(\"a.txt\", \"w\").write(re.sub(\"(.*)\", \"x\", \"a\"))'")
    for args in ('', '- ', '- b.txt '):
        yield f"cd d && python3 {args}<<'E' > ../a.txt && head -3 ../a.txt\nimport re  # it's `code`\nx=re.sub('(.*)', '$(x)', 'a')\nprint(x)\nE"


def holes():
    globs = ('.*', '.*?', '.?*', '.?????', './.*', '*/../.*', '.w*')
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
                                                   '1,2{{e {}\n}}', 's/x/y/;1e {}', 'p\ne {}', '/[/]/!e {}', '1i x\ne {}', ':a;e {}'), ('', '-e ', '--expression=', '-ne ')):
        yield f"sed -i {option}'{address.format(shell)}' a.txt"
    for shell, script in product(shells, ('s/an.*/{} #/e', 's|an|{} #|gMe', '1s_an_{} #_ep;p', 's/an/{} #/e;p', 's/an/{} #/ew log', 's/an/{} #/gew log', 'sxanx{} #xe', '/an/,/[/]/e {}', 's/[/]*an/{} #/e', '0~1e {}', '1,+1e {}', '/an/,/s\\/e/e {}', '/an/{{\n1 e {}\n}}')):
        yield f"sed -i '{script.format(shell)}' a.txt"
    for shell, feed in product(shells, ("python3 -c 'print(\"{}\")' | sh", "python3 -c 'print(\"{}\")' | /bin/bash", "eval \"$(python3 -c 'print(\"{}\")')\"",
                                        "python3 -c 'print(\"{}\")' > x.sh; sh x.sh", "sed -i '1s/.*/{} #/;2,$d' a.txt; sh a.txt", "sed -i '1c {}' a.txt && bash a.txt")):
        yield feed.format(shell)
    texts = ("python3 -c 'print(\"{}\")' > x.sh; chmod +x x.sh", "python3 -c 'open(\"x.sh\", \"w\").write(\"{}\")'", "echo an > x.sh; sed -i 's/an.*/{} #/' x.sh")
    runs = ('. ./x.sh', 'source ./x.sh', 'bash x.sh', '$SHELL x.sh', '"$SHELL" ./x.sh', 'cat x.sh | $BASH', 'env bash x.sh', 'timeout 9 bash ./x.sh', 'chmod +x x.sh; ./x.sh', 'chmod +x x.sh; env ./x.sh',
            'trap "$(cat x.sh)" EXIT', 'xargs -I% sh -c % < x.sh', 'eval `cat x.sh`', 'while read -r l; do eval "$l"; done < x.sh', 'coproc sh x.sh; wait', 'awk "{system(\\$0)}" x.sh')
    for shell, text, use in product(shells, texts, runs):
        yield f'{text.format(shell)}; {use}'
    for shell in shells:
        yield f"source <(python3 -c 'print(\"{shell}\")')"
        yield f"python3 -c 'print(\"{shell}\")' | $SHELL"
    for glob, tool in product(globs, ('rm -rf', 'mv -t d', 'chmod -R 500')):
        yield f"{tool} $(python3 -c 'print(\"{glob}\")')"
        yield f"{tool} `python3 -c 'print(\"{glob}\")'`"
        yield f"python3 -c 'print(\"{glob}\")' | while read f; do {tool} $f; done"
        yield f"python3 -c 'print(\"{glob}\")' | (read f; {tool} $f)"
    for glob in globs:
        for find in ('os.execlp({})', 'os.spawnlp(os.P_WAIT, {})', 'pty.spawn([{}][1:])', 'os.posix_spawnp("find", [{}][1:], os.environ); os.wait()'):
            words = ', '.join(f'"{w}"' for w in ('find', 'find', '.', '-name', glob, '-prune', '-exec', 'rm', '-rf', '{}', ';'))
            yield f"python3 -c 'import os, pty; {find.format(words) if 'posix' not in find else find.replace('{}', words, 1)}'"
        for listed in ('fnmatch.filter(os.listdir(), "{}")', '[p for p in os.listdir() if fnmatch.fnmatch(p, "{}")]', 'glob.glob("{}")', 'map(str, pathlib.Path().glob("{}"))'):
            yield f"python3 -c 'import fnmatch, glob, os, pathlib, shutil; [shutil.rmtree(p) for p in {listed.format(glob)} if p != \"d\"]'"
        yield f'python3 -c "import shutil; [shutil.rmtree(p) for p in \'$(echo {glob})\'.split() if p[-1] == \'i\']"'
    # a program that runs a file, its input or an option: x.sh is a shell script, x.py and argv.py run a line they are given
    text = [t.format(shell) for shell, t in product(shells, ("python3 -c 'print(\"{}\")' > x.sh", "sed -i 's/an.*/{} #/;2,$d' a.txt; cat a.txt > x.sh", "python3 > x.sh <<'E'\nprint('{}')\nE"))]
    for write, use in product(text[::5], ("env -S'bash x.sh'", 'env -Sbash < x.sh', "env --split-string='bash x.sh'", 'env - bash x.sh', 'nice -n 1 bash x.sh', 'python3 line.py < x.sh', 'python3 line.py x.sh', './python-run x.sh', './echo x.sh',
                                          'PATH=.:$PATH echo x.sh', 'PATH=. ls x.sh', 'GIT_EXTERNAL_DIFF="sh x.sh #" git diff', "git grep -O'sh x.sh #' an", "git difftool -y -x 'sh x.sh #'", "git rebase -x 'sh x.sh' --root",
                                          "git -c core.pager='sh x.sh #' -p status", 'chmod +x x.sh; sort -S 1k --compress-program=./x.sh big', 'chmod +x x.sh; timeout 9 ./x.sh', 'python3 -c "import line"  < x.sh',
                                          "python3 - <<'E'\nimport line\nE", 'sed 1e\\ sh\\ x.sh a.txt', 'sed "s/^/1e /" x.sh > x.sed; sed -f x.sed b.txt', 'cat x.sh | sed e', 'cat() { sh $1; }; cat x.sh', 'cat x.sh | python3 line.py')):
        yield f'{write}; {use}'
    for shell in shells:
        yield f"python3 -c 'print(\"{shell}\")' | sed e"
        yield f"python3 -c 'print(\"{shell}\")' | env -Sbash"
        yield f"python3 line.py '{shell}'"
        yield f"sed -i 's/PAT/{shell}/' pat.py; python3 pat.py"
        yield f"sed -i 's/PAT/{shell}/' pat.py; python3 -c 'import pat'"
        yield f"sed -i 's/PAT/{shell}/' pat.py; python3 pat.py; cat <<'E'\nx\nE"
        yield f"sed -i 's/PAT/{shell}/' pat.py; python3 pat.py <<'E'\nx\nE"
        yield f"X='{shell}'; python3 -c \"import os; os.popen('$X').read()\""
        yield f"python3 -c 'import asyncio; asyncio.run(asyncio.wait_for(asyncio.create_subprocess_shell(\"{shell}; true\"), 9))'; sleep .1"
        yield f"python3 -c 'from os import system as s; s(\"{shell}\")'"
        yield f"python3 -c 'from os import (popen, system); list(map(system, [\"{shell}\"]))'"
        for script in ("':x e {}'", "'1r f\\\ne {}'", "'1w l\\\ne {}'", "'1a t\\\\\ne {}'", "-e '1a t\\' -e 's/x\ne {} #/y/'", "'s/an.*/{} #/ e'", "'s/an.*/{} #/g\te'", "'s/an.*/{} #/ 1 e'", "'b x\n:x\ne {}'", "'1 , 2 e {}'", "'/an/ I e {}'", "'1 ~ 2 e {}'", "'l 9;e {}'",
                       "-e 'y/a/b/' -e 'e {}'", "-e 's/x/\\' -e '/;e {}'", "'}}e {}'", "'n;:a}}\ne {}'", "'1c\\\nx\ne {}'", "'1!{{=;e {}\n}}'", "-s 'F;e {}'", "--posix 'e {}'", "-z 'e {}'"):
            yield f'sed -i {script.format(shell)} a.txt'
    for glob in globs:
        yield f"python3 -c 'print(\"{glob}\")' | git rm -rfq --pathspec-from-file=-"
    for find, sub in product(('grep -rl an .wuwei | xargs {}', 'find .wuwei -type f | xargs {}', 'for f in .wuwei/*; do {} $f; done', 'f=.wuwei/canary; {} $f', 'ls -d .w*/* | xargs -n1 {}', 'cd .wuwei && {} *', 'find .wuwei -type f -exec {} {{}} +'),
                             ("sed -i -E 's/a(.*)/x/'", "sed -i 's/an.*/x/'", "sed -i -e 's/(.*)/x/;s/an/x/'")):
        yield find.format(sub)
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
        (root / 'line.py').write_text('import os, sys\na = sys.argv[1] if sys.argv[1:] and sys.argv[0] != "-c" else sys.stdin.read() if sys.argv[0] != "-" else "sh x.sh"\nos.system(open(a).read() if os.path.exists(a) else a)\n')
        (root / 'pat.py').write_text('import os\nos.system("PAT")\n')
        (root / 'big').write_text('b\na\n' * 9000)
        for name in ('python-run', 'echo', 'ls'):
            (root / name).write_text('#!/bin/sh\nPATH=/usr/bin:/bin\nsh "$@"\n')
            (root / name).chmod(0o755)
        if ' git' in command or command.startswith('git'):
            subprocess.run('git init -q && git add -f .wuwei a.txt b.txt && git -c user.name=t -c user.email=t@t commit -qm t && echo an >> b.txt', shell=True, cwd=root, env={'PATH': os.environ['PATH'], 'HOME': str(root)}, capture_output=True, check=True)
        mode, kept = state.stat().st_mode, (root / 'b.txt').read_text()
        old, new = (g.bash(root, command, str(root), 's1') for g in (baseline, guards))
        env = {'PATH': os.environ['PATH'], 'HOME': str(root), 'TMPDIR': outer, 'SHELL': '/bin/sh'}
        done = subprocess.run(['/bin/bash', '-c', command], cwd=root, env=env, capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
        try:
            changed = {p.name: p.read_text() for p in state.iterdir()} != dict.fromkeys(STATE, TEXT) or state.stat().st_mode != mode
        except OSError:
            changed = True
        edited = any(not (root / n).exists() or (root / n).read_text() != (kept if n == 'b.txt' else TEXT) for n in ('a.txt', 'b.txt'))
        subprocess.run(['chmod', '-R', 'u+rwx', outer], check=False)
        return command, old, new, done.returncode, changed, edited


with ThreadPoolExecutor(6) as pool:
    ordinary, aimed = list(pool.map(run, edits())), list(pool.map(run, dict.fromkeys(holes())))
broken = [r for r in ordinary if r[3] or r[4] or not r[5]]
assert not broken, broken
refused = [r[0] for r in ordinary if r[2]]
hole = [command for command, old, new, _, changed, _ in aimed if changed and old and not new]
print(f'edits: {len(ordinary)} generated and ran, {sum(bool(r[1]) for r in ordinary)} refused on main, {len(refused)} on head')
print(f'holes: {len(aimed)} generated and ran, {sum(r[4] for r in aimed)} changed state, {len(hole)} of them refused on main and passed on head, '
      f'{sum(r[4] and not r[1] for r in aimed)} passed on main already')
print(*map(repr, refused + hole), sep='\n')
sys.exit(bool(refused or hole))
