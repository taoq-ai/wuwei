"""OpenCode seat profile, completion and planner publication."""
import hashlib
import io
import json
import os
import re
import secrets
import stat
import sys
from pathlib import Path

from wuwei import agents, board, gh, guards, hook, plan, verdict, ws
from wuwei.ws import require

ROLES = ('builder', *('sentinel-' + gate for gate in verdict.GATES))
TOOLS = {'Read': 'read', 'Glob': 'glob', 'Grep': 'grep', 'Bash': 'shell'}


def profile(plugin, role):
    """Render the primary and its permissions for the box launcher."""
    builder = role == 'builder'
    require(role in ROLES, 'unknown seat role')
    grants = agents.grants(plugin).get(role)
    expected = [*TOOLS, 'Write'] + (['Edit'] if builder else [])
    require(isinstance(grants, list) and len(grants) == len(expected) and all(tool in grants for tool in expected), 'unsupported seat grants')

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
            event = json.loads(line.decode(), object_pairs_hook=lambda pairs: ws.unique(pairs), parse_constant=lambda _: require(False))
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


def paths(item, role, head):
    stem = f'{ws.DIR}/verdicts/{item}/{role.removeprefix("sentinel-")}-{head[:7]}'
    for n in range(1, 999):
        yield stem + (f'-{n}' if n > 1 else '') + '.md'


def publish(root, admitted, text):
    """Return one masked problem or None after attesting the admitted job."""
    try:
        role, item, rel = admitted['role'], admitted['item'], admitted['path']
        gate = role.removeprefix('sentinel-')
        if role != 'sentinel-' + gate or gate not in verdict.GATES or not admitted['agent']:
            return 'expected a primary gate job'
        if not re.fullmatch(r'[\w.-]+', item) or item in ('.', '..') or not admitted['acceptance']:
            return 'invalid item or missing acceptance'
        headers = re.findall(r'^(Verdict|Gate|Item|PR|Head|Confidence|Breaking|Trust|Supersedes):', text, re.MULTILINE)
        if again := next((h for h in headers if headers.count(h) > 1), None):
            return f'duplicate {again}: line'
        if re.search(r'^[ \t]*Verdict file:', text, re.MULTILINE | re.IGNORECASE):
            return 'verdict file directive'
        if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]|\r(?!\n)', text):
            return 'control character in verdict'  # evidence prints header values to a terminal
        canary = ws.canary(root)
        if guards.mask(text, canary) != text:
            return 'unmasked verdict'
        body = text.encode()

        def save(parsed, probes):
            if any(parsed[k] != admitted[k] for k in ('repo', 'pr', 'head')):
                return 'repository, PR or head differs from admission'
            if hook.missing_quotes(root, item, probes, admitted['acceptance']):
                return 'missing acceptance quote under Probes'
            prior = set()
            for path in paths(item, role, admitted['head']):
                if rel == path:
                    break
                prior.add(Path(path).name)
            else:
                return 'unexpected verdict path'
            if any(r['data'].get('path') == rel for r in ws.rows(root, 'attest')):
                return 'path already attested'
            ws.publish(root, Path(root) / rel, body, prior)

        problem = hook._finish(root, {'agent_id': admitted['agent']}, role, item, 'opencode', rel, body, lambda: 'a fresh job', save, canary=canary)
        if problem:
            return ' '.join(guards.mask(problem, canary).splitlines()[:2])[:300]
    except FileExistsError:
        return 'verdict path already occupied'
    except OSError:
        return 'cannot safely write or read back verdict'
    except (KeyError, TypeError, ValueError, AttributeError):
        return 'verdict target, acceptance or path differs from admission'


def read_brief(root, name):
    require(sys.platform == 'linux' and re.fullmatch(r'[\w-]+', name, re.ASCII), 'invalid brief ID')
    with ws._parent(root, root / ws.DIR / 'briefs' / name, exclusive=True) as folder, os.fdopen(
            os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=folder), 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o077 and info.st_nlink == 1, 'expected a private brief')
        return stream.read()


