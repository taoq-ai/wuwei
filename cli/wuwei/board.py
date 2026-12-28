"""The board: each open plan item, its pull request and what it still lacks. The shepherd merges only on a fresh read."""

import contextlib, concurrent.futures, datetime, itertools, os, re, sys, time
from pathlib import Path

from wuwei import evidence, gh, guards, plan, ws

TTL, STALE_HOURS = 60, 4
BOARD_EVENTS = ('item.', 'seat.', 'pr.', 'andon.', 'sent', 'reply.', 'plan.approved', 'ask.ignored', 'prompt', 'attest', 'ruling', 'auto.merge', 'merge.checked')

def andons(root):
    """Repositories where a seat pulled the cord: no new builds there until it is cleared."""
    active = {}
    for row in ws.ledger(root):
        if row.get('kind') == 'andon.raised':
            active[row['data']['repo']] = row['data'].get('reason', '')
        elif row.get('kind') == 'andon.cleared':
            active.pop(row['data']['repo'], None)
    return active
def andon(root, repo, reason='', clear=False):
    ws.record(root, 'andon.cleared' if clear else 'andon.raised', {'repo': repo, 'reason': reason})
def answered(root, prs, since):  # each PR has an unresolved review thread, each ending with the owner's reply at or after since (#1199)
    with contextlib.suppress(gh.GhError, TypeError):  # an unreadable host keeps the owe
        return all(gh.unanswered_threads(repo, n, (evidence.owner_login(root),), since) == 0 < gh.unanswered_threads(repo, n, ())
                   for repo, n in (p.split('#') for p in prs))
    return False

def replies(root):
    out, now = [], ws.now().isoformat(timespec='seconds')
    for item in plan.items(root):
        if item.get('kind') == 'reply' and item.get('status') == 'open':
            prs, opened = evidence.refs(item['where']), item.get('opened') or item.get('added', '')
            if prs and ((row := next((r for r in ws.rows(root, 'sent') if r['ts'] >= opened and prs & set(r['data'].get('refs', ()))), None)) or answered(root, prs, opened)):
                plan.mark(root, item['id'], 'done', f'sent naming {", ".join(sorted(prs))} via {row["data"].get("tool")}' if row else 'answered by the owner on the PR')
                continue  # a send that names the owe's PR, recorded in any session (#1169)
            when = (f'overdue since {item["due"][:16]}' if item['due'] < now else f'due {item["due"][:16]}') + (f'; sent via {item["readback"]} without a delivery receipt: read it back, then wuwei plan done {item["id"]}' if item.get('readback') else '')
            out.append({'item': item['id'], 'lane': item['lane'], 'title': item['title'], 'pr': None, 'gaps': [evidence.gap(f'reply owed to {item["who"]} in {item["where"]}, {when}')]})
    return out

ADOPT_DAYS = 7

def adopted(root, repo, prs, keep, fresh=False):
    """Open PRs, drafts too, this session's identity raised on the repository without a plan link: shepherded all the same."""
    since = (ws.now() - datetime.timedelta(days=ADOPT_DAYS)).isoformat()
    try:
        login = gh.login() if fresh else evidence._cached(root, 'login', gh.login)  # gh's own identity, never WUWEI_OWNER
    except gh.GhError as exc:  # unknown login (#1332): no PR is adopted by author; a notice row says why, once (compute), on wuwei status only (rows)
        why = str(exc).replace(' unreadable: ', ' unreadable, ')  # never idle's unreadable-repository mark
        if not (login := os.environ.get('WUWEI_BOT_LOGIN', '').strip()):  # GraphQL refused too (#1343): the host names the bot, as _answered reads it
            return '', [{'item': 'unplanned', 'title': 'adopted PRs', 'pr': None, 'gaps': [evidence.gap(f'adopted PRs not shown, gh cannot name its own login: {why}', actionable=False)]}]
    return login, [{'item': 'unplanned', 'title': pr['title'], 'pr': f'{repo}#{pr["number"]}', 'gaps': keep(repo, pr)}
            for pr in prs if (pr.get('author') or {}).get('login') == login and (pr.get('createdAt') or '') >= since and evidence.item_for(root, pr, repo) is None]
def notice(row):  # the unknown-login row: no item and no PR, so no hook counts it
    return row['item'] == 'unplanned' and not row['pr']
