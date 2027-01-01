"""Release and import controls for the box's work.bundle."""
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest
from box_rig import EXAMPLE, commit, git, linux, sha

pytestmark = linux
SECRET = 'ghp_' + 'a' * 36


@pytest.fixture(name='job')
def job(tmp_path):
    source, out = tmp_path / 'source', tmp_path / 'out'
    source.mkdir()
    out.mkdir()
    git(source, 'init', '-q', '-b', 'work')
    base = commit(source, {'outside': 'base'})
    middle = commit(source, {'src/file': 'first'})
    tip = commit(source, {'src/file': 'second'})
    bundle = out / 'work.bundle'
    git(source, 'bundle', 'create', bundle, 'refs/heads/work', '^' + base)
    config = tmp_path / '.wuwei'
    config.mkdir()
    (config / 'config.toml').write_text('owner_paths = ["always:src/owned"]')
    (config / 'canary').write_text('private-marker')
    return SimpleNamespace(root=tmp_path, source=source, bundle=bundle, base=base, middle=middle, tip=tip,
                           script=EXAMPLE / 'import_bundle.py')


def command(j, *extra):
    return [sys.executable, '-I', j.script, j.bundle, j.source, j.base, sha(j.bundle.read_bytes()),
            '--workspace', j.root, '--allow', 'src/*', '--protect', 'src/private', *extra]


def run(args, expected=None):
    done = subprocess.run(args, check=False, capture_output=True, timeout=15, text=True)
    if expected:
        assert (done.returncode, done.stdout.strip(), done.stderr) == (0, expected, '')
    else:
        assert done.returncode == 1 and not done.stdout
        assert done.stderr.startswith('refused: ') and done.stderr.count('\n') == 1
        assert SECRET not in done.stderr and 'private-marker' not in done.stderr
    return done.stderr


@pytest.mark.parametrize('case', ['scope', 'rename', 'private', 'owned', 'message', 'content', 'filename', 'canary',
                                  'extra', 'wrong ref', 'missing', 'unrelated', 'unchanged', 'corrupt', 'digest',
                                  'symlink', 'hardlink', 'extra file', 'report symlink', 'report hardlink',
                                  'report directory', 'report extra', 'report changed', 'oversize', 'fifo', 'empty', 'merge', 'workspace',
                                  'unreachable', 'duplicate', 'malformed', 'blank', 'fsck', 'large blob', 'nested'])
