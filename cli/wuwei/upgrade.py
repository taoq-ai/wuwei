"""Bring a 0.34 workspace to 1.0 in place: the config shape, the goals, the open items with their
PRs, the latest proposal, and the gate verdicts as attestations. Idempotent; it says what it moved."""

import hashlib, re, tomllib
from pathlib import Path

from wuwei import evidence, plan, ws
from wuwei.verdict import GATES

def _days(root):
    days = Path(root) / ws.DIR / 'days'
    return sorted((d for d in days.iterdir() if d.is_dir() and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', d.name)), reverse=True) if days.is_dir() else []

def review_channel(root):
    """0.34's [shepherd] review_channel, from the config or an earlier upgrade's backup, as a standards line."""
    backup = Path(root) / ws.DIR / 'config.0x.toml'
    old = tomllib.loads(backup.read_text(encoding='utf-8')) if backup.is_file() else ws.raw_config(root)
    channel = (old.get('shepherd') or {}).get('review_channel') if isinstance(old.get('shepherd'), dict) else None
    if not isinstance(channel, str) or not channel.strip() or evidence.review_place(root):
        return []
    path = Path(root) / ws.DIR / 'standards.md'
    text = path.read_text(encoding='utf-8') if path.is_file() else '# Standards\n'
    ws.atomic_write(path, text.rstrip('\n') + f'\n\nReview requests: {channel.strip()}\n', root)
    return [f'standards: Review requests: {channel.strip()} (from the 0.34 review_channel)']

def config(root):
    if not (gone := ws.retired(root)):
        return []
    backup = Path(root) / ws.DIR / 'config.0x.toml'
    if not backup.exists():
        ws.atomic_write(backup, (backup.parent / 'config.toml').read_bytes(), root)
    ws.write_config(root, ws.config(root))
    return ['config: rewritten to the seven keys (the old file is .wuwei/config.0x.toml); retired: ' + ', '.join(gone)]

def goals(root):
    target = Path(root) / ws.DIR / 'goals.md'
    if target.is_file() and re.search(r'^(Outcome|outcome):[ \t]*\S', target.read_text(encoding='utf-8'), re.M):
        return []
    sources = [d / 'goals.md' for d in _days(root)] + [Path(root) / ws.DIR / 'memory' / 'goals.md']
    for found in filter(Path.is_file, sources):
        with ws.reading(found):
            text = found.read_text(encoding='utf-8')
        if text.strip():
            ws.atomic_write(target, text, root)
            return [f'goals: copied from {found.relative_to(root)}']
    return []

def _item(item_id, title, row, framework, why, prs=(), approved=False):
    keys = ('value', 'time_criticality', 'risk_reduction', 'job_size') if framework == 'wsjf' else plan.FIELDS['rice']
    old = row.get('score') if isinstance(row.get('score'), dict) else {}
    scores = dict(zip(plan.FIELDS.get(framework, plan.FIELDS['rice']), (old[k] for k in keys))) if old.keys() >= set(keys) else {}
    return {'id': item_id, 'title': title, 'goal': row.get('goal') or 'unplanned', 'repo': row.get('repo', ''),
            'tier': row.get('tier') if row.get('tier') in plan.TIERS else 'standard', 'status': 'open',
            'framework': framework, 'scores': scores, 'score': 0, 'why': why, 'added': ws.today(), 'prs': list(prs), 'approved': approved}

def _add(root, item):
    with ws.reading(plan._path(root)), plan.lock(root) as rows:
        if any(r['id'].lower() == item['id'].lower() for r in rows):
            return 0
        plan.save(root, rows + [item])
    ws.record(root, 'item.added', {'id': item['id'], 'goal': item['goal'], 'repo': item['repo'], 'imported': True})
    return 1

def items(root):
    framework, found = ws.config(root)['prioritisation'], []
    path = next((d / 'state.json' for d in _days(root) if (d / 'state.json').is_file()), None)
    with ws.reading(path):
        state = path and ws.read_json(path) or {}
        for name, row in (state.get('items') or {}).items():
            if not isinstance(row, dict) or row.get('phase') in ('merged', 'parked') or row.get('status') == 'done':
                continue
            title = (row.get('approved_as') or name).split(';')[0].strip() or name
            found.append(_item(name, title, row, framework, 'imported from 0.34; rescore at the next pass',
                               [row['pr']] if isinstance(row.get('pr'), str) else (), approved=True))
    path = next((p for d in _days(root) for p in sorted(d.glob('lead*.json'), reverse=True)), None)
    with ws.reading(path):
        lead = path and ws.read_json(path)
        for row in lead.get('candidates', []) if isinstance(lead, dict) else lead if isinstance(lead, list) else []:
            if isinstance(row, dict) and isinstance(row.get('id'), str):
                found.append(_item(row['id'], row.get('title') or row.get('scope') or row['id'], row, framework, 'imported from the 0.34 proposal'))
    moved = sum(_add(root, item) for item in found)
    return [f'plan: imported {moved} open items from 0.34'] if moved else []

def verdicts(root):
    ids = sorted((i['id'] for i in plan.items(root)), key=len, reverse=True)
    done = {row['data'].get('path') for row in ws.rows(root, 'attest')}
    moved = 0
    for day in sorted(_days(root)):
        for path in sorted((day / 'decisions').glob('gate-*.md')):
            relative = str(path.relative_to(root))
            text = path.read_text(encoding='utf-8', errors='replace')
            verdict = re.search(r'^Verdict:\s*(PASS|FIX|ESCALATE|PARK)\b', text, re.M)
            head = re.search(r'^Head:\s*([0-9a-f]{7,40})\b', text, re.M | re.I)
            gate = next((g for g in GATES if re.search(rf'(^|-){g}(-|$)', path.stem.lower())), None)
            item = next((i for i in ids if i.lower() in path.stem.lower()), None)
            if relative in done or not (verdict and head and gate and item):
                continue
            ws.record(root, 'attest', {'path': relative, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                                       'gate': gate, 'item': item, 'head': head[1].lower(), 'verdict': verdict[1], 'imported': True, 'role': f'sentinel-{gate}'})
            moved += 1
    return [f'verdicts: imported {moved} verdicts from 0.34 as attestations'] if moved else []

def run(root):
    fresh = not ws.ledger(root)  # a real 0.34 upgrade: a workspace with a ledger takes no day decision a seat could plant
    return review_channel(root) + config(root) + goals(root) + items(root) + (verdicts(root) if fresh else [])
