"""The code host, read through the gh CLI. Every call returns parsed JSON or raises GhError."""

import contextlib, datetime, json, re, subprocess
from contextvars import ContextVar
from urllib.parse import quote

remaining = ContextVar('remaining', default=None)

class GhError(Exception):
    pass

def run(args, timeout=30, input=None):
    """gh <args>; parsed JSON when the output is JSON, else the text. Tests replace this function."""
    if (budget := remaining.get()) and (timeout := budget()) <= 0:
        raise GhError('watch ended')
    try:
        done = subprocess.run(['gh', *args], capture_output=True, text=True, timeout=timeout, check=False, input=input)
    except (OSError, subprocess.SubprocessError) as exc:
        raise GhError(f'gh could not run: {exc}') from exc
    if done.returncode:
        lines = (done.stderr or done.stdout).strip().splitlines()
        raise GhError((lines[-1] if lines else f'gh exited {done.returncode}')[:200])
    text = done.stdout.strip()
    with contextlib.suppress(ValueError):
        return json.loads(text) if text[:1] in '[{' else text
    return text

THREADS = '''query($owner:String!,$name:String!,$number:Int!,$after:String){repository(owner:$owner,name:$name){pullRequest(number:$number){
reviewThreads(first:100,after:$after){pageInfo{hasNextPage endCursor} nodes{isResolved comments(last:1){nodes{author{login} createdAt}}}}}}}'''

# REST only: GraphQL is refused in Claude Code cloud sessions.
def pages(path, limit=30, stop=None, field=None):
    """Every item of a list endpoint, 100 per page (GitHub lists at most 3,000 PR files), to the page whose last item stops."""
    found, total, sep = [], None, '&' if '?' in path else '?'
    for number in range(1, limit + 1):
        batch = run(['api', f'{path}{sep}per_page=100&page={number}'])
        if field:
            if number > 1 and total != batch['total_count']:
                raise GhError(f'{field} count changed')
            total, batch = batch['total_count'], batch[field]
        if not isinstance(batch, list):
            raise GhError('expected a list from GitHub')
        found += batch
        if limit == 1 or total == len(found) or len(batch) < 100 or stop and stop(batch[-1]):
            if field and total != len(found):
                raise GhError(f'incomplete {field}')
            return found
    raise GhError(f'rows past 3,000 unread for {path}')

def _summary(pr):
    return {'number': pr['number'], 'title': pr.get('title') or '', 'body': pr.get('body') or '',
            'state': 'MERGED' if pr.get('merged_at') else (pr.get('state') or '').upper(), 'isDraft': pr.get('draft', True),
            'headRepository': source.get('full_name') if isinstance(source := pr['head'].get('repo'), dict) else None,
            'headRefName': pr['head']['ref'], 'headRefOid': pr['head']['sha'], 'baseRefName': pr['base']['ref'],
            'baseRefOid': pr['base'].get('sha'), 'author': {'login': (pr.get('user') or {}).get('login', '')}, 'url': pr.get('html_url', ''),
            'mergedAt': pr.get('merged_at'), 'createdAt': pr.get('created_at'), 'updatedAt': pr.get('updated_at')}

def check_runs(repo, head, state=None):
    """The check runs at head. A fine-grained token cannot hold the Checks permission (403): the head's Actions jobs, then."""
    try:
        return run(['api', f'repos/{repo}/commits/{head}/check-runs?per_page=100']).get('check_runs', [])
    except GhError as exc:
        if not re.search(r'\bHTTP 403\b', str(exc)):
            raise
    runs = run(['api', f'repos/{repo}/actions/runs?head_sha={head}&per_page=100']).get('workflow_runs', [])
    jobs = [job for r in runs for job in run(['api', f'repos/{repo}/actions/runs/{r["id"]}/jobs?per_page=100']).get('jobs', [])]
    if state == 'unstable' and all(j.get('status') == 'completed' for j in jobs):  # another App's check (CodeQL, Codecov) is unread
        jobs.append({'name': 'a check outside Actions (check runs unreadable, GitHub reports the PR unstable)',
                     'status': 'completed', 'conclusion': 'failure'})
    if state in (None, 'unknown'):  # GitHub recomputes the state after a base-branch merge: wait for the next read
        jobs.append({'name': 'a check outside Actions (GitHub has not computed the PR state yet)', 'status': 'queued'})
    return jobs

