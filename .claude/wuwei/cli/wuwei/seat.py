"""Planner publication after a proved OpenCode join."""

import re
from pathlib import Path

from wuwei import guards, hook, verdict, ws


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
        if len(set(headers)) != len(headers) or re.search(r'^[ \t]*Verdict file:', text, re.MULTILINE | re.IGNORECASE):
            return 'duplicate header or verdict file directive'
        canary = ws.canary(root)
        if guards.mask(text, canary) != text:
            return 'unmasked verdict'
        body = text.encode()

        def save(parsed, probes):
            if any(parsed[k] != admitted[k] for k in ('repo', 'pr', 'head')):
                return 'repository, PR or head differs from admission'
            if hook.missing_quotes(root, item, probes, admitted['acceptance']):
                return 'missing acceptance quote under Probes'
            stem = f'{gate}-{admitted["head"][:7]}'
            prior = set()
            for n in range(1, 999):
                name = stem + (f'-{n}' if n > 1 else '') + '.md'
                if rel == f'{ws.DIR}/verdicts/{item}/{name}':
                    break
                prior.add(name)
            else:
                return 'unexpected verdict path'
            if any(r['data'].get('path') == rel for r in ws.rows(root, 'attest')):
                return 'path already attested'
            ws.publish(root, Path(root) / rel, body, prior)

        problem = hook._finish(root, {'agent_id': admitted['agent']}, role, item, 'opencode', rel, body, lambda: 'a fresh job', save)
        if problem:
            return guards.mask(problem, canary).splitlines()[0][:300]
    except FileExistsError:
        return 'verdict path already occupied'
    except OSError:
        return 'cannot safely write or read back verdict'
    except (KeyError, TypeError, ValueError, AttributeError):
        return 'verdict target, acceptance or path differs from admission'