def running(root, hours=6, hosted=False, book=None):
    """Sessionless stops close only non-path legacy IDs. Hosted builders count on the board but stay out of the launch check."""
    book = ws.ledger(root) if book is None else book
    gone = {(h, session, a) for r in book if r.get('kind') in ('seat.stopped', 'seat.unconfirmed')
            if isinstance(a := r['data'].get('agent'), str) for host, session in [ws.identity(r)] for h in ws.compatible(host)}
    since = (ws.now() - datetime.timedelta(hours=hours)).replace(microsecond=0)
    seats = [(r, ws.identity(r), a) for r in book if r.get('kind') in ('seat.started', 'seat.admitted')
             and isinstance(a := r.get('data', {}).get('agent'), str)]
    begun = {(identity, a) for r, identity, a in seats if r['kind'] == 'seat.started'}
    live = [dict(r['data'], host=host, session=session, reserved=r['kind'] == 'seat.admitted') for r, (host, session), a in seats
            if host in (None, *ws.NATIVE, 'opencode', 'cli') and session
            and ((started := when(r.get('ts'))) and started >= since if r['kind'] == 'seat.started' else
                 host == 'opencode' and ((host, session), a) not in begun
                 and isinstance(end := r['data'].get('deadline'), (int, float)) and end > ws.now().timestamp())
            and not any((h, session, a) in gone or not a.startswith('/') and (h, None, a) in gone for h in ws.compatible(host))]
    return live + [
        {'role': 'builder', 'item': i['id'], 'session': i['session'], 'agent': 'session ' + i['session']} for i in (plan.items(root) if hosted else ())
        if i.get('host') == 'session' and i.get('status', 'open') == 'open' and isinstance(i.get('session'), str) and i['session']]
def names(root, pr, repo, items=(), branch=True):
    ids = {i.lower() for i in evidence.ITEM.findall(pr.get('body') or '')}
    ids.update(i['id'].lower() for i in items if f'{repo}#{pr["number"]}'.lower() in {r.lower() for r in i.get('prs') or ()})
    return ids if ids or not branch else {(evidence.item_for(root, pr, repo) or {}).get('id', '').lower()}
def rank(item):
    return item.get('score') if isinstance(item.get('score'), (int, float)) else 0
def planners(book):
    return {(h, sid) for r in book if r.get('kind') == 'plan.session' or r.get('kind') == 'plan.pass' and r.get('data', {}).get('claim') or r.get('kind') == 'seat.started' and r.get('data', {}).get('item')
            for host, sid in [ws.identity(r)] if sid for h in ws.compatible(host)}
def scope(root, book, taking=False):
    # A live seat wins. Otherwise only planners transfer work.
    if not taking and not ws.session_key():
        return None, set()
    eligible, lane = planners(book), plan.session_lane()
    claims = [(r, d) for r in book if (kind := r.get('kind')) in ('item.added', 'item.updated', 'seat.started', 'pr.raised', 'item.open', 'plan.pass')
              and (d := r.get('data', {})).get('lane', lane) == lane and (kind != 'item.open' or d.get('work')) and ws.identity(r) in eligible]
    mine = {('unplanned', str(d.get('pr'))) for r, d in claims if r['kind'] == 'pr.raised' and not d.get('item') and ws.owns(root, r)}
    work = {str(key).lower(): r for r, d in claims if (key := d.get('claim') if r['kind'] == 'plan.pass' else d.get('item') or d.get('id'))}
    work.update(live := {str(s.get('item')).lower(): s for s in running(root, book=book)})
    holders = {i['id']: work.get(i['id'].lower(), {}) if taking or i.get('kind') != 'reply' else None for i in plan.items(root) if i['lane'] == lane}
    mine.update(key for key, r in holders.items() if r is None or ws.owns(root, r))
    if taking:
        return mine, {k: ws.identity(r) if r else None for k, r in holders.items()}, live, {ws.identity(r) for r, d in claims if d.get('id') or d.get('item')}
    active = ws.active(book)
    return mine, {key for key, r in holders.items() if key not in mine and ws.identity(r) not in active} if ws.masked(root) in eligible else set()
def personal(root, rows, status=False, book=None, mine=None):
    book = ws.ledger(root) if book is None else book
    mine = scope(root, book)[0] if mine is None else mine
    if mine is None:
        return rows
    def private(g):
        if re.match(r'queued: [0-9]+ items in progress, WIP limit ', g['text']):
            return dict(g, text='queued: WIP limit')
        if g['text'].startswith('waiting on ') and not g['owner'] and not set(g['text'].removeprefix('waiting on ').split(', ')) <= mine:
            return dict(g, text='waiting on a dependency')
        return g
    out = [dict(r, gaps=list(map(private, r['gaps']))) for r in rows if r['item'] in mine or (r['item'], r['pr']) in mine]
    live = [s for s in running(root, hosted=True, book=book) if ws.owns(root, s) or 'host' not in s and s['item'] in mine]
    limits = [evidence.gap('over the WIP limit: finish before starting')] if status and any(
        'over the WIP limit' in g['text'] for r in rows if r['item'] == 'team' for g in r['gaps']) else []
    return team(root, out, live, limits, scoped=True)

def shepherd(root):
    if 'auto-merge' in ws.config(root)['allow']:
        for ref in sorted({r['pr'] for r in personal(root, compute(root, refs_only=True)) if r['pr']}):
            merge(root, *ref.split('#'))