def target(root, repo, role, item, ref, head):
    if role == 'builder':
        default = gh.default_branch(repo)
        require(default != 'null' and re.fullmatch(r'[\w./-]+', default) and ref != default, 'invalid or default destination')
        require(ref == item.lower(), 'wrong builder branch')
        refs = gh.run(['api', f'repos/{repo}/git/matching-refs/heads/{ref}'])
        require(isinstance(refs, list), 'unreadable target')
        tips = [r['object']['sha'] for r in refs if r['ref'] == 'refs/heads/' + ref]
        base = tips[0] if tips else gh.run(['api', f'repos/{repo}/git/ref/heads/{default}'])['object']['sha']
        require(len(tips) <= 1 and base == head, 'wrong builder head')
        return {'base': base, 'tip': base if tips else None, 'pr': None}
    prs = [p for p in gh.open_prs(repo) if p['headRefName'] == ref and item.lower() in board.names(root, p, repo)]
    require(len(prs) == 1, 'expected one item pull request on this branch')
    pr = prs[0]
    require(pr['state'] == 'OPEN' and type(pr['number']) is int and pr['number'] > 0, 'unreadable target pull request')
    require(pr['headRefOid'] == head and re.fullmatch('[a-f0-9]{40}', pr['baseRefOid']), 'wrong pull request head or base')
    base = gh.compare(repo, pr['baseRefOid'], head)['merge_base_commit']['sha']
    require(re.fullmatch('[a-f0-9]{40}', base), 'unreadable target base')
    return {'base': base, 'tip': head, 'pr': pr['number']}


def admit(root, stamp, role, item, repo, ref, head, model, effort, brief):
    require(root == Path.cwd(), 'start at the workspace root')
    box = Path(os.getenv('WUWEI_BOX', ''))
    require(box.is_absolute() and (box / 'qualified.json').is_file(), 'seat box is not set up')
    body = read_brief(root, brief)
    require(hashlib.sha256(body).hexdigest() == stamp.get('brief'), 'seat brief changed')
    text = body.decode()
    lines = [line.strip() for line in text.splitlines()]
    require(role in ROLES and [s for s in lines if s.startswith('Role:')] == ['Role: ' + role], 'wrong seat role')
    require(re.fullmatch(r'[\w.-]+', item) and item not in ('.', '..') and [s for s in lines if s.startswith('Item:')] == ['Item: ' + item], 'wrong brief item')

    def check():
        if problem := hook.launch_problem(root, {}, {'subagent_type': role, 'prompt': text}):
            raise ValueError(problem['reason'])

    check()
    assigned = plan.find(root, item, strict=True)
    require(assigned and assigned['id'] == item and assigned.get('status') == 'open', 'expected an open plan item')
    require(repo == assigned.get('repo') and repo in ws.config(root)['repos'] and re.fullmatch(r'[\w.-]+/[\w.-]+', repo), 'wrong item repository')
    require(re.fullmatch('[a-f0-9]{40}', head), 'expected a full head')
    try:
        resolved = target(root, repo, role, item, ref, head)
    except (gh.GhError, KeyError, TypeError, AttributeError):
        raise ValueError('unreadable GitHub target') from None
    with plan.lock(root) as rows:
        require(assigned in rows, 'plan item changed')
        require(repo in ws.config(root)['repos'], 'repository not allowed')
        check()
        if role != 'builder':
            require(plan.acceptance(assigned), 'missing gate acceptance')
            resolved['path'] = next((p for p in paths(item, role, head) if not os.path.lexists(root / p)), None)
            require(resolved['path'], 'no free verdict path')
        data = dict(workspace=str(root), call=stamp['id'], argv=stamp['argv'], brief=stamp['brief'], agent=secrets.token_hex(16),
                    deadline=ws.now().timestamp() + board.STALE_HOURS * 3600, role=role, item=item, repo=repo, ref=ref, head=head, model=model,
                    effort=effort, acceptance=plan.acceptance(assigned), plan=ws._digest(assigned), **resolved)
        raw = json.dumps([ws.caller(), data], ensure_ascii=False)
        require(guards.mask(raw, ws.canary(root)) == raw, 'secret in admission')
        return ws.record(root, 'seat.admitted', data), body
