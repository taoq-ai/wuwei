"""OpenCode seat completion."""
import hashlib
import io
import json


def result(stdout: bytes, digest: str, exit_code: int) -> str:
    """Verify bounded live stdout against the host's final answer before masking."""
    def require(ok):
        if not ok:
            raise ValueError

    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj

    def name(value):
        require(str.strip(value) and value.encode())
        return value

    session = message = None
    messages, parts, calls = set(), set(), set()
    stopped = False
    try:
        require(type(exit_code) is int and exit_code == 0 and isinstance(stdout, bytes))
        for line in io.BytesIO(stdout):
            require(len(line) <= 1024 * 1024 and line.endswith(b'\n'))
            event = json.loads(line.decode(), object_pairs_hook=unique, parse_constant=lambda _: require(False))
            kind, sid = event['type'], event['sessionID']
            require(name(sid) and session in (None, sid) and 'error' not in event)
            session = sid
            if kind == 'background_wait':
                jobs = event['jobs']
                require('part' not in event and all(job['kind'] == 'shell' for job in jobs))
                require(len({name(job['id']) for job in jobs}) == len(jobs) > 0)
                stopped = False
                continue
            part = event['part']
            mid, pid = part['messageID'], part['partID' if kind == 'tool_use' else 'id']
            require(part['sessionID'] == sid and 'error' not in part)
            require(name(pid) and pid not in parts)
            parts.add(pid)
            require(part['type'] == ('tool' if kind == 'tool_use' else kind.replace('_', '-')))
            if kind == 'step_start':
                require(message is None and name(mid) and mid not in messages)
                messages.add(mid)
                message, text, tools, stopped = mid, [], False, False
                continue
            require(message is not None and mid == message)
            if kind in ('text', 'reasoning'):
                chunk = part['text'].encode()
                if kind == 'text':
                    text.append(chunk)
            elif kind == 'tool_use':
                tool, state = part['tool'], part['state']
                require(tool in ('shell', 'read', 'glob', 'grep') and state['status'] == 'completed' and 'error' not in state)
                call = part['id']
                require(name(call) and (mid, call) not in calls)
                calls.add((mid, call))
                state['output'].encode()
                meta = state.get('metadata', {}).get('metadata', {})
                require(type(meta.get('truncated', False)) is bool)
                tools = True
                if tool == 'shell':
                    if meta['status'] == 'running':
                        require(name(meta['shellID']) and meta.get('exit') is None)
                    else:
                        require(meta['status'] == 'completed' and type(meta['exit']) is int and 0 <= meta['exit'] <= 255)
            else:
                require(kind == 'step_finish' and part['reason'] == ('tool-calls' if tools else 'stop'))
                stopped, message = not tools, None
        require(stopped)
        content = b''.join(text)
        answer = content.decode()
        # Waits only report changes in pending jobs, and can print inside the turn they follow.
        # The host digest rules out an earlier stop.
        require(answer.strip() and hashlib.sha256(content).hexdigest() == digest)
        return answer
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ValueError('invalid seat result') from None