def merge(root, repo, n):
    found, audit = evidence.check(root, repo, int(n))
    if found or not audit:
        for g in found:
            print(f'{repo}#{n}', g['text'])
        return
    try:
        result = gh.run(['api', '-X', 'PUT', f'repos/{repo}/pulls/{n}/merge', '-f', 'sha=' + audit['head'], '-f', 'merge_method=squash'])
        if not isinstance(result, dict) or result.get('merged') is not True:
            raise gh.GhError(isinstance(result, dict) and result.get('message') or 'merge unconfirmed')
    except gh.GhError as exc:
        ws.record(root, 'auto.merge', dict(audit, merged=False, reason=str(exc)))
        return print(audit['pr'], 'owner merge needed:', exc)
    ws.record(root, 'auto.merge', dict(audit, merged=True, sha=result.get('sha')))
    ws.record(root, 'merge.checked', {'pr': audit['pr'], 'auto': True, 'head': audit['head'], 'process': audit['process']})
    print(audit['pr'], 'merged at', audit['head'])

def compute(root, everything=False, refs_only=False, digest=None):
    out, answers = [], replies(root)
    held = andons(root)
    def keep(repo, pr):
        found = [] if refs_only else evidence.check(root, repo, pr['number'], pr)[0]
        return found if everything else evidence.visible(found)
    open_items = [item for item in plan.items(root) if item.get('status', 'open') == 'open' and item.get('kind') != 'reply']
    for repo in sorted({item.get('repo') for item in open_items if item.get('repo')} | set(ws.config(root)['repos'])):
        mine = [item for item in open_items if item.get('repo') == repo]
        closed, since = [], min((item.get('added', ws.today()) for item in mine), default=ws.today())
        starts = {i['id'].lower(): when(i.get('restored') or i.get('added') or since) for i in mine}
        declined = {}
        def explicit(pr):
            return names(root, pr, repo, mine, branch=False)
        try:
            merged = gh.merged_prs(repo, since, limit=1, closed=closed) if mine else []
            latest = {key: when(p['mergedAt']) for p in sorted(merged, key=lambda p: when(p['mergedAt'])) for key in explicit(p)} if closed else {}
            declined = {key: p for p in sorted(closed, key=lambda p: when(p['closedAt'])) for key in explicit(p) & starts.keys()
                        if when(p['closedAt']) >= starts[key] and (key not in latest or when(p['closedAt']) > latest[key])}
            slug = repo.lower().replace('/', '__')
            if declined:
                prs = gh.open_prs(repo, until=lambda found: declined.keys() <= set().union(*map(explicit, found)))
            else:
                prs = evidence._cached(root, evidence.pr_key(repo), lambda: ws.cache_prune(root, 86400, f'pr-{slug}-*', f'cmp-{slug}-*', 'launch-*') or gh.open_prs(repo), TTL)
        except gh.GhError as exc:
            if digest:
                digest['failed'].add(repo)
            for i in mine:
                what = f'{repo}#{pr["number"]} open list' if (pr := declined.get(i['id'].lower())) else repo
                out.append(dict(item=i['id'], title=i['title'], pr=None, pending_close=bool(pr), gaps=[evidence.gap(f'{what} unreadable: {exc}' + ('; ' + job(root, i['job']) if i.get('job') else ''), actionable=False)]))
            continue
        login, extra = adopted(root, repo, prs, keep, fresh=bool(declined))
        out += [r for r in extra if not (notice(r) and any(map(notice, out)))]
        if everything or not digest and not ws.session_key():
            print(f'wuwei: reading {repo}: {len(prs)} open PRs', file=sys.stderr)
        linked_to = {p['number']: explicit(p) or names(root, p, repo) - declined.keys() for p in prs + merged}
        links = [[pr for pr in prs if item['id'].lower() in linked_to[pr['number']]] for item in mine]
        not refs_only and 'auto-merge' not in ws.config(root)['allow'] and any(links) and evidence.budget(root, repo)  # read once here: each pool thread would read it again (#1177)
        with concurrent.futures.ThreadPoolExecutor(8) as pool:  # the host calls dominate a cold board (#1121)
            read = dict(zip(want := {pr['number']: pr for linked in links for pr in linked}, pool.map(lambda pr: keep(repo, pr), want.values())))
        for item, linked in zip(mine, links):
            key = item['id'].lower()
            done = [pr for pr in merged if key not in declined and key in linked_to[pr['number']] and when(pr['mergedAt']) >= starts[key]]
            if not linked and done and item.get('kind') != 'run':
                plan.mark(root, item['id'], 'done', f'merged as {repo}#{done[0]["number"]}')
                continue
            if not linked and done and 'run owed' not in item.get('reason', ''):  # merged code is not the run; plan done closes it (#1200)
                item['reason'] = plan.mark(root, item['id'], 'open', '; '.join(filter(None, [item.get('reason'), f'code merged as {repo}#{done[0]["number"]}, run owed'])))['reason']
            if not linked:  # an open PR the item names by owner/repo#n or a bare #n, linked to no item: say so (#1202)
                if pr := declined.get(key):
                    ref, closer = f'{repo}#{pr["number"]}', ''
                    with contextlib.suppress(gh.GhError, AttributeError):
                        closer = evidence._cached(root, f'{evidence.pr_key(repo, pr["number"])}-closer-{when(pr["closedAt"]).timestamp()}',
                                                  lambda: (gh.run(['api', f'repos/{repo}/issues/{pr["number"]}']).get('closed_by') or {}).get('login', ''))
                    closer = closer.strip() if isinstance(closer, str) else ''
                    if not closer or not login:
                        why = 'closer' if not closer else 'acting login'
                        out.append(dict(item=item['id'], title=item['title'], pr=None, pending_close=True, gaps=[evidence.gap(f'{ref} closed without a merge, {why} unreadable', actionable=False)]))
                        continue
                    if closer.casefold() != login.casefold():
                        with plan.lock(root) as current:
                            if item in current:
                                plan.mark(root, item['id'], 'parked', f'{ref} closed without a merge by {closer}')
                        continue
                named = evidence.refs(re.sub(r'(?<![\w/.-])#', repo + '#', f'{item["title"]} {item.get("promise") or ""}'))
                taken = next((ref for pr in prs if (ref := f'{repo}#{pr["number"]}').lower() in named and evidence.item_for(root, pr, repo) is None), None)
                first = (evidence.gap(f'andon: {held[repo]} (no new builds in {repo} until cleared)', actionable=False)
                         if repo in held else evidence.gap(f'run: {"; ".join(filter(None, [item.get("reason"), item.get("job") and job(root, item["job"])])) or "no run evidence yet"}', actionable=False)
                         if item.get('kind') == 'run' else evidence.gap(f'PR {taken} not linked: add the WUWEI footer naming {item["id"]}' if taken else 'no pull request yet') if item.get('approved', True)
                         else evidence.gap('awaiting plan approval', actionable=False, owner=True))
                out.append({'item': item['id'], 'title': item['title'], 'pr': None, 'gaps': [first] + evidence.uncounted(root, item['id'])})
            for pr in linked:
                out.append({'item': item['id'], 'title': item['title'], 'pr': f'{repo}#{pr["number"]}',
                            'approved': pr.get('approved'), 'gaps': read[pr['number']], 'opened': pr.get('createdAt'), 'updated': pr.get('updatedAt')})
    out += [{'item': i['id'], 'title': i['title'], 'pr': None, 'gaps': [evidence.gap('no repository named for this item')]} for i in open_items if not i.get('repo')]
    said, ignored = {r['data'].get('id') for r in ws.rows(root, 'prompt')}, lambda d: evidence.gap(f'ignored answer {d["url"]} by {d["author"]}: {d["reason"]}', actionable=False, owner=True)  # noqa: E731
    skipped = [r['data'] for r in ws.rows(root, 'ask.ignored') if r['data'].get('id') not in said]  # replies the watch refused (gh-ask-in)
    out += [{'item': i['id'], 'title': i['title'], 'pr': None, 'gaps': [evidence.gap(f'waiting on {why}', actionable=False, owner=True)] + [ignored(d) for d in skipped if d.get('ask') in why]}
            for i in plan.items(root) if i.get('status') == 'parked' and (why := str(i.get('reason') or '')).startswith('owner: ')]  # wuwei ask parked it
    if digest and not ws.session_key():
        digest['waits'].update({d['id']: (when(r['ts']), d['question'], d['url']) for r in ws.rows(root, 'ask.posted') if not (d := r['data']).get('item') and d['id'] not in said})
    out += [{'item': 'owner', 'title': 'questions with no item', 'pr': None, 'gaps': [ignored(d) for d in skipped if not d.get('item')]}] * any(not d.get('item') for d in skipped)
    out = answers + flow(root, out, held, digest)  # owed replies stay first
    busy, cap = queue(root, out, open_items)
    return team(root, out, running(root, hosted=True), [evidence.gap(f'orchestration: {busy} items in progress, over the WIP limit of {cap}: finish before starting')] * (busy > cap))

