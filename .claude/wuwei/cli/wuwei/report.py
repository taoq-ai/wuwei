"""The day report, the close checkpoint and the DORA keys, all read from the ledger, traces and the code host."""

from collections import Counter
import contextlib, datetime, hashlib, re, statistics
from pathlib import Path

from wuwei import board, evidence, gh, plan, view, ws

def _repos(root):
    return sorted(set(ws.config(root)['repos']) | {i['repo'] for i in plan.items(root) if i.get('repo')})

def day(root, date=None, found=None):
    date = date or ws.local_day()  # the day wuwei close names (day-end)
    out = [f'# WUWEI report {date}', '']
    rows = lambda kind: ws.rows(root, kind, date)  # noqa: E731
    done = rows('item.done')
    out += ['## Plan', f'Plan passes: {len(rows("plan.pass"))}. Checkpoints: {sum(len(rows(kind)) for kind in ws.MARKS)}. '
            f'Done today: {len(done)}. Parked today: {len(parked := rows("item.parked"))}.']
    out += [f'- parked {r["data"]["id"]}: {r["data"].get("reason", "")}' for r in parked]
    out += [f'Met goals: {", ".join(view.goal_status(root)[1]) or "none"}.']
    out += since_checkpoint(root, date)
    out += ['', '## Board', board.text(board.compute(root) if found is None else found, root), '', '## Merges']
    checked = {r['data'].get('pr'): r['data'].get('delegated', False) for r in ws.rows(root, 'merge.checked')}
    start = datetime.datetime.fromisoformat(date).astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')  # local midnight
    for repo in _repos(root):
        try:
            merged = [pr for pr in gh.merged_prs(repo, start) if ws.day_of(pr.get('mergedAt')) == date]
        except gh.GhError as exc:
            out.append(f'- {repo}: unmeasured ({exc})')
            continue
        for pr in merged:
            ref = f'{repo}#{pr["number"]}'
            out.append(f"- {ref} merged under GitHub's rules" if checked.get(ref) else f'- {ref} merged through WUWEI\'s check' if ref in checked else f'- {ref} merged without WUWEI reading its evidence (an exception for the retro)')
    for r in rows('merge.checked'):  # an owner path the gates carried is its own line (owner-review-scope)
        carried = [t for t in r['data'].get('process') or () if t.startswith('owner_paths carried by the gates')]
        rest = [t for t in r['data'].get('process') or () if t not in carried]
        out += [f'- {r["data"]["pr"]} merged on {t}' for t in carried] + ([f'- {r["data"]["pr"]} merged with process gaps: {"; ".join(rest)}'] if rest else [])
    refused = rows('refused')
    out += ['', '## Doors', f'Refused: {len(refused)} (questions sent back to the model: '
            f'{sum(r["data"].get("tool") == "AskUserQuestion" for r in refused)}). '
            f'Asked the owner (infrastructure): {len(rows("asked"))}. Notes: {len(rows("note"))}. ' f'Stop reminders: {len(rows("stop.reminded"))}.']
    reasons = Counter(str(r['data'].get('reason') or '?').splitlines()[0][:100] for r in refused)
    out += [f'- {n} x {reason}' for reason, n in reasons.most_common(8)]
    replies = [i for i in plan.items(root) if i.get('kind') == 'reply']
    now = ws.now().isoformat(timespec='seconds')
    still = [i for i in replies if i.get('status') == 'open']
    took = sorted(_hours(r['ts'], d['ts']) * 60 for r in rows('reply.owed') for d in done if d['data'].get('id') == r['data']['id'])
    out += ['', '## Replies', f'Replies: {len(rows("reply.owed"))} owed today, {len(took)} closed, {len(still)} open, '
            f'{sum(1 for i in still if i["due"] < now)} overdue' + (f'; median response {statistics.median(took):.0f} min.' if took else '.')]
    prompts = rows('prompt')
    out += ['', '## Owner', f'Owner prompts: {len(prompts)}.']
    out += [f'- {q}' for r in prompts for q in r['data'].get('questions', [])]
    out += ['', '## Auto-approved'] + [f'- {r["ts"][11:16]} UTC: {", ".join(r["data"]["items"])} ({r["data"].get("line")})' for r in rows('plan.approved') if r['data'].get('auto')]
    stops = Counter(r['data'].get('role') for r in rows('seat.stopped'))
    verdicts = Counter(f'{r["data"].get("gate")} {r["data"].get("verdict")}' for r in rows('attest'))
    out += ['', '## Seats and gates', 'Seats: ' + (', '.join(f'{k} {v}' for k, v in sorted(stops.items())) or 'none') + '.',
            'Verdicts: ' + (', '.join(f'{k} {v}' for k, v in sorted(verdicts.items())) or 'none') + '.',
            f'Verdicts missing after a reminder: {len(rows("verdict.missing"))}.']
    given = [(g, a, f, (m := re.match(r'([\w:-]+)\s*([+-]):', f)) and f'{m[1]} {m[2]}') for g, a, _, f in dict.fromkeys((d.get('role'), d.get('agent'), ws.identity(r), f)
             for r in rows('seat.stopped') for d in [r['data']] for f in d.get('feedback') or ())]  # a twice-stopped seat once
    out += ['Feedback: ' + (', '.join(f'{k} {n}' for k, n in Counter(s or 'unnamed' for *_, s in given).most_common()) or 'none') + '.']
    out += [f'- {g} ({str(a or "?")[:12]}) on {f}' for g, a, f, s in given if s and s.endswith('-')][:10]
    traces = ws.traces(root, date)
    tools = Counter(t.get('tool') for t in traces)
    out += ['', '## Telemetry', f'Tool calls: {len(traces)}; outward (MCP) calls: ' f'{sum(n for k, n in tools.items() if str(k).startswith("mcp__"))}.',
            'Top tools: ' + (', '.join(f'{k} {v}' for k, v in tools.most_common(8)) or 'none') + '.', f'Hook errors: {len(rows("hook.error"))}.']
    out += learning(root)
    broken = ws.verify(root)
    out += ['', 'Ledger: intact' if not broken else f'Ledger: broken at {", ".join(broken)}', '']
    return '\n'.join(out)