def test_import(job, case, monkeypatch):
    j, b, s = job, job.bundle, job.source
    monkeypatch.setenv('GIT_DIR', str(s / '.git'))
    monkeypatch.setenv('GIT_CONFIG_COUNT', '99')
    run(command(j), j.tip)
    args = command(j)
    if case in ('scope', 'rename', 'private', 'owned', 'message', 'content', 'filename', 'canary'):
        if case == 'rename':
            git(s, 'mv', 'outside', 'src/moved')
            git(s, 'commit', '-qm', 'move')
        elif case == 'message':
            git(s, 'commit', '--allow-empty', '-qm', SECRET)
        else:
            name = {'scope': 'outside', 'filename': 'src/' + SECRET}.get(case, 'src/' + case)
            commit(s, {name: {'content': SECRET, 'canary': 'private-marker'}.get(case, 'bad')})
        if case == 'message':
            git(s, 'commit', '--allow-empty', '-qm', 'clean')
        else:
            git(s, 'revert', '--no-edit', 'HEAD')
        git(s, 'bundle', 'create', b, 'refs/heads/work', '^' + j.base)
    elif case in ('extra', 'wrong ref', 'missing', 'unrelated', 'unchanged'):
        git(s, 'branch', 'other')
        if case == 'unrelated':
            git(s, 'checkout', '--orphan', 'new')
            commit(s, {'src/file': 'root'})
            git(s, 'branch', '-f', 'work')
        if case == 'unchanged':
            git(s, 'checkout', 'other')
            git(s, 'branch', '-f', 'work', j.base)
        refs = {'extra': ['work', 'other'], 'wrong ref': ['other'], 'missing': ['work', '^' + j.middle]}
        git(s, 'bundle', 'create', b, *refs.get(case, ['work']))
    elif case == 'merge':
        git(s, 'checkout', '-b', 'side', j.base)
        commit(s, {'src/side': 'side'})
        git(s, 'checkout', 'work')
        git(s, 'merge', '-qm', 'join', 'side')
        git(s, 'bundle', 'create', b, 'work', '^' + j.base)
    elif case == 'fsck':
        # The pack checksum is valid. Only strict object inspection catches the missing author.
        raw = git(s, 'cat-file', 'commit', j.tip)
        (j.root / 'commit').write_text('\n'.join(line for line in raw.splitlines() if not line.startswith('author ')))
        bad = git(s, 'hash-object', '--literally', '-t', 'commit', '-w', j.root / 'commit')
        git(s, 'update-ref', 'refs/heads/work', bad)
        git(s, 'bundle', 'create', b, 'work', '^' + j.base)
    elif case == 'large blob':
        with (s / 'src/file').open('wb') as stream:
            stream.truncate(64 * 1024**2 + 1)
        git(s, 'commit', '-qam', 'large')
        git(s, 'bundle', 'create', b, 'work', '^' + j.base)
    elif case == 'nested':
        commit(s, {'src/file': SECRET})
        commit(s, {'src/file': 'second'})
        commit(s, {'src/file': 'final'})
        git(s, 'bundle', 'create', b, 'work', '^' + j.base)
    elif case == 'unreachable':
        git(s, 'branch', 'extra', commit(s, {'src/other': 'extra'}))
        git(s, 'update-ref', 'refs/heads/work', j.tip)
        git(s, 'bundle', 'create', b, 'work', 'extra', '^' + j.base)
        header, pack = b.read_bytes().split(b'\n\n', 1)
        b.write_bytes(b'\n'.join(row for row in header.splitlines() if not row.endswith(b'/extra')) + b'\n\n' + pack)
    elif case == 'duplicate':
        header, pack = b.read_bytes().split(b'\n\n', 1)
        b.write_bytes(header + b'\n' + header.splitlines()[-1] + b'\n\n' + pack)
    elif case == 'workspace':
        (j.root / '.wuwei/config.toml').unlink()
    elif case == 'corrupt':
        b.write_bytes(b.read_bytes()[:-10])
    elif case in ('symlink', 'hardlink', 'fifo'):
        target = b.rename(j.root / 'saved')
        if case == 'fifo':
            os.mkfifo(b)
        else:
            (b.symlink_to if case == 'symlink' else b.hardlink_to)(target)
    elif case.startswith('report '):
        report = b.with_name('report')
        if case == 'report symlink':
            report.symlink_to(s / 'outside')
        elif case == 'report hardlink':
            report.hardlink_to(s / 'outside')
        elif case == 'report directory':
            report.mkdir()
        elif case == 'report changed':
            report.touch()
            git(s, 'bundle', 'create', b, 'work')
        else:
            report.touch()
            (b.parent / 'extra').touch()
    elif case == 'extra file':
        (b.parent / 'extra').touch()
    elif case == 'oversize':
        with b.open('ab') as stream:
            stream.truncate(64 * 1024**2 + 1)
    elif case == 'empty':
        b.write_bytes(b'')
    if case not in ('fifo', 'report changed'):
        args = command(j)
    if case == 'digest':
        args[6] = '0' * 64
    if case in ('blank', 'malformed'):
        args[5] = '' if case == 'blank' else 'HEAD'
    before = git(s, 'show-ref', '--head')
    reason = run(args)
    stage = {'missing': 'bundle', 'fsck': 'fsck', 'unrelated': 'merge-base',
             'oversize': 'invalid bundle file', 'merge': 'linear history', 'unreachable': 'unreachable objects'}
    stage.update(dict.fromkeys(('blank', 'malformed'), 'invalid assignment'))
    stage.update(dict.fromkeys(('extra', 'duplicate', 'wrong ref'), 'expected one work branch'))
    if case in stage:
        assert stage[case] in reason
    assert git(s, 'show-ref', '--head') == before


@pytest.mark.parametrize('name', ['allowed', 'owned', 'new/nested', SECRET, 'remove', '.git', 'ordinary'],
                         ids=['allowed', 'owned', 'nested', 'secret', 'remove', 'dotgit', 'ordinary'])
def test_tree_entry(job, name):
    j, s = job, job.source
    if name == 'ordinary':
        tip = commit(s, {'src/new/file': 'ok'})
    else:
        def tree(rows):
            return subprocess.check_output(['git', '-C', s, 'mktree'], input=rows + '\n', text=True).strip()

        entry = '040000 tree 4b825dc642cb6eb9a060e54bf8d69288fbee4904'
        if name == '.git':
            entry = '100644 blob ' + git(s, 'rev-parse', 'HEAD:src/file')
        for part in reversed(name.split('/')):
            entry = '040000 tree ' + tree(entry + '\t' + part)
        root = tree(git(s, 'ls-tree', j.base) + '\n' + entry + '\tsrc')
        earlier = git(s, 'commit-tree', root, '-p', j.base, '-m', 'first')
        if name == 'remove':
            j.base = earlier
        # Keep one addition so the removal check cannot mask a missed addition.
        final = root if name == 'allowed' else 'HEAD^{tree}'
        tip = git(s, 'commit-tree', final, '-p', earlier, '-m', 'clean')
        git(s, 'update-ref', 'refs/heads/work', tip)
    git(s, 'bundle', 'create', j.bundle, 'work', '^' + j.base)
    before = git(s, 'show-ref', '--head')
    reason = run(command(j), tip if name == 'ordinary' else None)
    if name != 'ordinary':
        assert ('fsck' if name == '.git' else 'empty tree') in reason
    assert git(s, 'show-ref', '--head') == before


@pytest.mark.parametrize('directory', [True, False])
def test_unreadable_canary(job, directory):
    path = job.root / '.wuwei/canary'
    path.unlink()
    run(command(job), job.tip)
    if directory:
        path.mkdir()
    else:
        path.write_bytes(b'\xff')
    run(command(job))
