"""The plan: goal-linked items, ranked by WSJF or RICE. The plan file is the day's contract."""

import contextlib, datetime, decimal, json, os, random, re, threading
from pathlib import Path

from wuwei import ws

FIB = (1, 2, 3, 5, 8, 13, 20)
FIELDS = {'wsjf': ('value', 'time', 'risk', 'size'), 'rice': ('reach', 'impact', 'confidence', 'effort')}
TIERS = ('light', 'smart', 'standard', 'full')
CLASSES = ('expedite', 'fixed-date', 'standard', 'intangible')  # Kanban classes of service, most urgent first
SHOWN = ('title', 'goal', 'repo', 'tier', 'promise', 'acceptance')  # what an owner approves of an item: a change to one asks again (#1349)
HOSTS = ('agent', 'session')  # where an item's builder runs: an Agent-tool seat here, or its own session; gates always here
_held = threading.local()  # the handle this thread holds the plan lock with (lock); closed once it lets go
def _path(root):
    return Path(root) / ws.DIR / 'plan.json'
def checked(rows):
    ws.require(isinstance(rows, list) and all(isinstance(row, dict) and isinstance(row.get('id'), str) for row in rows), 'expected a list of plan items with string item IDs')
    return rows
def parse(data):
    doc = json.loads(data.decode('utf-8') if isinstance(data, bytes) else data)
    return checked(doc.get('items') if isinstance(doc, dict) else None)
def items(root, strict=False):  # strict, for a writer: a plan.json present but unreadable raises, so it is never replaced
    try:
        return [{'lane': 'default', **row} for row in parse(_path(root).read_bytes())]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if strict and not isinstance(exc, FileNotFoundError):  # only a missing file starts an empty plan
            raise ValueError(f'{_path(root)} is not a readable plan ({exc}); fix or restore it, nothing written') from exc
        return []

@contextlib.contextmanager
def lock(root, wait=True):  # the rows, for one plan writer at a time from this read through the replace (#1351); no network call under it
    if (held := getattr(_held, 'handle', None)) and not held.closed:  # a nested writer (followup's add) goes on under it
        yield items(root, strict=True)
        return
    if (path := ws._cached(root, 'plan', '.lock')) is None:
        raise ValueError(f'{Path(root) / ws.DIR / "cache"} is a link; nothing written')
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+', encoding='utf-8') as _held.handle, ws._locked(_held.handle, wait=wait):
        yield items(root, strict=True)
def find(root, item_id, strict=False):
    return next((item for item in items(root, strict) if item.get('id', '').lower() == str(item_id).lower()), None)
def session_lane():
    return os.environ.get('WUWEI_LANE') or 'default'
def lane_label(item):
    return f' [lane {lane}]' if (lane := item.get('lane', 'default')) != 'default' else ''
def names_item(row):  # elsewhere data.id is a tool call or a question
    return row.get('kind', '').startswith(('item.', 'reply.'))
def lane_problem(item):
    if item and item['lane'] != session_lane():
        return f'item {item["id"]} belongs to lane {item["lane"]}, this session works lane {session_lane()}'
def acceptance(item):
    entries = item.get('acceptance')
    return [line.strip() for entry in entries if isinstance(entry, str) for line in entry.splitlines() if line.strip()] if isinstance(entries, list) else []
def missing(item):
    promise = item.get('promise')
    return ', '.join(k for k, present in [('promise', isinstance(promise, str) and promise.strip()), ('acceptance', acceptance(item))] if not present)
def builder_problem(item_id, item):
    if item.get('status', 'open') != 'open':
        return f'{item_id} is {item["status"]}, not open ({item.get("reason") or "no reason"}). Use wuwei plan restore {item_id}.'
    if fields := missing(item):
        return f'item {item_id} missing {fields} in the plan. Run wuwei plan add {item_id} ... --promise "<outcome>" --accept "<measurable result>"'