def since_checkpoint(root, date):
    """What changed since the day's last checkpoint, so a second close reads as a diff."""
    rows = ws.ledger(root)
    if not (marks := [i for i, row in enumerate(rows) if row.get('kind') in ws.MARKS and ws.day_of(row.get('ts')) == date]):
        return []
    after = Counter(row['kind'] for row in rows[marks[-1] + 1:] if row.get('kind') != 'day.idle')
    return ['', f'## Since the last checkpoint ({rows[marks[-1]]["ts"][11:16]} UTC)',
            ', '.join(f'{kind} {n}' for kind, n in sorted(after.items())) or 'nothing recorded']

def learning(root):
    """What the shipped work teaches: escapes traced to their gates, gate yield, cost, autonomy, a sample."""
    out, attests, escaped = ['', '## Learning'], ws.rows(root, 'attest'), set()
    since = (ws.now() - datetime.timedelta(days=28)).date().isoformat()
    week = (ws.now() - datetime.timedelta(days=7)).isoformat()
    for repo in _repos(root):
        try:
            merged = gh.merged_prs(repo, since)
            unplanned = [pr for pr in gh.open_prs(repo) if evidence.item_for(root, pr, repo) is None]
        except gh.GhError as exc:
            out.append(f'- {repo}: unmeasured ({exc})')
            continue
        for pr in merged:  # a finding written after the merge: the gate ran too late (#1050)
            late = [f'{r["data"]["gate"]} {r["data"]["verdict"]}' for r in attests if r['data'].get('verdict') != 'PASS'
                    and r['data'].get('pr', '').lower() == f'{repo}#{pr["number"]}'.lower() and r['ts'][:19] > pr['mergedAt'][:19]]
            out += [f'- escaped (post-merge): {repo}#{pr["number"]} merged before {", ".join(late)}'] if late else []
        titles = {pr['title']: pr for pr in merged}
        for revert in (pr for pr in merged if pr['title'].startswith('Revert "')):
            if original := titles.get(revert['title'][8:].rstrip('"')):
                ref = f'{repo}#{original["number"]}'
                passing = [r['data'] for r in attests if r['data'].get('pr') == ref and r['data'].get('verdict') == 'PASS']
                escaped.update(d['agent'] for d in passing if d.get('agent'))
                passed = [f'{d["gate"]} ({d.get("confidence") or "?"})' for d in passing]
                out.append(f'- escaped: {ref} reverted by #{revert["number"]}; it passed: {", ".join(passed) or "no gate"}')
        spent = evidence.budget(root, repo)
        if spent['cfr'] is not None:
            out.append(f'- {repo}: change failure rate {spent["cfr"]:.0%} over 28 days ({spent["merged"]} merges; '
                       + ('tiers raised one step)' if spent['raised'] else 'tiers as planned)'))
        out += [f'- Unplanned: {repo}#{pr["number"]} {pr["title"]}' for pr in unplanned[:10]]
        if recent := sorted((pr for pr in merged if pr['mergedAt'] >= week), key=lambda pr: pr['number']):
            pick = int(hashlib.sha256(f'{ws.now().isocalendar()[:2]}{repo}'.encode()).hexdigest(), 16) % len(recent)
            out.append(f'- Sample for you this week: {repo}#{recent[pick]["number"]} (read its evidence comment)')
    for gate in sorted({r['data'].get('gate') for r in attests if r['data'].get('gate')}):
        rows = [r for r in attests if r['data'].get('gate') == gate]
        fixes = sum(1 for r in rows if r['data'].get('verdict') == 'FIX')
        out.append(f'- gate yield {gate}: {len(rows)} verdicts, {fixes} FIX ({fixes / len(rows):.0%})')
    spent = Counter()
    for row in ws.rows(root, 'seat.stopped'):
        spent[row['data'].get('role')] += row['data'].get('tokens') or 0
    out.append('- tokens by role: ' + (', '.join(f'{k} {v}' for k, v in sorted(spent.items()) if v) or 'unmeasured'))
    started, key = [r['data'] for r in ws.rows(root, 'seat.started')], lambda d: ' '.join(str(d.get(k, 'unrecorded')) for k in ('role', 'model', 'effort')) + (
        f" (requested: {d.get('asked', 'unrecorded')} {d.get('effort', 'unrecorded')}; resolved child: {d.get('model', 'unmeasured')}; "
        f"launching parent turn: {d.get('turn_model', 'unmeasured')} {d.get('turn_effort', 'unmeasured')}; fork policy: {d['fork_policy']})" if 'fork_policy' in d else '')
    tokens = {r['data'].get('agent'): r['data'].get('tokens') or 0 for r in ws.rows(root, 'seat.stopped')}
    for group in sorted({key(d) for d in started}):  # each seat by the model that ran and the effort asked for
        seats = [d for d in started if key(d) == group]
        ids = {d.get('agent') for d in seats}
        out.append(f'- seat {group}: {len(seats)} launches, {sum(r["data"].get("blocking", int(r["data"].get("verdict") != "PASS")) for r in attests if r["data"].get("agent") in ids)} '
                   f'blocking findings, {len(ids & escaped)} escapes, {sum(tokens.get(a, 0) for a in ids)} tokens')
    gated = Counter((str(d['item']).lower(), d.get('role')) for d in started if d.get('item') and str(d.get('role')).startswith('sentinel-'))
    rounds = [max(n for (i, _), n in gated.items() if i == item) - 1 for item in {i for i, _ in gated}]  # an item's gate set, on any model
    merged = {i['id'].lower() for i in plan.items(root) if i.get('status') == 'done' and str(i.get('reason', '')).startswith('merged as ')}
    shipped = [d for d in started if str(d.get('item')).lower() in merged]  # the board marks an item done this way once its PR merges
    gone = [d for d in started if d.get('departed') == 'yes']  # a row from before the field, or a Codex launch, is unmeasured
    out += [f'- fix rounds per item: {sum(rounds) / len(rounds):.1f} over {len(rounds)} gated items' if rounds else '- fix rounds per item: unmeasured',
            f'- tokens per merged item: {sum(tokens.get(d.get("agent"), 0) for d in shipped) / len(n := {str(d["item"]).lower() for d in shipped}):.0f} over {len(n)} items' if shipped else '- tokens per merged item: unmeasured',
            f'- departures from the model table: {sum(1 for d in gone if d.get("reason"))} with a Model reason: line, {sum(1 for d in gone if not d.get("reason"))} without, over {len(gone)} departures ({sum(1 for d in started if d.get("departed") not in ("yes", "no"))} launches unmeasured)']
    if unrecorded := sum(1 for d in started if {'unrecorded', 'unmeasured'} & {d.get('model', 'unrecorded'), d.get('effort', 'unrecorded')}):
        out.append(f'- model or effort unrecorded on {unrecorded} launches')
    out += [f'- exception: {d["pr"]} at {d["head"]}: {d["gap"]}' for d in (row['data'] for row in ws.rows(root, 'ruling'))
            if d.get('kind') == 'exception' and d.get('approved')]
    return out

