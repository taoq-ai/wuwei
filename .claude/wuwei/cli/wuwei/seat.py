"""OpenCode seat profile and completion."""
import hashlib
import io
import json

from wuwei import agents, verdict

TOOLS = {'Read': 'read', 'Glob': 'glob', 'Grep': 'grep', 'Bash': 'shell'}


def profile(plugin, role):
    """Render the primary and its permissions for the box launcher."""
    builder = role == 'builder'
    if not builder and role not in ('sentinel-' + gate for gate in verdict.GATES):
        raise ValueError('unknown seat role')
    grants = agents.grants(plugin).get(role)
    expected = [*TOOLS, 'Write'] + (['Edit'] if builder else [])
    if not isinstance(grants, list) or len(grants) != len(expected) or not all(tool in grants for tool in expected):
        raise ValueError('unsupported seat grants')

    allow = [(tool, '*') for tool in TOOLS.values()]
    if not builder:
        allow += [('external_directory', '/tmp/work'), ('external_directory', '/tmp/work/*')]
    rules = [{'action': '*', 'resource': '*', 'effect': 'deny'}] + [
        {'action': action, 'resource': resource, 'effect': 'allow'} for action, resource in allow]

    body = agents.charter(plugin, role)

    def replace(start, end, instruction):
        nonlocal body
        first = body.index(start)
        body = body[:first] + instruction + body[body.index(end, first) + len(end):]

    replace('## Report', '\n\n# ', 'Use the supplied plan extract, standards and review data. Write via shell.\n\n# ')
    body = body.replace('`wuwei plan show <id>`', 'the supplied plan extract')
    if builder:
        replace('7. Commit and push', '\n\n', '7. Commit locally after each green step. Never push or publish.\n\n')
        replace('Push the branch,', '\n`_common.md` Report.', 'Report the local head, checks and residual risk.')
    else:
        replace('This is the one verdict path', 'its `Verdict file:` line.', 'Return one final text verdict in this format. Do not write a verdict file.')
    agent = {'mode': 'primary', 'description': role, 'permissions': rules, 'system': body}
    return {'default_agent': role, 'permissions': rules, 'agents': {role: agent}}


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