def seat_state(seat):
    if not seat.get('reserved'):
        return 'running'
    with contextlib.suppress(OverflowError, OSError, ValueError):
        return 'reserved until ' + datetime.datetime.fromtimestamp(seat['deadline'], datetime.UTC).strftime('%Y-%m-%d %H:%M:%S UTC')
    return 'reserved'
def team(root, out, live, limits, scoped=False):
    prs = [r for r in out if r['pr']]
    crowd = max((sum(t['session'] == s['session'] and host in ws.compatible(t.get('host', host)) for t in live)
                 for s in live for host in ws.compatible(s.get('host', 'claude'))), default=0)
    ceiling = limit(root, 'Seat ceiling', 8)
    owed = any(any(evidence.GATES.search(g['text']) for g in r['gaps']) and not any(g['text'].startswith('CI failing') for g in r['gaps']) for r in prs)  # gates start at push (#1221)
    duties = [evidence.gap('orchestration: open PRs with no shepherd seat running')] * (len({r['pr'] for r in prs}) > 2 and 'shepherd' not in [s.get('role') for s in live]) + [
        evidence.gap('orchestration: gates owed with no gate seat running')] * (owed and not any(str(s.get('role')).startswith('sentinel-') for s in live)) + limits + [
        evidence.gap(f'orchestration: {crowd} seats running, over the ceiling of {ceiling}', actionable=False)] * (crowd > ceiling)  # one session's seats; another cannot stop them
    head = [{'item': 'team', 'title': 'seats', 'pr': None, 'gaps': duties}]
    if scoped:
        return head * bool(duties) + out
    base = Path(root) / ws.DIR
    pending = {p.name.split('--', 1)[0] for p in (base / 'reports/pending').glob('*--*.md')}
    pending.update(p.name.removeprefix('answer-').split('--', 1)[0] for p in (base / 'cache').glob('answer-*--*.json'))
    for session in sorted(pending):
        if re.fullmatch(r'[\w-]+', session) and len(ws.native_hosts(root, session)) > 1:
            duties.append(evidence.gap(f'ambiguous pending report or answer for session {session}: check transcripts, prefix the session in the filename with claude. or codex.', actionable=False))
    return head * bool(duties) + [{**r, 'gaps': r['gaps'] + [  # first: the Stop and session start cut from the end
        evidence.gap(f'{s.get("role")} {seat_state(s)} in session {s["session"]}', actionable=False) for s in live if str(s.get('item') or '').lower() == str(r['item']).lower()]} for r in out]  # the holder of each item