@contextlib.contextmanager
def publication(root, wait):
    ws.require(lock := ws._cached(root, 'checkpoint', '.lock'), '.wuwei/cache is a link')
    lock.parent.mkdir(exist_ok=True)
    with lock.open('a+') as handle, contextlib.ExitStack() as stack:
        try:
            stack.enter_context(ws._locked(handle, wait=wait))
        except OSError:
            if wait:
                raise
            yield False
        else:
            yield True

def snapshot(root):
    return [{'item': i['id'], 'title': i['title'], 'pr': None, 'gaps': [evidence.gap('local plan snapshot')]}
            for i in plan.items(root) if i.get('status', 'open') == 'open']

def close(root, auto=None):
    """Only a manual close reconciles the board and hands work over."""
    path = Path(root) / ws.DIR / 'days' / (date := ws.local_day()) / 'report.md'
    if auto is not None:  # caller holds publication, the background steward reads the full daily reports
        lines = [f'# WUWEI report {date}', '', '## Landed since the last checkpoint',
                 *(f'- {r["ts"]} {r["data"]["id"]}' for r in auto), '', '## Board', board.text(snapshot(root), root)]
        ws.atomic_write(path, '\n'.join(lines) + '\n', root)
    else:
        with publication(root, wait=True):
            ws.atomic_write(path, day(root, date, found := board.compute(root)).encode('utf-8', 'backslashreplace'))
            board.handover(root, ws.ledger(root), checkpoint=True, found=found)
            ws.record(root, 'day.closed', {'report': str(path.relative_to(root)), 'lane': plan.session_lane()})
    return path