def warning(item):
    return f' [missing {fields}]' if item.get('approved') and (fields := missing(item)) else ''
def delay(framework, scores):  # the cost of delay: the score's numerator
    if framework == 'wsjf':
        if bad := [k for k in FIELDS['wsjf'] if scores.get(k) not in FIB]:
            raise ValueError(f'WSJF scores use 1, 2, 3, 5, 8, 13, 20: check {", ".join(bad)}')
        return scores['value'] + scores['time'] + scores['risk']
    if missing := [k for k in FIELDS['rice'] if not isinstance(scores.get(k), (int, float)) or scores[k] <= 0]:
        raise ValueError(f'RICE needs positive {", ".join(missing)}')
    return scores['reach'] * scores['impact'] * scores['confidence']
def score(framework, scores, waiting=0):
    return round((delay(framework, scores) + waiting) / scores['size' if framework == 'wsjf' else 'effort'], 2)
def cost(item, rows, days=None):
    """Age WSJF time by one step per day in progress and add the delay cost of open waiters. Keep the stored score off scale."""
    def aged(row):
        found, step = dict(row.get('scores') or {}), (days or {}).get(row['id'], 0)
        if row.get('framework', 'wsjf') == 'wsjf' and found.get('time') in FIB:
            found['time'] = FIB[min(FIB.index(found['time']) + step, len(FIB) - 1)]
        return found
    with contextlib.suppress(ValueError, KeyError, TypeError):
        waiting = sum(delay(r.get('framework', 'wsjf'), aged(r)) for r in rows
                      if r.get('status') == 'open' and item['id'].lower() in {str(a).lower() for a in r.get('after') or ()})
        return score(item.get('framework', 'wsjf'), aged(item), waiting)
    return item.get('score', 0)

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

def limits(root, known):
    limited = {g.upper(): ', '.join(values).strip() for g, (_, _, values) in known.items() if values}
    if not limited or 'auto-approve' not in ws.config(root)['allow']:
        return {}
    return {g: limited[g] for g in limited.keys() - goal_status(root)[1]}
def queued(root, rows, known=None):  # plan.save writes score order. Count existing approvals first, even after a rescore.
    held = {}
    for goal, raw in limits(root, goals(root) if known is None else known).items():
        group = [i for i in rows if i.get('status', 'open') == 'open' and str(i.get('goal') or '').upper() == goal]
        cap = int(min(decimal.Decimal(raw), len(group))) if re.fullmatch('[0-9]+', raw) else None
        waiting = [i['id'] for i in group if cap is None or not i.get('approved')]
        held.update(dict.fromkeys(waiting[max(0, (cap or 0) - len(group) + len(waiting)):],
                                  f'queued: goal limit {cap}' if cap is not None else f'queued: {goal} invalid Limit: {raw}'))
    return held

def save(root, rows):
    old = {o.get('id'): o for o in items(root, strict=True)}
    for r in checked(rows):
        was = old.get(r['id'], {})
        if r.get('approved') and r.get('status') == 'open' and was.get('status', 'open') != 'open' and str(r.get('goal')).upper() in limits(root, goals(root)):
            r['approved'] = False
        if r.get('changed') == was.get('changed') and {**r, 'score': 0} != {**was, 'score': 0}:  # a derived score alone is no edit
            r['changed'] = ws.now().isoformat()
    _write(root, rows)
def _write(root, rows):  # sync keeps the original stamps, even for items from before stamps
    for row in rows:
        row.setdefault('lane', 'default')
        row['score'] = cost(row, rows) if row.get('scores') else row.get('score', 0)
    rows.sort(key=lambda item: (item.get('status') != 'open', -item.get('score', 0)))
    ws.atomic_write(_path(root), json.dumps({'items': rows}, indent=1) + '\n', root)
