"""Check released box output. Optionally repeat the check and publish to a qualified origin."""
import argparse
import hashlib
import os
import re
import resource
import signal
import stat
import subprocess
import sys
import tempfile
from contextlib import suppress
from fnmatch import fnmatchcase
from itertools import islice
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'cli'))
from wuwei import evidence, guards, ws

HOOK = '6e50aa570f6738878c0733016f905b17c7538fbd73198a97a9d7433742453616'
GIT = '/usr/bin/git'
HOST = 'github.com'
WORK = 'refs/heads/work'
ZERO = '0' * 40
EMPTY_TREE = '4b825dc642cb6eb9a060e54bf8d69288fbee4904'
LIMIT = 64 * 1024**2


def need(ok, reason):
    if not ok:
        raise SystemExit('refused: ' + reason)


def oid(value):
    return re.fullmatch('[0-9a-f]{40}', value)


def release(path, digest, copy):
    need(path.name == 'work.bundle' and not path.parent.is_symlink(), 'invalid bundle path')
    report = path.with_name('report')
    entries = set(islice(path.parent.iterdir(), 3))
    need(entries in ({path}, {path, report}), 'expected work.bundle and optional report')
    if report in entries:
        info = report.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'invalid report file')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= LIMIT, 'invalid bundle file')
    with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        data = stream.read(LIMIT + 1)
    need(len(data) == info.st_size and hashlib.sha256(data).hexdigest() == digest, 'release digest mismatch')
    copy.write_bytes(data)


def inspect(git, args, bundle):
    base = args.base
    need((args.workspace / ws.DIR / 'config.toml').is_file(), 'missing workspace config')
    need(oid(base) and args.source.is_dir(), 'invalid assignment')
    git('fetch', '-q', '--no-tags', '--no-recurse-submodules', args.source.resolve(), base + ':refs/remotes/base')
    git('bundle', 'verify', bundle)
    heads = git('bundle', 'list-heads', bundle).decode()
    match = re.fullmatch(r'([a-f0-9]{40}) refs/heads/work\n', heads)
    need(match, 'expected one work branch')
    tip = match[1]
    git('fetch', '-q', '--no-tags', '--no-recurse-submodules', bundle, WORK + ':' + WORK)
    need(git('rev-parse', WORK + '^{commit}').decode().strip() == tip, 'wrong commit')
    need(not git('fsck', '--strict', '--unreachable', '--no-reflogs'), 'unreachable objects')
    git('merge-base', '--is-ancestor', base, tip)
    commits = git('rev-list', '--parents', base + '..' + tip).decode().splitlines()
    need(commits and all(len(row.split()) == 2 for row in commits), 'expected new linear history')
    # leak skips non-files. Only an absent canary is optional.
    with suppress(FileNotFoundError):
        canary = (args.workspace / ws.DIR / 'canary').lstat()
        need(stat.S_ISREG(canary.st_mode), 'invalid canary')

    def scan(data):
        text = data.decode('utf-8', 'replace')
        need(not guards.leak(args.workspace, text), 'secret in work')

    for row in commits:
        commit, parent = row.split()
        scan(git('cat-file', 'commit', commit))
        diff = git('diff-tree', '--no-renames', '--no-ext-diff', '--no-textconv', '-r', '-t', '-z', parent, commit)
        fields = diff.split(b'\0')[:-1]
        for meta, raw in zip(fields[::2], fields[1::2], strict=True):
            old, new, *objects = meta.decode().split()[:4]
            need(EMPTY_TREE not in objects, 'empty tree entry')
            if '040000' in (old[1:], new):
                continue  # The recursive rows cover the children.
            scan(raw)
            path = raw.decode()
            need(any(fnmatchcase(path, p) for p in args.allow), 'outside assignment')
            need(not evidence.owned(args.workspace, [path]) and not any(fnmatchcase(path, p) for p in args.protect),
                 'protected path')
            # Full preimage and postimage include binary content and unchanged context.
            for blob in objects:
                if blob != ZERO:
                    need(int(git('cat-file', '-s', blob)) <= LIMIT, 'oversized blob')
                    scan(git('cat-file', 'blob', blob))
    return tip


