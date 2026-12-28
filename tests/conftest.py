import datetime
import io
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'cli'))

from wuwei import gh, ws  # noqa: E402

HEAD = 'a' * 40
# The bash a test runs: Git Bash on Windows, as Claude Code runs it there, never the WSL bash.exe Windows finds first
BASH = str(Path(shutil.which('git') or '.').parents[1] / 'bin' / 'bash.exe') if os.name == 'nt' else 'bash'
OLD = 'b' * 40


def stdin(payload):
    """What the hook reads: the payload as bytes."""
    return io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode()))


def footer(item='I-1'):
    """The WUWEI footer that links a PR body to its plan item."""
    return f'<sub>[WUWEI 4.2.2](https://taoq-ai.github.io/wuwei/) \u00b7 Item `{item}` \u00b7 change \u00b7 Goal G-1 \u00b7 Tier standard</sub>'


@pytest.fixture(autouse=True)
def projects(monkeypatch, tmp_path_factory):
    """The harness's projects folder for every test, never the real ~/.claude/projects."""
    path = tmp_path_factory.mktemp('claude') / 'projects'
    monkeypatch.setattr(ws, 'PROJECTS', path)
    monkeypatch.setattr(ws, 'SESSIONS', tmp_path_factory.mktemp('sessions'))
    return path


@pytest.fixture(scope='session')
def stub(tmp_path_factory):
    """One folder for the run: a gh that exits 1, and an empty gh config folder."""
    stub = tmp_path_factory.mktemp('stub')
    (stub / 'gh').write_text('#!/bin/sh\n# wuwei-test-stub\necho "gh is offline in tests" >&2\nexit 1\n')
    (stub / 'gh').chmod(0o755)
    (stub / 'gh.cmd').write_bytes(b'@echo off\r\nrem wuwei-test-stub\r\necho gh is offline in tests 1>&2\r\nexit /b 1\r\n')
    (stub / 'config').mkdir()
    return stub


@pytest.fixture(autouse=True)
def offline(monkeypatch, stub):
    """The stub gh first on PATH for every test (on Windows, no gh.exe at all), and no gh credentials, so even a gh found past the stub (a login
    shell that rewrites PATH) has no token: in-process gh.run and hook subprocesses reach no network."""
    rest = [p for p in os.environ.get('PATH', '').split(os.pathsep) if os.name != 'nt' or not os.path.isfile(os.path.join(p, 'gh.exe'))]
    monkeypatch.setenv('PATH', os.pathsep.join([str(stub), *rest]))  # Windows runs gh.exe, never the stub: no gh.exe stays on PATH
    monkeypatch.delenv('WUWEI_LANE', raising=False)
    for marker in ('CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID', 'OPENCODE'):
        monkeypatch.delenv(marker, raising=False)
    monkeypatch.delenv('GH_TOKEN', raising=False)
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)
    monkeypatch.setenv('GH_CONFIG_DIR', str(stub / 'config'))
    for name in ('WUWEI_OWNER', 'WUWEI_ANSWERER_PLAN', 'WUWEI_ANSWERER_SCOPE', 'WUWEI_ANSWERER_GOAL', 'WUWEI_BOT_LOGIN'):  # owner logins read from the host (gh-ask-in)
        monkeypatch.delenv(name, raising=False)


ASKED = iter(range(1, 10 ** 6))  # one tool_use id per answer


def answered(root, questions, answers, session='s1', data=None):
    """A PostToolUse payload for an owner answer whose session transcript under ws.PROJECTS shows the question and the
    answer in the rows Claude Code writes (tests/fixtures/transcripts/ask-flow.jsonl holds a real pair)."""
    tid, path = f'toolu_{next(ASKED)}', ws.PROJECTS / '-repo' / f'{session}-answer.jsonl'  # rewritten per answer: no probe reads a growing file
    data = data or {'questions': [{'question': q} for q in questions]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': tid, 'name': 'AskUserQuestion',
                                                                             'input': data}]}}) + '\n' + json.dumps({
        'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': tid, 'content': 'ok'}]},
        'toolUseResult': {**data, 'answers': answers}}) + '\n', encoding='utf-8')
    return {'session_id': session, 'tool_name': 'AskUserQuestion', 'cwd': str(root), 'transcript_path': str(path),
            'tool_use_id': tid, 'tool_input': data, 'tool_response': {**data, 'answers': answers}}