def limit(root, name, default):  # the owner's last '<name>: <n>' line in .wuwei/standards.md, a date before it allowed, else the planner's default
    try:
        text = (Path(root) / ws.DIR / 'standards.md').read_text(encoding='utf-8', errors='replace')
    except OSError:  # missing or unreadable: the defaults hold
        text = ''
    return int(([default] + re.findall(rf'(?im)^[-*\s]*(?:[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}[ \t]+)?{name}:[ \t]*([0-9]{{1,4}})\b', text))[-1])

def queue(root, out, items):
    """Open PRs, builder seats under STALE_HOURS and running jobs use WIP slots. Highest scores without PRs get free slots. Queue the rest."""
    cap, found = limit(root, 'WIP limit', 4), {i['id'].lower(): i for i in items}
    busy = found.keys() & ({r['item'].lower() for r in out if r['pr']}
                           | {str(s.get('item')).lower() for s in running(root, STALE_HOURS, hosted=True) if s.get('role') == 'builder'}
                           | {k for k, i in found.items() if i.get('job') and job(root, i['job']).startswith('job running')})
    fresh = [r for r in out if r['item'].lower() not in busy and r['gaps'] and r['gaps'][0]['text'] == 'no pull request yet']
    for row in sorted(fresh, key=rank, reverse=True)[max(0, cap - len(busy)):]:
        row.pop('delay', None)
        row['gaps'] = [evidence.gap(f'queued: {len(busy)} items in progress, WIP limit {cap}: finish one first', actionable=False),
                       *(dict(g, actionable=False) for g in row['gaps'][1:])]
    return len(busy), cap

def when(text, local=False):  # ISO dates without an offset default to UTC except local reply deadlines
    try:
        found = datetime.datetime.fromisoformat(str(text).replace('Z', '+00:00'))
    except ValueError:
        return None
    return found.astimezone() if local else found if found.tzinfo else found.replace(tzinfo=datetime.timezone.utc)

def flow(root, out, held=(), digest=None):
    """By class, stale first (idle STALE_HOURS without a seat), then right to left, oldest first. Show open dependencies and ask nothing while blocked."""
    rows, goals = plan.items(root), plan.goals(root)
    queued = plan.queued(root, rows, goals)
    live = {str(s.get('item') or '').lower() for s in running(root, hosted=True)}
    found = {i['id']: i for i in rows}
    last = {key.lower(): (r.get('ts'), r.get('kind', '').replace('seat.', str(r['data'].get('role', 'seat')) + ' ').replace('.', ' ')) for r in ws.ledger(root)
            for field in ('id', 'item', 'pr')[not plan.names_item(r):] if isinstance(key := r.get('data', {}).get(field), str)}
    days = {row['item']: (ws.now() - start).days for row in sorted(out, key=lambda r: str(r.get('opened')), reverse=True)
            if (start := when(row.get('opened')))}  # the first PR's age is the last written
    for row in out:
        own = [(g, evidence.GATES.search(g['text'])) for g in row['gaps'] if g['kind'] == 'safety']  # before flow adds any gap
        row['stage'] = (4 if not row['pr'] else 3 if any(g['actionable'] and not gate for g, gate in own)  # building 4, fix round 3,
                        else 2 if any(gate for _, gate in own) else 1 if any(g['owner'] for g, _ in own) else 0)  # gates, owner, ready 0
        if (item := found.get(row['item'])) is None:
            continue
        if label := queued.get(item['id']):
            row['gaps'] = [g for g in row['gaps'] if g['text'] != 'awaiting plan approval'] + [evidence.gap(label.removeprefix('queued: ') if item.get('approved') else label, actionable=False)]
        dated = (goals.get(item.get('goal')) or ('', ''))[1]
        row['class'] = c if (c := item.get('class')) in plan.CLASSES else 'fixed-date' if dated else 'standard'
        row['score'], row['lane'] = plan.cost(item, rows, days), item['lane']
        events = [(row.get('updated'), 'PR updated'), (row.get('opened'), 'PR opened'), (item.get('added'), 'added')]
        seen, row['event'] = max(((t, kind) for stamp, kind in events + [last.get(k.lower(), (None, '')) for k in (row['item'], row['pr'] or '')] if (t := when(stamp))), default=(None, ''))
        row['last'] = seen and seen.isoformat(timespec='seconds')
        if row.pop('pending_close', False):
            continue
        if waits := [a for a in item.get('after') or () if (found.get(a) or {}).get('status', 'open') == 'open']:
            row['gaps'] = [evidence.gap(f'waiting on {", ".join(waits)}', actionable=False), *(dict(g, actionable=False) for g in row['gaps'])]
        elif seen and ws.now() - seen >= datetime.timedelta(hours=STALE_HOURS) and not any(g['owner'] for g in row['gaps']):
            stalled = row.get('approved') and not evidence.visible(row['gaps'])
            if stalled or (row['item'].lower() not in live if row['pr'] else item.get('host') == 'session' and item.get('session')):
                row['stale'] = True
                why = 'no live seat' if row['pr'] else f'no PR from builder session {item["session"]}'
                delay = 'stalled: approved, no gaps, not merged' if stalled else f'stale: {why}'
                row['gaps'] = [evidence.gap(delay if stalled else f'stale: no event since {row["last"][:16]}, {why}'), *row['gaps']]
            if digest and item.get('repo') not in held and item.get('repo') not in digest['failed'] and (row['pr'] or item.get('approved', True)):
                if row.get('stale'):
                    row['delay'] = delay
                elif not row['pr'] and 'run owed' in item.get('reason', ''):
                    row['delay'] = 'stalled: run still owed'
                elif not row['pr'] and item['id'] in digest['started']:
                    row['delay'] = 'stale: run unfinished' if item.get('kind') == 'run' else 'stale: no pull request yet'
    return sorted(out, key=lambda r: (plan.CLASSES.index(r.get('class', 'standard')), not r.get('stale'), r['stage'],
                                      r.get('opened') or (found.get(r['item']) or {}).get('added') or ''))