def merge(root, data):  # another clone's plan.json merged into this one by item id: the newer change to each item wins, this clone's on a tie
    with contextlib.suppress(OSError, ValueError, TypeError, KeyError, AttributeError), lock(root) as rows:
        return _write(root, list({r['id']: r for r in sorted(parse(data) + rows, key=lambda r: r.get('changed') or '')}.values())) or True
def expedite(rows, item_id):  # at most one expedite item is in progress (open)
    if other := next((r['id'] for r in rows if r.get('class') == 'expedite' and r.get('status') == 'open' and r['id'].lower() != str(item_id).lower()), None):
        raise ValueError(f'{other} is already expedite: at most one expedite item is in progress; free the slot with '
                         f'wuwei plan done {other} --reason "<what finished it>", or wuwei plan park {other} --reason "<why it waits>"')

# The names a lead may give its scores, mapped to the framework's own.
ALIASES = {'business_value': 'value', 'user_business_value': 'value', 'time_criticality': 'time',
           'risk_reduction': 'risk', 'opportunity_enablement': 'risk', 'job_size': 'size'}

def add(root, item_id, title, goal, repo, tier, scores, why='', promise='', acceptance=(), prs=(), domain='', in_doubt=False, cls=None, after=(), host='agent', lane=None, link='', refused=None):
    with lock(root) as rows:
        ws.require(tier in TIERS and cls in (None, *CLASSES), f'tier must be one of {", ".join(TIERS)}; a class of service one of {", ".join(CLASSES)}')
        ws.require(host in HOSTS, f'host must be one of {", ".join(HOSTS)}, not {host!r}')
        ws.require(not domain or re.fullmatch(r'(clear|complicated|complex):[ \t]*\S.*', domain), f'domain must read "clear|complicated|complex: <one line of evidence>", not {domain!r}')
        item = next((row for row in rows if row.get('id', '').lower() == str(item_id).lower()), None)
        ws.require(isinstance(link, str), 'link must be a string')
        def refuse(message):
            ws.require(refused is not None, message)
            refused.append(' '.join(message.splitlines()))
        if link and (other := next((r for r in rows if r is not item and r.get('link') and r['link'].rstrip('/') == link.rstrip('/')), None)):
            return refuse(f'{item_id}: link already used by {other["id"]} ({other.get("status", "open")}): {other.get("reason") or "no reason"}')
        parked = (item or {}).get('status') == 'parked'
        not parked and (cls or (item or {}).get('class')) == 'expedite' and expedite(rows, item_id)
        after, waits = [after] if isinstance(after, str) else list(after), {r['id'].lower(): r.get('after') or () for r in rows}
        def reaches(a, seen):  # a is this item or waits on it through the stored after lists; each id is walked once (a merged cycle)
            key = str(a).lower()
            return key == str(item_id).lower() or key not in seen and not seen.add(key) and any(reaches(b, seen) for b in waits.get(key, ()))
        if missing := [a for a in after if find(root, a) is None or reaches(a, set())]:
            return refuse(f'{item_id}: {", ".join(missing)} is not in the plan, or is this item or waits on it: a wait never closes a cycle')
        framework = ws.config(root)['prioritisation']
        scores = {ALIASES.get(k, k): v for k, v in scores.items()}
        fields = {'title': title, 'goal': goal, 'repo': repo, 'tier': tier, 'framework': framework, 'scores': scores, 'score': score(framework, scores), 'why': why, 'promise': promise,
                  'acceptance': list(acceptance), 'prs': list(prs), 'domain': domain, 'in_doubt': bool(in_doubt), 'class': cls, 'after': [find(root, a)['id'] for a in after], 'host': host, 'lane': lane, **({'link': link} if link else {})}
        kind = 'item.updated' if item is not None else 'item.added'
        if item is not None:
            item['approved'] = bool(item.get('approved')) and not any(fields[k] and fields[k] != item.get(k) for k in SHOWN)  # approved as shown, not as changed
            item.update({k: v for k, v in fields.items() if v or k in ('scores', 'score', 'tier')}, status='parked' if parked else 'open', prs=list(dict.fromkeys(item.get('prs', []) + fields['prs'])))  # PRs linked before stay
        else:
            item = {'id': item_id, **fields, 'lane': lane or session_lane(), 'status': 'open', 'added': ws.today(), 'approved': False}
            rows.append(item)
        save(root, rows)
        ws.record(root, kind, {k: item[k] for k in ('id', 'goal', 'repo', 'tier', 'score')} | {'lane': session_lane()})
        return item

