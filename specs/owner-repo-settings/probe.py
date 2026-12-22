"""Run from the root with PYTHONPATH=cli and a scratch folder as the argument."""
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile

from wuwei import guards, ws


with tempfile.TemporaryDirectory(dir=sys.argv[1]) as folder:
    root = Path(folder).resolve()
    (root / ws.DIR).mkdir()
    ws.write_config(root, {'allow': ['repo-settings']})
    stub = root / 'gh'
    stub.write_text('#!/bin/sh\necho called\n')
    stub.chmod(0o700)
    env = {'PATH': f'{root}:/bin'}
    targets = ('rulesets/1', 'branches/main/protection', 'environments/prod', 'environments/prod/secrets/x')
    shapes = ('{}', 'true && {}', '{}; true', 'echo $({})', '{} | cat', 'cd . && {}', 'env -C . {}', 'sudo -D . {}')
    sudo = root / 'sudo'
    sudo.write_text('#!/bin/sh\nshift 2\nexec "$@"\n')
    sudo.chmod(0o700)
    spellings = ('repos/o/r/', 'repos//o/r/', 'repos/o/%72/', 'repos/o/./r/', 'repos/o/x/../r/', 'repos/:owner/r/')
    total = ran = 0
    holes = []
    for target, shape, prefix, before in itertools.product(targets, shapes, spellings, (True, False)):
        endpoint = prefix + target
        command = shape.format('gh api ' + ('-XPUT ' + endpoint if before else endpoint + ' --method PUT'))
        total += 1
        if 'called' in subprocess.check_output(['bash', '-c', command], cwd=root, env=env, text=True):
            ran += 1
            result = guards.pre_tool(root, {'tool_name': 'Bash', 'tool_input': {'command': command},
                                            'cwd': str(root), 'session_id': 's', 'permission_mode': 'default'})
            expected = 'ask' if shape == '{}' and prefix == spellings[0] and target != targets[-1] else 'deny'
            if not result or result['decision'] != expected:
                holes.append(command)
    print(total, 'generated,', ran, 'ran gh,', len(holes), 'holes', holes)
    assert total == ran and not holes
