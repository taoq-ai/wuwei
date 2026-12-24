import functools, json, os, re, subprocess, sys
def save(fd, status, text, size=50000):  # 8192 bytes escaped as six ASCII bytes each plus the envelope
    old, data = os.pread(fd, size, 0), json.dumps(dict(wuwei=True, status=status, result=dict(rawOutput=text))).encode().ljust(size)
    if (n := os.pwrite(fd, data, 0)) != len(data):
        os.pwrite(fd, old[:n], 0)
        raise OSError('short job write')
if __name__ == '__main__':
    try:
        with subprocess.Popen(['codex', 'exec', '-'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
            tail = functools.reduce(lambda end, block: (end + block)[-8193:], iter(functools.partial(child.stdout.read, 8192), b''), b'')
        status, text = 'failed' if child.returncode else 'completed', (re.sub(rb'^\S*', b'', tail)[-8192:] if len(tail) > 8192 else tail).decode(errors='replace').strip() or f'codex exited {child.returncode}'
    except Exception as exc:
        status, text = 'failed', str(exc)
    save(1, status, text)