def add_from(root, path, lane=None, refused=None):  # the lead's list or {"candidates": [...]}
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    rows = data.get('candidates') if isinstance(data, dict) else data
    ws.require(isinstance(rows, list) and all(isinstance(c, dict) and c.get('id') and c.get('title') for c in rows), f'{path}: expected a list or {{"candidates": [{{"id", "title", ...}}]}}; nothing added')
    ws.require(all(isinstance(c.get('lane', ''), str) for c in checked(rows)), f'{path}: each candidate lane must be a string, nothing added')
    errors = [] if refused is None else refused
    added = [add(root, c['id'], c['title'], c.get('goal', ''), c.get('repo') or c.get('repository', ''), c.get('tier', 'smart'),
                c.get('scores') or {k: c[k] for k in (*FIELDS['wsjf'], *FIELDS['rice'], *ALIASES) if k in c}, c.get('why', ''), c.get('promise', ''),
                c.get('acceptance') or c.get('scenarios') or c.get('accept') or (), (), c.get('domain', ''), c.get('in_doubt'),
                c.get('class'), c.get('after') or (), c.get('host') or 'agent', lane or c.get('lane'), c.get('link', ''), errors) for c in rows]
    ws.require(refused is not None or not errors, '\n'.join(errors))
    return list(filter(None, added))

def mark(root, item_id, status, reason='', *, sent_at=None, **fields):
    with lock(root) as rows:
        if (item := next((row for row in rows if row['id'].lower() == item_id.lower()), None)) is None:
            raise ValueError(f'{item_id} is not in the plan')
        if item.get('kind') == 'reply' and item.get('item'):
            ws.require('kind' not in fields and (status == 'open' or status == 'done' and sent_at is not None),
                       f'{item_id} needs a timed reply in its thread after {item["item"]} finishes')
            if 'readback' in fields and item.get('status') != 'open':
                return None
            if status == 'done':
                finish = finishes(rows, ws.ledger(root)).get(item['item'])
                if not finish or sent_at <= finish or item.get('status') != 'open':
                    return None
        if ('job' in fields or 'session' in fields) and (problem := lane_problem(item)):
            raise ValueError(problem)
        if (fields.get('job') or fields.get('kind') == 'run' and item.get('status') == 'parked') and (problem := builder_problem(item_id, item)):
            raise ValueError(problem)
        status == 'open' != item.get('status') and item.get('class') == 'expedite' and expedite(rows, item['id'])  # a restore starts it
        item.update(fields, status=status, reason=reason)
        save(root, rows)
        ws.record(root, f'item.{status}', {'id': item['id'], 'reason': reason, **({'job': True} if 'job' in fields else {'registration': True} if 'session' in fields else {}), **({'work': True, 'lane': session_lane()} if fields.keys() & {'session', 'kind', 'job'} else {})})
        return item
def _fresh(prefix, rows):  # a random number not in the plan, never the next free one: two clones never pick one id before a sync (#1353)
    return next(i for i in iter(lambda: f'{prefix}-{random.randrange(1, 10 ** 6)}', None) if i not in {row['id'] for row in rows})
def followup(root, title, repo, goal, why):
    """A small item the process owes itself, such as closing an accepted exception."""
    with lock(root) as rows:
        scores = {'value': 3, 'time': 3, 'risk': 5, 'size': 1} if ws.config(root)['prioritisation'] == 'wsjf' else {'reach': 1, 'impact': 1, 'confidence': 1, 'effort': 0.5}
        item = add(root, _fresh('X', rows), title, goal, repo, 'light', scores, why)
        save(root, [{**r, 'approved': True} if r['id'] == item['id'] else r for r in items(root, strict=True)])  # the owner accepted the exception
        return item