def publish(git, args, repo, tip):
    checked, url, dest, old = args.publish
    need(checked == tip and oid(old) and old != tip, 'wrong new or old commit')
    digest = hashlib.sha256(Path(GIT).read_bytes()).hexdigest()
    if args.github:
        name, pin, helper = args.github
        need(re.fullmatch(r'[A-Za-z0-9](?:-?[A-Za-z0-9])*/[A-Za-z0-9_.-]+', name)
             and '..' not in name and not name.endswith('/.'), 'invalid repository')
        need(pin == digest and url == f'https://{HOST}/{name}.git', 'unqualified receiver')
        # Git executes helper strings through a shell. Accept only a literal executable path.
        need(re.fullmatch(r'/[\w./-]+', helper) and Path(helper).is_file()
             and os.access(helper, os.X_OK), 'invalid helper')
    else:
        need(args.qualified_local == [url, digest]
             and not re.search(r'github\.com[:/]', url) and Path(url).is_absolute() and Path(url).is_dir()
             and str(Path(url).resolve()) == url, 'unqualified receiver')
        need(git('-C', url, 'rev-parse', '--is-bare-repository') == b'true\n', 'expected bare receiver')
        need(git('-C', url, 'symbolic-ref', 'HEAD').decode().strip() != dest, 'invalid or default branch')
    need(re.fullmatch(r'refs/heads/[\w./-]+', dest), 'invalid or default branch')
    git('check-ref-format', dest)
    if not args.github:
        git('-C', url, 'symbolic-ref', '-q', dest, status=1)
    if old != ZERO:
        git('merge-base', '--is-ancestor', old, tip)
    hook = HERE / 'hooks/pre-push'
    data = hook.read_bytes()
    need(os.access(hook, os.X_OK) and hashlib.sha256(data).hexdigest() == HOOK, 'check pre-push hook')
    hook = repo / 'mandatory/pre-push'
    hook.parent.mkdir()
    hook.write_bytes(data)
    hook.chmod(0o500)
    need(os.access(hook, os.X_OK), 'hook cannot run here')
    git('config', 'core.hooksPath', hook.parent)
    need(git('rev-parse', '--git-path', 'hooks/pre-push').rstrip(b'\n') == os.fsencode(hook), 'inactive hook')
    update = tip + ':' + dest
    words = ['--porcelain', 'origin', update]
    # Run the door before adding origin so default discovery cannot invoke gh.
    need(not guards.git_push(args.workspace, words, repo, seat=True), 'WUWEI refused push')

    git('config', 'remote.origin.url', url)
    need(git('remote', 'get-url', '--push', '--all', 'origin') == os.fsencode(url) + b'\n', 'wrong push URL')
    if args.github:
        git('config', 'http.followRedirects', 'false')
        # A fresh connection prevents libcurl replaying a POST after a lost reply on a reused socket.
        git('config', 'http.version', 'HTTP/1.1')
        git('config', 'http.extraHeader', 'Connection: close')
        git('config', 'http.proxy', '')
        git('config', 'http.sslVerify', 'true')
        git('config', 'credential.useHttpPath', 'true')
        git('config', f'credential.{url}.helper', helper)
        os.environ.update(GIT_ALLOW_PROTOCOL='https', GIT_TERMINAL_PROMPT='0', HOME=str(repo))
        head = git('ls-remote', '--symref', 'origin', 'HEAD')
        match = re.fullmatch(rb'ref: (refs/heads/[^\s]+)\tHEAD\n[0-9a-f]{40}\tHEAD\n', head)
        need(match and match[1] != dest.encode(), 'unknown or default branch')

    def advertised():
        return git('ls-remote', '--refs', 'origin', dest)

    need(advertised() == (b'' if old == ZERO else f'{old}\t{dest}\n'.encode()), 'destination moved')
    os.environ.update(NEW=tip, DEST=dest, OLD=old, URL=url)
    try:
        result = git('push', *words)
        flag = '*' if old == ZERO else ' '
        need(any(line.startswith(f'{flag}\t{update}\t') for line in result.decode().splitlines())
             and advertised() == f'{tip}\t{dest}\n'.encode(), 'inspect destination before retry')
    except (OSError, subprocess.SubprocessError, SystemExit, ValueError, MemoryError, KeyboardInterrupt):
        raise SystemExit('refused: inspect destination before retry')


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('source', type=Path)
    parser.add_argument('base')
    parser.add_argument('digest')
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--allow', action='append', required=True)
    parser.add_argument('--protect', action='append', default=[])
    parser.add_argument('--publish', action='append', nargs=4, metavar=('CHECKED', 'URL', 'DEST', 'OLD'))
    receivers = parser.add_mutually_exclusive_group()
    receivers.add_argument('--github', action='append', nargs=3, metavar=('OWNER/NAME', 'GIT_SHA256', 'HELPER'))
    receivers.add_argument('--qualified-local', action='append', nargs=2, metavar=('PATH', 'GIT_SHA256'))
    args = parser.parse_args()
    for key in ('publish', 'qualified_local', 'github'):
        if values := getattr(args, key):
            need(len(values) == 1, 'duplicate publication option')
            setattr(args, key, values[0])
    need(bool(args.publish) == bool(args.github or args.qualified_local), 'expected one qualified receiver')
    for key, limit in ((resource.RLIMIT_AS, 8 * LIMIT), (resource.RLIMIT_FSIZE, 4 * LIMIT)):
        soft, hard = resource.getrlimit(key)
        if soft == resource.RLIM_INFINITY or soft > limit:
            resource.setrlimit(key, (limit, hard))

    def expired(*_):
        raise TimeoutError

    for sig in (signal.SIGALRM, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, expired)
    signal.alarm(45)
    scratch = tempfile.gettempdir()
    os.environ.clear()
    os.environ.update(PATH='/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null',
                      GIT_NO_REPLACE_OBJECTS='1', GIT_ALLOW_PROTOCOL='file', LC_ALL='C')
    with tempfile.TemporaryDirectory(dir=scratch) as folder:
        repo = Path(folder) / 'repo'
        repo.mkdir()

        def git(*words, status=0):
            with subprocess.Popen([GIT, *words], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  start_new_session=True) as proc:
                try:
                    data = proc.communicate()[0]
                except BaseException:
                    os.killpg(proc.pid, signal.SIGKILL)
                    raise
                need(proc.returncode == status, 'Git failed at ' + words[0])
                return data

        bundle = Path(folder) / 'work.bundle'
        release(args.bundle, args.digest, bundle)
        git('init', '--bare', '--template=', '-b', 'work')
        tip = inspect(git, args, bundle)
        if args.publish:
            publish(git, args, repo, tip)
        print(tip)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, AttributeError, MemoryError, subprocess.SubprocessError):
        sys.exit('refused: check inputs and resource limits')