def job(root, path):  # read only the registered job. Recheck a released lock in case the worker just finished.
    found = next((d for _ in range(3) if isinstance(d := ws.read_json(os.path.join(root, path)), dict) or time.sleep(0.2)), {})  # mid-write: again (#1212)
    if marked := found.get('wuwei') is True:
        try:
            with open(os.path.join(root, path), 'rb') as handle, ws._locked(handle, wait=False, shared=True):
                found = d if isinstance(d := ws.read_json(handle.name), dict) else {}
        except OSError as exc:
            return 'job running' if isinstance(exc, BlockingIOError) else 'job state unreadable'
    said = (o.rstrip() if isinstance(o := r.get('rawOutput'), str) else '') if isinstance(r := found.get('result'), dict) else ''
    status = 'asked a question' if (s := found.get('status')) == 'completed' and said.endswith('?') else s if isinstance(s, str) and s else 'state unreadable'
    if marked:
        said = ' '.join(re.sub(r'[\x00-\x1f\x7f-\x9f\u2028\u2029]', ' ', guards.mask(said, ws.canary(root))).split())
        status, said = (status, said if status == 'completed' else '') if s == 'completed' else ({'failed': 'failed: ' + said[-200:], 'running': 'failed: worker stopped'}.get(status, 'state unreadable'), '')
    return f'job {status}' + ''.join(f', handoff {w}' for w in [w for w in (w.strip('`\'"<>[]*,.:;') for w in said.replace('(', ' ').replace(')', ' ').split()) if w.endswith('HANDOFF.md')][-1:])
def rows(root, book=None):
    signature = next((r.get('hash', '') for r in reversed(book if book is not None else ws.ledger(root)) if r.get('kind', '').startswith(BOARD_EVENTS)), '')
    cached = ws.cache_get(root, 'board', TTL)
    if isinstance(cached, dict) and cached.get('signature') == signature and isinstance(cached.get('rows'), list):
        return cached['rows']
    return ws.cache_put(root, 'board', dict(signature=signature, rows=[r for r in compute(root) if not notice(r)]))['rows']
def text(found, root=None):
    held = andons(root) if root is not None else {}
    cords = [f'ANDON {repo}: {reason}' for repo, reason in held.items()]
    if not found:
        return '\n'.join(cords + ['Board: nothing open here.' if ws.session_key() else 'Board: nothing open in the plan.'])
    lines = cords + ['Board (what each open item still lacks):']
    for row in found:
        idle = row.get('last') and f', last event {(ws.now() - when(row["last"])) // datetime.timedelta(hours=1)}h ago'
        head = f'{row["item"]} {row["title"]}' + (f' ({row["pr"]})' if row['pr'] else '') + (f' [{row["class"]}{idle or ""}]' if row.get('class') else '')
        gaps = '; '.join(g['text'] + ('' if g['actionable'] else ' [waiting]') for g in row['gaps']) or 'ready to merge'
        lines.append(f'- {head}{plan.lane_label(row)}: {gaps}')
    return '\n'.join(lines)