def pr(repo, number, strict=False, all_reviews=False):
    """One PR in the shape evidence reads: files, checks, review requests and reviews included."""
    base = f'repos/{repo}/pulls/{number}'
    data = run(['api', base])
    head = data['head']['sha']
    commit = f'repos/{repo}/commits/{head}'
    if strict:
        checks, statuses = pages(commit + '/check-runs', field='check_runs'), pages(commit + '/status', field='statuses')
    else:
        checks = {c['name']: c for c in sorted(check_runs(repo, head, data.get('mergeable_state')), key=lambda c: c.get('id') or 0)}.values()
        statuses = run(['api', commit + '/status']).get('statuses', [])
    return {**_summary(data), 'changedFiles': data.get('changed_files'), 'mergeableState': data.get('mergeable_state'),
            'files': [{'path': f['filename'], 'additions': f.get('additions', 0), 'deletions': f.get('deletions', 0),
                       'patch': f.get('patch'), 'renamed': f.get('previous_filename') or ''} for f in pages(f'{base}/files')],
            'statusCheckRollup': [{'name': c['name'], 'status': (c.get('status') or '').upper(), 'conclusion': (c.get('conclusion') or '').upper()} for c in checks]
            + [{'context': s['context'], 'state': (s.get('state') or '').upper(), 'url': s.get('target_url')} for s in statuses],
            'reviewRequests': [{'login': u['login']} for u in data.get('requested_reviewers') or ()] + [{'login': t['slug']} for t in data.get('requested_teams') or ()],
            'reviews': [{'type': (r.get('user') or {}).get('type'), 'author': {'login': (r.get('user') or {}).get('login', '')}, 'state': r.get('state'),
                         'commit': r.get('commit_id')} for r in (pages(base + '/reviews') if strict or all_reviews else run(['api', f'{base}/reviews?per_page=100']))]}
def workflow_paths(repo, query='?event=pull_request_review&per_page=100'):
    """The workflow paths of one run ('/<id>'), or of the last 100 the repository ran on pull_request_review."""
    found = run(['api', f'repos/{repo}/actions/runs{query}'])
    return sorted({r['path'] for r in found.get('workflow_runs', [found])})
def open_prs(repo):
    return [_summary(p) for p in run(['api', f'repos/{repo}/pulls?state=open&per_page=100'])]
def _before(row, key, since):
    try:
        stamp = datetime.datetime.fromisoformat(row[key])
        return stamp.replace(tzinfo=stamp.tzinfo or datetime.UTC) < datetime.datetime.fromisoformat(since).replace(tzinfo=datetime.UTC)
    except (KeyError, TypeError, ValueError) as exc:
        raise GhError(f'missing or invalid {key}') from exc
def _closed(row):
    """Only the board needs partial links when the closed page has an unreadable row."""
    def stamp(key):
        with contextlib.suppress(TypeError, ValueError):
            at = datetime.datetime.fromisoformat(row.get(key))
            return at if at.tzinfo else None
    n, body, head = row.get('number'), row.get('body'), row.get('head')
    ref = head.get('ref') if isinstance(head, dict) else None
    number = n if type(n) is int else None
    branch = ref if isinstance(ref, str) and ref.strip() else None
    merged, closed = stamp('merged_at'), stamp('closed_at')
    error = ('number' if number is None else 'merge time' if row.get('merged_at', '') is not None and not merged
             else 'close time' if not closed else 'head' if not branch else 'body' if body is not None and not isinstance(body, str) else None)
    return {'number': number, 'body': body if isinstance(body, str) else '', 'headRefName': branch,
            'mergedAt': merged if number is not None else None, 'closedAt': closed, 'unreadable': error}

def merged_prs(repo, since, limit=30, include_closed=False):
    found = pages(f'repos/{repo}/pulls?state=closed&sort=updated&direction=desc', limit, lambda p: p.get('updated_at') is not None and _before(p, 'updated_at', since))
    if include_closed:
        return [_closed(p) for p in found if isinstance(p, dict)]
    return [_summary(p) for p in found if p.get('merged_at', '') is not None and not _before(p, 'merged_at', since)]
def unanswered_threads(repo, number, logins, since=''):
    """Unresolved review threads whose last comment is not by one of logins at or after since (#1199): GraphQL locally,
    the CCR route in a cloud session, else review comments grouped by reply (no resolved flag there)."""
    (owner, name), threads, after = repo.split('/', 1), [], []
    try:  # every page to 30, or GhError: a partial read never counts as none unanswered
        for n in range(1, 31):
            page = run(['api', 'graphql', '-f', f'query={THREADS}', '-F', f'owner={owner}', '-F', f'name={name}', '-F', f'number={number}', *after])['data']['repository']['pullRequest']['reviewThreads']
            threads += [(t['isResolved'], t['comments']) for t in page['nodes']]
            if not (info := page['pageInfo'])['hasNextPage']:
                break
            if n == 30 or not info.get('endCursor') or after[-1:] == [f'after={info["endCursor"]}']:
                raise GhError(f'review threads unread past page {n}')
            after = ['-f', f'after={info["endCursor"]}']
    except GhError:
        try:
            data = run(['api', f'repos/{repo}/pulls/{number}/ccr/review_threads'])
            threads = [(t.get('is_resolved', t.get('isResolved', t.get('resolved', False))), t.get('comments'))
                       for t in (data.get('threads', data.get('review_threads', [])) if isinstance(data, dict) else data)]
        except GhError:
            comments = pages(f'repos/{repo}/pulls/{number}/comments')
            threads = [(False, [c]) for c in {c.get('in_reply_to_id') or c['id']: c for c in comments}.values()]
    ends = [(resolved, ((c.get('nodes') if isinstance(c, dict) else c) or [{}])[-1] or {}) for resolved, c in threads]
    return sum(not r and not ((e.get('user') or e.get('author') or {}).get('login') in logins and (e.get('createdAt') or e.get('created_at') or '') >= since) for r, e in ends)

