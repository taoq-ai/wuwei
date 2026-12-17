"""Recorded audits: a PR's code-host answers, the workspace and the clock, kept so a later version
can be held to the same answer (golden tests from real days)."""

import json, shutil
from pathlib import Path

from wuwei import evidence, gh, ws

KEEP = {'config.toml', 'plan.json', 'ledger.jsonl', 'ledger', 'verdicts'}

def record(root, repo, number, directory):
    source, copy = Path(root) / ws.DIR, Path(directory) / 'workspace'
    shutil.copytree(source, copy / ws.DIR, dirs_exist_ok=True,
                    ignore=lambda path, names: set(names) - KEEP if Path(path) == source else set())
    calls, real = {}, gh.run

    def recording(args, timeout=30):
        try:
            calls[json.dumps(args)] = {'out': real(args, timeout)}
        except gh.GhError as exc:
            calls[json.dumps(args)] = {'error': str(exc)}
            raise
        return calls[json.dumps(args)]['out']
    gh.run = recording
    try:
        found = evidence.check(copy, repo, number)[0]
    finally:
        gh.run = real
    shutil.rmtree(copy / ws.DIR / 'cache', ignore_errors=True)
    case = {'repo': repo, 'number': number, 'now': ws.now().isoformat(), 'gh': calls, 'expected': found}
    (Path(directory) / 'case.json').write_text(json.dumps(case, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return found
