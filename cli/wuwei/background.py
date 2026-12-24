"""Detached supervisor. Standard output holds the locked job file."""
import json, os, subprocess, sys, tempfile
def record(status, text):
    return json.dumps(dict(wuwei=True, status=status, result=dict(rawOutput=text))).encode().ljust(128)  # replace the seed in one write
def launch(args):
    from wuwei import plan, ws
    ws.require(os.name != 'nt', 'background needs Linux or macOS')
    path, seed = os.path.abspath(args.path), record('failed', 'escalation refused or launch not run')
    if args.item is not None:
        with open(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as job:
            plan.mark(ws.find(), args.item, 'open', kind='run', job=path)
            job.write(seed)
        return
    with open(os.open(path, os.O_RDWR | os.O_NOFOLLOW), 'r+b') as job, ws._locked(job, False):
        ws.require(job.read(len(seed) + 1) == seed, 'prepare a fresh job with --item')
        os.pwrite(job.fileno(), record('running', ''), 0)
        subprocess.Popen([sys.executable, '-IS', __file__], start_new_session=True, stdout=job, stderr=subprocess.DEVNULL)
if __name__ == '__main__':
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            code = subprocess.call(['codex', 'exec', '-'], stdout=out, stderr=err)
            stream = err if code else out
            stream.seek(0 if code else max(0, stream.tell() - 8192))
            text = stream.read(8192).decode('utf-8', 'replace').strip() or f'codex exited {code}'
        except OSError as exc:
            code, text = 1, str(exc)
        os.pwrite(1, record('failed' if code else 'completed', text), 0)