def compare(repo, older, newer):
    """Status, commits and files (in the shape pr() gives) from older to newer, each a sha or a branch."""
    data = run(['api', f'repos/{repo}/compare/{older}...{newer}'])
    return {**data, 'files': [{'path': f['filename'], 'additions': f.get('additions', 0), 'deletions': f.get('deletions', 0),
                              'patch': f.get('patch')} for f in data.get('files') or ()]}

def commit(repo, sha):
    return run(['api', f'repos/{repo}/commits/{sha}', '--jq', '.sha'])

def has_path(repo, path):
    with contextlib.suppress(GhError):
        run(['api', f'repos/{repo}/contents/{path}'])
        return True
    return False
def default_branch(repo):
    return run(['api', f'repos/{repo}', '--jq', '.default_branch'])
def login():
    try:
        return run(['api', 'user', '--jq', '.login'])
    except GhError:  # an App installation token is refused GET /user (#1332); GraphQL's viewer answers it
        return run(['api', 'graphql', '-f', 'query={viewer{login}}', '--jq', '.data.viewer.login'])
def deployments(repo, since):
    return [d for d in pages(f'repos/{repo}/deployments', stop=lambda d: _before(d, 'created_at', since)) if not _before(d, 'created_at', since)]
def rules(repo, branch):
    return pages(f'repos/{repo}/rules/branches/{quote(branch, safe="/")}')  # a branch a#b is never read as a
def enforces_pr(repo, branch):
    base = f'repos/{repo}'
    applied = rules(repo, branch)
    for rule_id in {rule.get('ruleset_id') for rule in applied}:
        if type(rule_id) is not int:
            return False
        detail = run(['api', f'{base}/rulesets/{rule_id}'])
        if detail.get('enforcement') != 'active' or detail.get('bypass_actors') != []:
            return False
    requires_pr = any(rule.get('type') == 'pull_request' for rule in applied)
    try:
        protection = run(['api', f'{base}/branches/{quote(branch, safe="/")}/protection'])
    except GhError as exc:
        if re.search(r'\bHTTP 404\b', str(exc)):
            return requires_pr
        raise
    reviews = protection.get('required_pull_request_reviews')
    bypass = (reviews or {}).get('bypass_pull_request_allowances')
    return protection.get('enforce_admins', {}).get('enabled') is True and (
        requires_pr if reviews is None else isinstance(bypass, dict) and all(v == [] for v in bypass.values()))

def required_checks(repo, branch, details=False):  # the branch read needs read access only
    status = run(['api', f'repos/{repo}/branches/{quote(branch, safe="/")}'])['protection']['required_status_checks']
    checks = {c['context']: {'context': c['context'], **({'integration_id': c['app_id']} if (c.get('app_id') or 0) > 0 else {})} for c in status.get('checks') or ()}
    checks.update((c['context'], c) for r in rules(repo, branch) if r['type'] == 'required_status_checks'
                  for c in r['parameters']['required_status_checks'])
    found = {c: checks.get(c, {'context': c}) for c in status['contexts'] + list(checks)}
    return list(found.values()) if details else list(found)
def empty(repo):
    return run(['api', f'repos/{repo}/branches?per_page=1']) == []
def file(repo, path, ref=None):
    """A file's text on the default branch (or at ref), or GhError."""
    import base64
    data = run(['api', f'repos/{repo}/contents/{path}' + (f'?ref={ref}' if ref else '')])
    if not isinstance(data, dict) or data.get('encoding') != 'base64':
        raise GhError(f'{path} is not a file')
    return base64.b64decode(data['content']).decode('utf-8', 'replace')

def listing(repo, path, ref):
    """The entries of a directory at ref, or [] when it does not exist."""
    try:
        data = run(['api', f'repos/{repo}/contents/{path}?ref={ref}'])
    except GhError:
        return []
    return data if isinstance(data, list) else []
