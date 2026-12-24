import collections, contextlib, functools, itertools, json, os, re, signal, subprocess, threading
def encode(status, text):
    return json.dumps(dict(wuwei=True, status=status, result=dict(rawOutput=text))).encode().ljust(50000)
def save(fd, status, text):
    old = os.pread(fd, len(data := encode(status, text)), 0)
    if (n := os.pwrite(fd, data, 0)) != len(data):
        os.pwrite(fd, old[:n], 0)
        raise OSError('short job write')
if __name__ == '__main__':
    try:
        child = subprocess.Popen(['codex', 'exec', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        out, err = collections.deque(maxlen=8193), collections.deque(maxlen=8193)
        readers = [threading.Thread(daemon=True, target=buf.extend, args=(itertools.chain.from_iterable(iter(functools.partial(pipe.read, 8192), b'')),)) for pipe, buf in ((child.stdout, out), (child.stderr, err))]
        for reader in readers:
            reader.start()
        code = child.wait()
        for reader in readers:
            reader.join(1)
        tail = bytes(err if code and err else out)
        status, text = 'failed' if code else 'completed', (re.sub(rb'^\S*', b'', tail)[-8192:] if len(tail) > 8192 else tail).decode(errors='replace').strip() or (f'codex exited {code}' if code else '')
    except Exception as exc:
        with contextlib.ExitStack() as cleanup:
            cleanup.callback(os.killpg, os.getpid(), signal.SIGKILL)
            save(1, 'failed', str(exc))
    save(1, status, text)
