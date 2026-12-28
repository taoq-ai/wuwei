"""The plan as a view to approve (#990): one picture and one short question, from the same rows."""

import datetime, decimal, re
from html import escape
from pathlib import Path
from string import Template

from wuwei import plan, ws

FORMULA = {'wsjf': 'WSJF: (value + time + risk) / size', 'rice': 'RICE: reach x impact x confidence / effort'}

def goals(root):
    """{G-n: (outcome, date, limits)} from goals.md, keys in any case."""
    path = Path(root) / ws.DIR / 'goals.md'
    try:
        text = path.read_text(encoding='utf-8') if path.is_file() else ''
    except UnicodeDecodeError:  # not UTF-8: no goals, so auto-approve approves nothing and no plan action crashes (#1291)
        text = ''
    found = {}
    for block in re.split(r'^## ', text, flags=re.M)[1:]:
        name = block.split('\n', 1)[0].strip()
        field = lambda key: (re.search(rf'^{key}:[ \t]*(.+)$', block, re.M | re.I) or [None, ''])[1].strip()  # noqa: E731
        found[name] = (field('outcome'), field('date'), re.findall(r'^Limit:(.*)$', block, re.M | re.I))
    return found

def goal_status(root, book=None):  # ([(G-n, date) to ask], [G-n met]); the latest goal.met ruling counts while goals.md holds its Outcome (#975)
    said = {(g.get('goal'), g.get('outcome')): (g.get('approved'), r['ts'][:10]) for r in (ws.ledger(root) if book is None else book) if r.get('kind') == 'ruling' and (g := r['data']).get('kind') == 'goal.met'}
    seen = [(n, d, *said.get((n, o), (False, ''))) for n, (o, d, _) in ((k.upper(), v) for k, v in goals(root).items()) if re.fullmatch(r'G-[0-9]+', n)]
    return ([(n, d) for n, d, met, day in seen if not met and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', d) and day < d < ws.today()],
            [n for n, _, met, _ in seen if met])

def queued(root, rows, known):  # plan.save writes score order. Count existing approvals first, even after a rescore.
    held = {}
    if 'auto-approve' in ws.config(root)['allow'] and any(v[2] for v in known.values()):
        met = goal_status(root)[1]
        for goal, (_, _, limits) in known.items():
            if limits and goal.upper() not in met:
                group = [i for i in rows if i.get('status', 'open') == 'open' and str(i.get('goal') or '').upper() == goal.upper()]
                raw = ', '.join(limits).strip()
                cap = int(min(decimal.Decimal(raw), len(group))) if re.fullmatch('[0-9]+', raw) else None
                waiting = [i['id'] for i in group if not i.get('approved')]
                held.update(dict.fromkeys(waiting[max(0, (cap or 0) - len(group) + len(waiting)):],
                                          f'queued: goal limit {cap}' if cap is not None else f'queued: {goal} invalid Limit: {raw}'))
    return held

def _size(item):
    scores = item.get('scores') or {}
    return scores.get('size', 0) if item.get('framework', 'wsjf') == 'wsjf' else scores.get('effort', 0)

def _ai(root, effort):  # (value, detail): open size points x seat wall-clock per merged size point, builders and gates, 28 days
    done, at = {i['id'].lower(): _size(i) for i in plan.items(root) if i.get('status') == 'done' and str(i.get('reason', '')).startswith('merged as ')}, datetime.datetime.fromisoformat
    stop, since = {r['data'].get('agent'): r['ts'] for r in reversed(ws.rows(root, 'seat.stopped'))}, (ws.now() - datetime.timedelta(days=28)).isoformat(timespec='seconds')  # a seat's first stop
    spans = [(k, (at(stop[a]) - at(r['ts'])).total_seconds() / 3600) for r in ws.rows(root, 'seat.started') if r['ts'] >= since and (k := str(r['data'].get('item')).lower()) in done and isinstance(a := r['data'].get('agent'), str) and a in stop]
    n, rate = len(seen := {k for k, _ in spans}), sum(h for _, h in spans) / (sum(done[k] for k in seen) or 1)
    return ('unmeasured', f'{n} merged items') if n < 5 else (f'{effort * rate:.1f} h', f'{rate:.2f} h per size point, n={n} merged items')

def render(root):
    """(page, summary, line): the HTML page, a markdown summary of 30 lines or fewer, the question's line."""
    framework = ws.config(root)['prioritisation']
    known = goals(root)
    open_items = [i for i in plan.items(root) if i.get('status', 'open') == 'open']
    groups, held = {}, queued(root, open_items, known)
    for item in open_items:
        groups.setdefault(item.get('goal') or 'unplanned', []).append(item)
    planned = [g for g in groups if g != 'unplanned']
    effort = sum(_size(i) for i in open_items)
    unit = 'build hours (1 size point = 1 h)' if framework == 'wsjf' else 'seat-days of effort'
    line = (f'{len(open_items)} items on {len(planned)} goals' + (f' and {len(groups["unplanned"])} unplanned' if 'unplanned' in groups else '')
            + f', about {effort:g} {unit}; the plan is shown above, digest {plan.digest(open_items)}.')
    ai = _ai(root, effort)
    tiles = [(FORMULA[framework], 'ranking'), (f'{effort:g}', unit), (ai[0], f'AI estimate ({ai[1]})'), (str(len(open_items)), 'open items'),
             (str(sum(1 for i in open_items if not i.get('approved') and i['id'] not in held)), 'awaiting approval')]
    cards, summary = [], [f'**Plan** ({FORMULA[framework]}): {line.split("; the plan")[0]}', f'AI estimate: {ai[0]} ({ai[1]})', '']
    for goal in sorted(groups, key=lambda g: (g == 'unplanned', g)):
        outcome, date, _ = known.get(goal, ('', '', []))
        rows = sorted(groups[goal], key=lambda i: -(i.get('score') or 0))
        cells = ''.join(f'<tr><td>{escape(i["id"])}</td><td>{escape(i["title"] + plan.lane_label(i))}{plan.warning(i)}</td><td>{escape(i.get("tier") or "")}</td>'
                        f'<td>{(i.get("score") or 0):g}</td><td class="opt">{_size(i):g}</td>' f'<td class="opt">{escape(i.get("repo") or "")}</td>'
                        f'<td class="opt">{"approved" if i.get("approved") else escape(held.get(i["id"], "new"))}</td></tr>' for i in rows)
        cards.append(f'<div class="goal"><h3>{escape(goal)} {escape(outcome)}</h3>' + (f'<small>due {escape(date)}</small>' if date else '')
                     + '<table><colgroup><col class="id"><col class="t"><col class="n"><col class="n"><col class="n opt">'
                     '<col class="r opt"><col class="n opt"></colgroup><tr><th>Item</th><th>Title</th><th>Tier</th>'
                     f'<th>Score</th><th class="opt">Size</th><th class="opt">Repo</th><th class="opt">State</th></tr>' f'{cells}</table></div>')
        summary += [f'{goal} {outcome}'.strip(), '| Item | Title | Tier | Score |', '|---|---|---|---|']
        summary += [f'| {i["id"]} | {i["title"][:50]}{plan.lane_label(i)}{plan.warning(i)} | {i.get("tier") or ""} | {(i.get("score") or 0):g} |' for i in rows]
    if len(summary) > 30:
        summary = summary[:29] + [f'and {len(summary) - 29} more lines in .wuwei/plan.html']
    body = ''.join(f'<div class="tile"><b>{escape(value)}</b><span>{escape(label)}</span></div>' for value, label in tiles)
    page = Template(Path(__file__).with_name('plan.html').read_text(encoding='utf-8'))
    return page.substitute(tiles=body, cards=''.join(cards)), '\n'.join(summary), line