def handover(root, book, found, checkpoint=False, claim=None):
    timeline = sorted(((stamp, r) for r in book if (stamp := when(r.get('ts')))), key=lambda pair: pair[0])
    lane, caller = plan.session_lane(), ws.masked(root)
    items = {i['id']: i for i in plan.items(root) if i['lane'] == lane}
    mine, holders, live, participants = scope(root, events := [r for _, r in timeline if r.get('kind', '').startswith(('plan.', 'item.', 'seat.', 'pr.'))], taking=True)
    owned = any(r['item'] in mine for r in found)
    last = {ws.identity(r): n for n, (_, r) in enumerate(timeline) if (kind := r.get('kind', '')) not in ('day.ended', 'stop.reminded') and not (kind.startswith('seat.') and r.get('data', {}).get('role') == 'steward')}
    closed = {n for n in last.values() if timeline[n][1].get('kind') in ('day.closed', 'day.idle')}
    cutoff, since = ((ws.now() - delta).replace(microsecond=0) for delta in (datetime.timedelta(hours=STALE_HOURS), datetime.timedelta(days=7)))
    active = {who for who, n in last.items() if n not in closed and timeline[n][0] >= cutoff}
    mine.update(k for k, who in holders.items() if not owned and (not who or not checkpoint and who not in active))
    if not (work := [r for r in personal(root, found, book=events, mine=mine) if r['item'] in items]):
        return ''
    history = [(n, ws.identity(r), r, stamp) for n, (stamp, r) in enumerate(timeline) if (r.get('kind') == 'plan.pass' or r.get('kind') == 'prompt' and r.get('data', {}).get('answers')) and r.get('data', {}).get('lane', 'default') == lane]
    passes = {who: n for n, who, r, _ in history if r['kind'] == 'plan.pass'}
    previous = max((last.get(who, -1) for who in (participants | {w for _, w, _, _ in history}) - active - {caller}), default=-1)
    first = max((r for r in work if (not r['gaps'] or any(g['actionable'] for g in r['gaps'])) and (r['pr'] or items[r['item']].get('approved', True))
                 and r['item'].lower() not in live and (r.get('stale') or items[r['item']].get('host') != 'session' or not items[r['item']].get('session'))),
                key=lambda r: (bool(r['pr'] or r.get('stale')), rank(r)), default=None)
    if claim is not None and caller[1] and not owned and first:
        claim['claim'] = first['item']
    lines = ['Handover: ' + ('continue ' + clean(first['item'], len(first['item'])) if first else 'waiting') + ' (last session did not close)' * (previous > passes.get(caller, -1) and previous not in closed)]
    for r in work:
        gaps = [('[owner] ' if g['owner'] else '' if g['actionable'] else '[waiting] ') + clean(g['text']) for g in r['gaps']]
        lines.append(f'- {clean(r["item"], len(r["item"]))} {clean(r["title"], 120)} {clean(r["pr"] or "")}: ' + ('; '.join(gaps) or 'ready to merge'))
    lines += [f'Owner {clean(stamp.date())}: {clean(q)} -> {clean(a)}' for n, who, r, stamp in history if r['kind'] == 'prompt' and stamp >= since
              and (who == caller or who not in active) and n > passes.get(who, -1)
              and isinstance(given := r.get('data', {}).get('answers'), dict) for q, a in given.items() if a]
    note = '\n'.join(lines) + '\n'
    with contextlib.suppress(OSError):
        ws.atomic_write(Path(root) / ws.DIR / 'handover.md', note, root)
    return note

def clean(value, limit=2000):
    return ''.join(c if c.isprintable() else repr(c)[1:-1] for c in str(value)[:limit]) + ' [cut]' * (len(str(value)) > limit)