def _hours(start, end):
    return (datetime.datetime.fromisoformat(end) - datetime.datetime.fromisoformat(start)).total_seconds() / 3600

def dora(root, window=28, today=None):
    end = datetime.date.fromisoformat(today or ws.today())
    since = (end - datetime.timedelta(days=window)).isoformat()
    table = {}
    for repo in _repos(root):
        try:
            merged = gh.merged_prs(repo, since)
            deploys = gh.deployments(repo, since)
            source = 'deployments' if deploys else 'releases'
            deploys = deploys or [r for r in gh.pages(f'repos/{repo}/releases', stop=lambda r: (r.get('created_at') or '') < since)
                                  if (r.get('published_at') or '') >= since]
            failed, restored = evidence.failures(repo, merged, deploys)
        except gh.GhError as exc:
            table[repo] = {'unmeasured': str(exc)}
            continue
        table[repo] = {'lead_time_hours': round(statistics.median(_hours(pr['createdAt'], pr['mergedAt']) for pr in merged), 1)
            if merged else 'unmeasured', 'deploys': len(deploys), 'deploy_source': source, 'merged': len(merged),
            'change_failure_rate': round(min(failed / len(merged), 1), 2) if merged else 'unmeasured',
            'time_to_restore': round(statistics.median(_hours(*r) for r in restored), 1) if restored else 'unmeasured'}
    return table