def launched(payload):
    """A SubagentStop payload for a seat the harness launched: its meta file and the Agent tool_use in the session
    transcript under ws.PROJECTS, laid out as tests/fixtures/transcripts holds a real launch. A seat transcript the
    payload names is hard-linked beside the meta file; else, unless the payload names none (None), the seat transcript
    holds the payload's message, as the harness writes it."""
    session, agent = payload.get('session_id') or 's1', payload['agent_id']
    seats, use = ws.PROJECTS / '-repo' / session / 'subagents', f'toolu_launch_{agent}'
    seats.mkdir(parents=True, exist_ok=True)
    (seats / f'agent-{agent}.meta.json').write_text(json.dumps({'agentType': payload.get('agent_type'), 'toolUseId': use}))
    with (seats.parent.parent / f'{session}.jsonl').open('a', encoding='utf-8') as out:
        out.write(json.dumps({'type': 'assistant', 'isSidechain': False, 'message': {'content': [{'type': 'tool_use', 'id': use, 'name': 'Agent',
                                                                           'input': {'subagent_type': payload.get('agent_type')}}]}}) + '\n')
    seat = seats / f'agent-{agent}.jsonl'
    if (given := payload.get('agent_transcript_path')) and Path(given).is_file():
        seat.unlink(missing_ok=True)
        os.link(Path(given).resolve(), seat)  # the seat may still be writing it; a symlink out of the folder is no transcript
    elif payload.get('agent_transcript_path', '') is not None and isinstance(said := payload.get('last_assistant_message'), str) \
            and said.strip():
        seat.write_text(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': said}]}}) + '\n')
    return {**payload, 'transcript_path': str(seats.parent.parent / f'{session}.jsonl'),
            'agent_transcript_path': str(seats / f'agent-{agent}.jsonl')}


@pytest.fixture
def root(tmp_path):
    (tmp_path / ws.DIR).mkdir()
    ws.write_config(tmp_path, {**ws.DEFAULTS, 'repos': ['acme/app'], 'owner_paths': ['infra/**']})
    return tmp_path


def claude_record(root, kind, data):
    with ws.calling(('claude', data['session'])):
        return ws.record(root, kind, data)


def planned(root, session='s1'):
    from wuwei import plan
    for item in plan.items(root):
        claude_record(root, 'item.added', {'id': item['id'], 'session': session})


class FakeGh:
    """Answers gh calls the way GitHub's REST API would, from a table of PR data; records every call.
    graphql = False plays a cloud session, where GraphQL is refused and the CCR thread route answers."""

    def __init__(self):
        self.calls = []
        self.prs = {}
        self.threads = {}
        self.ccr = {}
        self.comments = {}
        self.graphql = True
        self.ancestors = set()
        self.unknown = set()  # shas GitHub does not know: compare answers 404, the commit read 422
        self.deltas = {}
        self.branches = {}
        self.paths = set()
        self.files = {}
        self.default = 'main'
        self.merge_base = ''  # the merge_base_commit sha every compare answers
        self.runs = {}  # workflow run id -> (workflow path, event); None plays an Actions read that fails
        self.checks = None  # a GhError the check-runs read raises; the jobs of run <PR number> then carry the PR's checks
        self.deployments = []  # None plays a refused read, as for releases
        self.releases = []
        self.statuses = {}  # deployment id -> its status states, newest first; a missing id answers 404
        self.protection = {}  # base branch -> the contexts its protection requires, or a GhError; absent plays no protection
        self.rulesets = {}  # base branch -> the contexts its rulesets require
        self.issue_comments = {}  # issue or PR number -> its REST issue comments (gh-ask-in)
        self.edits = {}  # comment node id -> its GraphQL lastEditedAt
        self.viewer = 'owner'  # GraphQL's viewer login, the identity GET /user answers

    @staticmethod
    def rest(pr):
        return {'number': pr['number'], 'title': pr['title'], 'body': pr['body'],
                'state': 'open' if pr['state'] == 'OPEN' else 'closed', 'draft': pr['isDraft'],
                'head': {'ref': pr['headRefName'], 'sha': pr['headRefOid']}, 'base': {'ref': pr['baseRefName'], 'sha': pr.get('baseRefOid')},
                'user': {'login': pr['author']['login']}, 'html_url': pr['url'], 'merged_at': pr['mergedAt'],
                'created_at': pr['createdAt'], 'updated_at': pr.get('updatedAt'), 'requested_reviewers': pr['reviewRequests'], 'requested_teams': [],
                'changed_files': len(pr['files']), 'mergeable_state': pr.get('mergeableState', 'unknown')}

    @staticmethod
    def page(query, items):
        """The slice GitHub answers for a paged read: page 1 and 30 per page unless the query asks otherwise."""
        import urllib.parse
        asked = dict(urllib.parse.parse_qsl(query))
        size, number = int(asked.get('per_page', 30)), int(asked.get('page', 1))
        return items[(number - 1) * size:number * size]

    def pr(self, number):
        if number not in self.prs:
            raise gh.GhError('HTTP 404: Not Found')
        return self.prs[number]

    def __call__(self, args, timeout=30):
        import re
        self.calls.append(args)
        if args[:2] == ['pr', 'list']:
            return list(self.prs.values())
        if args[:2] == ['api', 'graphql']:
            if not self.graphql:
                raise gh.GhError('HTTP 403: GitHub GraphQL is not available from Claude Code sessions')
            if 'query={viewer{login}}' in args:
                return self.viewer
            if node := next((a.split('=', 1)[1] for a in args if a.startswith('id=')), None):
                return {'data': {'node': {'lastEditedAt': self.edits.get(node)}}}
            number = next(a.split('=', 1)[1] for a in args if a.startswith('number='))
            start = int(next((a.split('=', 1)[1] for a in args if a.startswith('after=')), 0))
            nodes = self.threads.get(number, [])
            return {'data': {'repository': {'pullRequest': {'reviewThreads': {'nodes': nodes[start:start + 100], 'pageInfo': {
                'hasNextPage': start + 100 < len(nodes), 'endCursor': str(start + 100)}}}}}}
        path, _, query = (args[1].partition('?') if len(args) > 1 else ('', '', ''))
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/pulls/(\d+)', path)):
            return self.rest(self.pr(m[1]))
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/pulls/(\d+)/files', path)):
            return [{'filename': f['path'], 'additions': f['additions'], 'deletions': f['deletions'],
                     **{k: f[k] for k in ('patch', 'previous_filename') if k in f}} for f in self.pr(m[1])['files']]
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/pulls/(\d+)/reviews', path)):
            return self.page(query, [{'user': {'login': r['author']['login']}, 'state': r['state'], 'commit_id': r.get('commit'),
                                      'html_url': r.get('url'), 'submitted_at': r.get('at')} for r in self.pr(m[1])['reviews']])
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/issues/(\d+)/comments', path)):
            return self.page(query, self.issue_comments.get(m[1], []))
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/pulls/(\d+)/ccr/review_threads', path)):
            if self.graphql:
                raise gh.GhError('HTTP 404: Not Found')
            return self.ccr.get(m[1], [])
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/pulls/(\d+)/comments', path)):
            return self.page(query, self.comments.get(m[1], []))
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/commits/(\w+)/(check-runs|status)', path)):
            rollup = next((pr['statusCheckRollup'] for pr in self.prs.values() if pr['headRefOid'] == m[1]), [])
            if m[2] == 'check-runs' and self.checks:
                raise self.checks
            if m[2] == 'check-runs':
                return {'total_count': sum('name' in c for c in rollup), 'check_runs': self.page(query, [{'name': c['name'], 'status': c['status'].lower(), 'id': c.get('id', 1),
                                        'conclusion': (c.get('conclusion') or '').lower() or None}
                                       for c in rollup if 'name' in c])}
            return {'total_count': sum('context' in c for c in rollup), 'statuses': self.page(query, [{'context': c['context'], 'state': c['state'].lower(), 'target_url': c.get('url')}
                                 for c in rollup if 'context' in c])}
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/actions/runs(?:/(\d+))?', path)):
            if self.runs is None:
                raise gh.GhError('HTTP 403: Resource not accessible by integration')
            if sha := re.search(r'head_sha=(\w+)', query):
                return {'workflow_runs': [{'id': int(n)} for n, pr in self.prs.items() if pr['headRefOid'] == sha[1]]}
            if m[1]:
                return {'id': int(m[1]), 'path': self.runs[m[1]][0], 'event': self.runs[m[1]][1]}
            event = re.search(r'event=(\w+)', query)[1]
            return {'workflow_runs': [{'id': int(i), 'path': p, 'event': e} for i, (p, e) in self.runs.items() if e == event]}
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/actions/runs/(\d+)/jobs', path)):
            if self.runs is None:
                raise gh.GhError('HTTP 403: Resource not accessible by integration')
            return {'jobs': [{'name': c['name'], 'status': c['status'].lower(), 'id': c.get('id', 1),
                              'conclusion': (c.get('conclusion') or '').lower() or None}
                             for c in self.prs[m[1]]['statusCheckRollup'] if 'name' in c]}
        if args[0] == 'api' and re.fullmatch(r'repos/[^/]+/[^/]+/pulls', path):
            wanted = 'open' if 'state=open' in query else 'closed'
            return self.page(query, [self.rest(pr) for pr in self.prs.values() if self.rest(pr)['state'] == wanted])
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/deployments/(\d+)/statuses', path)):
            if m[1] not in self.statuses:
                raise gh.GhError('HTTP 404: Not Found')
            return [{'state': state} for state in self.statuses[m[1]]]  # newest first, as GitHub lists them
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/(deployments|releases)', path)):
            if getattr(self, m[1]) is None:
                raise gh.GhError('HTTP 403: Resource not accessible by integration')
            return self.page(query, getattr(self, m[1]))
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/commits/(\w+)', path)):
            if m[1] in self.unknown:
                raise gh.GhError(f'gh: No commit found for SHA: {m[1]} (HTTP 422)')
            return m[1]
        if args[0] == 'api' and '/compare/' in path:
            older, newer = path.split('/compare/')[1].split('...')
            if {older, newer} & self.unknown:
                raise gh.GhError('gh: Not Found (HTTP 404)')
            pr = next((pr for pr in self.prs.values() if newer in (pr['headRefOid'], pr['headRefName'])), None)
            files = self.deltas.get((older, newer), pr['files'] if pr else [])
            return {'status': 'ahead' if (older, newer) in self.ancestors else 'diverged',
                    'commits': [{'sha': pr['headRefOid'] if pr else self.branches.get(newer, newer)}],
                    'merge_base_commit': {'sha': self.merge_base},
                    'files': [{'filename': f['path'], 'additions': f['additions'], 'deletions': f['deletions'],
                               **{k: f[k] for k in ('patch',) if k in f}} for f in files]}
        if args[0] == 'api' and '/contents/' in path:
            path = path.split('/contents/')[1]
            if ref := re.search(r'(?:^|&)ref=([^&]+)', query):  # a file kept for one ref ('<path>@<ref>') answers at that ref only
                path = f'{path}@{ref[1]}' if f'{path}@{ref[1]}' in self.files or any(k.startswith(path + '@') for k in self.files) else path
            children = sorted({key[len(path) + 1:].split('/')[0] for key in self.files if key.startswith(path + '/')})
            if children:
                return [{'name': name, 'path': f'{path}/{name}',
                         'type': 'file' if f'{path}/{name}' in self.files else 'dir'} for name in children]
            if path in self.files:
                import base64
                return {'encoding': 'base64', 'content': base64.b64encode(self.files[path].encode()).decode()}
            if path in self.paths:
                return {}
            raise gh.GhError('Not Found')
        if args[:2] == ['auth', 'status']:
            return 'Logged in'
        if args[0] == 'api' and re.fullmatch(r'repos/[^/]+/[^/]+/branches', path):
            return [{'name': self.default}]
        if args[0] == 'api' and re.fullmatch(r'repos/[^/]+/[^/]+/branches/.+/protection', path):
            raise gh.GhError('HTTP 404')
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/branches/(.+)', path)):
            found = self.protection.get(m[1])
            if isinstance(found, Exception):
                raise found
            return {'name': m[1], 'protected': found is not None, 'protection': {'enabled': found is not None, 'required_status_checks': {
                'enforcement_level': 'non_admins' if found else 'off', 'contexts': found or [],
                'checks': [{'context': c, 'app_id': 15368} for c in found or ()]}}}
        if args[0] == 'api' and (m := re.fullmatch(r'repos/[^/]+/[^/]+/rules/branches/(.+)', path)):
            found = self.rulesets.get(m[1], [])
            return [{'type': 'deletion'}] * bool(found) + [{'type': 'required_status_checks', 'parameters': {
                'required_status_checks': [{'context': c, 'integration_id': 15368} for c in found]}}] * bool(found)
        if args[:2] == ['api', 'user']:
            return 'owner'
        if args[0] == 'api' and '--jq' in args and args[args.index('--jq') + 1] == '.default_branch':
            return self.default
        raise AssertionError(f'unexpected gh call {args}')


@pytest.fixture
def fake(monkeypatch):
    fake = FakeGh()
    monkeypatch.setattr(gh, 'run', fake)
    return fake


def make_pr(number=42, head=HEAD, files=('src/app.py', 'tests/test_app.py'), checks='SUCCESS',
            body=footer(), reviews=(), requests=('alice',), state='OPEN', author='wuwei-bot',
            lines=20, created=None):
    return {'number': number, 'title': f'feat: change {number}', 'body': body, 'state': state, 'isDraft': False,
            'headRefName': f'i-1-change', 'headRefOid': head, 'baseRefName': 'main',
            'author': {'login': author}, 'url': f'https://github.com/acme/app/pull/{number}',
            'mergedAt': None, 'createdAt': created or ws.now().isoformat(timespec='seconds'),
            'files': [{'path': path, 'additions': lines, 'deletions': 0} for path in files],
            'statusCheckRollup': [] if checks is None else [{'name': 'test', 'conclusion': checks, 'status': 'COMPLETED'}],
            'reviewRequests': [{'login': login} for login in requests],
            'reviews': [{'author': {'login': r[0]}, 'state': r[1], 'commit': r[2] if len(r) > 2 else head} for r in reviews]}


def verdict_text(gate='quality', verdict='PASS', head=HEAD, item='I-1', pr='acme/app#42', findings='none', breaking='no', trust='none'):
    said = f'Breaking: {breaking}\n' if gate == 'arch' and breaking is not None else f'Trust: {trust}\n' if gate == 'security' and trust is not None else ''
    return (f'Verdict: {verdict}\nGate: {gate}\nItem: {item}\nPR: {pr}\nHead: {head}\nConfidence: high\n{said}\n'
            f'## Findings\n{findings}\n')


def write_plan(root, items):
    ws.atomic_write(Path(root) / ws.DIR / 'plan.json', json.dumps({'items': items}))


@pytest.fixture
def upgraded(root, request):
    """Files from f932e70e, with a fresh clock and the local transcript path."""
    files = json.loads((Path(__file__).parent / 'fixtures/native-upgrade.json').read_text())
    (ledger,) = (name for name in files if name.startswith('ledger/'))
    rows = files[ledger]
    session = rows[0]['data']['session']
    if prefix := getattr(request, 'param', ''):
        files = json.loads(json.dumps(files).replace(session, prefix + session))
        rows, session = files[ledger], prefix + session
    transcript = str(ws.PROJECTS / '-repo' / f'{session}.jsonl')
    prev = ws.GENESIS
    for row in rows:
        row.update(ts=(ws.now() - datetime.timedelta(minutes=1)).isoformat(timespec='seconds'), prev=prev)
        if 'path' in row['data']:
            row['data']['path'] = transcript
        prev = row['hash'] = ws._digest(row)
    files[ledger] = ''.join(json.dumps(r) + '\n' for r in rows)
    for name, value in files.items():
        path = root / ws.DIR / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(value, path=transcript)) if name.startswith('cache') else value)
    assert not ws.verify(root)
    return session


@pytest.fixture
def stamp(root, monkeypatch):
    import shlex

    from test_hook import oc
    from wuwei import hook
    monkeypatch.chdir(root)
    monkeypatch.setenv('OPENCODE_SESSION_ID', 'root')
    ws.record(root, 'plan.session', {})

    def issue(*argv, call='call'):
        reply = hook.handle(root, 'OpenCode', oc(root, data={'command': shlex.join(['wuwei', *argv])}, id=call))
        assert not reply['text']
        monkeypatch.setenv('WUWEI_CALL', reply['token'])
        return reply['token']
    return issue