def digest(root, since=None):
    canary = ws.canary(root)
    url = re.compile(r'https?://[^\s<>]+')
    def cut(value, width=60):
        return value if len(value) <= width else value[:width-3] + '...'
    def line(title, reason, ref='', item='', prefix=''):
        title, reason, ref, item = (clean(' '.join(guards.mask(v, canary).split()), len(v)) for v in (title, reason, ref, item))
        prose = url.sub('', reason).strip()
        suffix = f' ({cut(item)})' if item else ''
        links = ([ref] if ref else []) + url.findall(reason)
        budget = 299 - len(prefix) - len(suffix) - min(40, len(prose))
        tail = ' '.join(links)
        while len(tail) > budget:
            links.remove(max(reversed(links), key=len))
            tail = ' '.join(links + ['see ' + cut(item or ref)])
        room = 299 - len(tail) - len(suffix) - len(prefix)
        result = prose[:room] if room < 43 else cut(prose, min(140, room))
        width = min(60, room - len(result) - 2)
        label = title if len(title) <= width else (title[:width-3].rpartition(' ')[0] or title[:width-3]) + '...' if width > 3 else ''
        return prefix + ' '.join(filter(None, (label + ':' if label and reason else label, result, tail))) + suffix
    ws.require(path := ws._cached(root, 'digest', '.lock'), 'unsafe digest lock')
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+', encoding='utf-8') as handle, ws._locked(handle):
        now, book = ws.now().replace(microsecond=0), ws.ledger(root)
        mine = scope(root, book)[0]
        key = [*ws.masked(root), plan.session_lane()] if mine is not None else []
        marks = [r['data'] for r in book if since is None and r.get('kind') == 'digest' and r.get('data', {}).get('scope') == key]
        prev = max(marks, key=lambda m: m.get('order', 0), default={})  # one sender assigns append order even across clock rollback
        start = when(since) if since is not None else when(prev.get('start')) or now - datetime.timedelta(days=1)
        ws.require(start, 'expected an ISO time')
        hour = datetime.timedelta(hours=1)
        lower = when(prev.get('lower')) or start
        items = {i['id']: i for i in plan.items(root)}
        repos = set(ws.config(root)['repos']) | {i['repo'] for i in items.values() if i.get('repo') and (i.get('status', 'open') == 'open' or (when(i.get('changed')) or now) >= lower)}
        seen = {h for mark in marks for h in mark['sent']}
        waits, stale, failed, merges = {}, {}, set(), {}
        for repo in sorted(repos):
            try:
                for pr in gh.merged_prs(repo, lower.astimezone(datetime.UTC).isoformat()):
                    ref = f'{repo}#{pr["number"]}'
                    if (token := ws._digest({'ref': ref})) not in seen and (mine is None or ('unplanned', ref) in mine or names(root, pr, repo) & {str(i).lower() for i in mine}):
                        title = re.sub(r'\[([^]]*)\]\([^)]*\)', r'\1', pr['title'])
                        merges[token] = (when(pr['mergedAt']), line(title, '', f'https://github.com/{repo}/pull/{pr["number"]}', prefix='Merged: '))
            except gh.GhError:
                failed.add(repo)
        entries = [(stamp, k, line) for k, (stamp, line) in merges.items()]
        started = {key for key, i in items.items() if i.get('job')}
        for r in book:
            d, kind = r.get('data', {}), r.get('kind')
            item = d.get('id') or d.get('item')
            result = (kind == 'item.done' or kind == 'item.open' and d.get('work')) and items.get(str(item), {}).get('kind') == 'run'
            if result or kind == 'seat.started' and d.get('role') == 'builder':
                started.add(item)
            if result and not (d.get('job') or d.get('registration')) and (mine is None or item in mine) and when(r['ts']) >= start and r['hash'] not in seen and (reason := d.get('reason', '').strip()):
                entries.append((when(r['ts']), r['hash'], line(items[item]['title'], reason, item=item)))
        rows = compute(root, digest={'waits': waits, 'failed': failed, 'started': started})
        waits = {k: (stamp, line('', question, link)) for k, (stamp, question, link) in waits.items()}
        visible = sorted(personal(root, rows, book=book, mine=mine), key=lambda r: (when(r.get('last')) or now, r.get('event', ''), r['item']))
        for r in {(r['pr'] or r['item'], r.get('delay')): r for r in visible}.values():
            item = r['item']
            reason = r.get('delay') or next((g['text'] for g in r['gaps'] if g['owner'] and g['text'] != 'awaiting plan approval'), '')
            if reason:
                link = 'https://github.com/' + r['pr'].replace('#', '/pull/') if r['pr'] else item
                token = ws._digest({'repo': items.get(item, {}).get('repo')}) + ws._digest({'alert': reason, 'ref': link, 'event': r.get('delay') and (r['last'], r['event'])})
                if r.get('delay'):
                    reason += f' ({r["event"]} {when(r["last"]).astimezone(datetime.UTC):%d %b %H:%M} UTC)'
                stamp = when(r.get('last') or items.get(item, {}).get('changed')) or now
                (stale if r.get('delay') else waits)[token] = (stamp, line(r['title'], reason, link if r['pr'] else cut(item)))
        if failed:
            waits['offline'] = (start, 'merges unknown')
        alerts = waits | stale
        old = set(prev.get('waits', []))
        unknown = {ws._digest({'repo': repo}) for repo in failed}
        kept = old & alerts.keys() | {k for k in old if k[:64] in unknown}
        groups = [entries] + [[(stamp, k, text) for k, (stamp, text) in group.items() if k not in old] for group in (waits, stale)]
        ordered = [e for turn in itertools.zip_longest(*(sorted(g, key=lambda e: e[0]) for g in groups)) for e in turn if e]
        shown = ordered[:12]
        if shown:
            note = '\n'.join(text for _, _, text in shown)
            print((note + (f'\n{len(ordered)-12} left out' if len(ordered) > 12 else '')).encode(encoding := getattr(sys.stdout, 'encoding', None) or 'utf-8', 'backslashreplace').decode(encoding), flush=True)
        if since is None and (shown or kept != old or not prev or now - when(prev['at']) >= hour):
            delivered = {h for _, h, _ in shown}
            bound = lower if failed else min([now - hour] + [merges[k][0] for k in merges.keys() - delivered])
            ws.record(root, 'digest', {'scope': key, 'start': start.isoformat(), 'at': now.isoformat(), 'lower': bound.isoformat(), 'order': len(marks)+1,
                                       'sent': sorted(delivered - alerts.keys()), 'waits': sorted(kept | (delivered & alerts.keys()))})