def digest(rows):  # the open items an Approve would approve, as a plan question shows them (#1349)
    return ws._digest({'shown': {str(r.get('id')): [r.get(k) for k in SHOWN] for r in rows if r.get('status', 'open') == 'open' and not r.get('approved')}})[:12]
def approve(root, answer, line='', goals=(), shown=None):
    """The owner approved every open item, None when shown (its question's digest) is no longer the plan's; with the view line, auto-approve did, for waiting items on goals (#1291)."""
    with lock(root) as rows:
        if shown not in (None, digest(rows)):
            return None
        held = queued(root, rows) if line else {}
        ids = [row['id'] for row in rows if row.get('status', 'open') == 'open' and not (line and (row['id'] in held or row.get('approved') or str(row.get('goal') or '').upper() not in goals))]
        [row.update(approved=True) for row in rows if row['id'] in ids]
        if ids or not line:
            save(root, rows)
            ws.record(root, 'plan.approved', {'items': ids, 'answer': answer, **({'auto': True, 'line': line} if line else {})})
        return ids

def when(text, local=False):  # ISO dates without an offset default to UTC except local reply deadlines
    try:
        found = datetime.datetime.fromisoformat(str(text).replace('Z', '+00:00'))
    except ValueError:
        return None
    return found.astimezone() if local else found if found.tzinfo else found.replace(tzinfo=datetime.timezone.utc)

def finishes(rows, book):
    """Terminal items and the first ledger time in their current state. An edit is not a transition."""
    terminal = {i['id']: i['status'] for i in rows if i.get('status') in ('done', 'merged', 'parked', 'dropped')}
    times = dict.fromkeys(terminal)
    for row in book:
        key = row.get('data', {}).get('id')
        if not isinstance(key, str) or key not in terminal:
            continue
        kind = row.get('kind')
        if kind == 'item.' + terminal[key]:
            if times[key] is None:
                times[key] = row.get('ts', '')
        elif kind in ('item.open', 'item.done', 'item.merged', 'item.parked', 'item.dropped') or kind == 'item.updated' and terminal[key] != 'parked':
            times[key] = None
    return {key: when(stamp) for key, stamp in times.items()}

def result(reply, finished):
    target = reply['item']
    text = f'due a result for {target}' if target in finished else f'waiting on {target}'
    if target in finished and not finished[target]:
        text += '; missing finish time in the ledger'
    if reply.get('readback'):
        text += '; missing send time or receipt, check the thread before retrying'
    return text

def owe(root, where, what, who, within='4h', due=None, item=None):
    """One open reply per thread and optional plan item."""
    with lock(root) as rows:
        link = {}
        if item is not None:
            target = next((r for r in rows if r['id'].lower() == item.lower()), None)
            ws.require(item.strip() and target, f'{item!r} is not in the plan')
            link['item'] = target['id']
        if found := next((r for r in rows if r.get('kind') == 'reply' and r.get('status') == 'open' and r['where'] == where and r.get('item') == link.get('item')), None):
            return found
        due = due or (ws.now() + datetime.timedelta(**{{'m': 'minutes', 'h': 'hours', 'd': 'days'}[within[-1]]: int(within[:-1])})).isoformat(timespec='seconds')
        item = {'id': _fresh('R', rows), 'kind': 'reply', 'lane': session_lane(), 'title': what, 'where': where, 'who': who, 'due': due, 'status': 'open', 'score': 0, 'approved': True,
                **link, 'added': ws.today(), 'opened': ws.now().isoformat(timespec='seconds')}
        save(root, rows + [item])
        ws.record(root, 'reply.owed', {'id': item['id'], 'where': where, 'who': who, 'due': due, **link})
        return item
