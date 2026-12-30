"""The role agents, generated from the charters: the charters are the one source."""

import json
import re
import shlex
from pathlib import Path

DESCRIPTIONS = {'lead': 'Discovery, scope, tier and ranked candidates for a WUWEI plan pass.',
    'builder': 'Builds one WUWEI plan item test first in its own branch and worktree.',
    'shepherd': 'Owns WUWEI pull requests from raise to merge, with reviewers, threads, CI and conflicts.',
    'steward': 'Reads the WUWEI day at a checkpoint and writes the retro with the smallest rule changes.',
    'sentinel-arch': 'Independent WUWEI architecture gate for one item at one head.', 'sentinel-quality': 'Independent WUWEI quality gate for one item at one head.',
    'sentinel-security': 'Independent WUWEI security gate for one item at one head.', 'sentinel-goal': 'Independent WUWEI goal gate for one item at one head.'}
AUTHORING = {'lead', 'builder', 'shepherd', 'steward'}
# charters/planner.md "Model and effort": per role the default (''), the setting at a tier, on those paths, or for a conflict.
PATHS, CONFLICT = 'on risky, owner or contract paths', 'for a conflict where both sides changed logic'
TABLE = {'lead': {'': 'Opus 5.5 xhigh'}, 'sentinel-goal': {'': 'Sonnet 5.5 high', 'full': 'Opus 5.5 high', PATHS: 'Opus 5.5 high'},
         'sentinel-arch': {'': 'Opus 5.5 high'}, 'steward': {'': 'Opus 5.5 high'}, 'shepherd': {'': 'Sonnet 5.5 medium', CONFLICT: 'Opus 5.5 high'},
         'builder': {'': 'Opus 5.5 medium', 'light': 'Sonnet 5.5 medium', 'full': 'Opus 5.5 high', PATHS: 'Opus 5.5 high'},
         'sentinel-security': {'': 'Opus 5.5 high', 'full': 'Opus 5.5 xhigh', PATHS: 'Opus 5.5 xhigh'},
         'sentinel-quality': {'': 'Sonnet 5.5 high', 'full': 'Opus 5.5 high', PATHS: 'Opus 5.5 high'}}

def charter(plugin, role):
    charters = Path(plugin) / 'charters'
    parts = ['_common.md'] + (['_common-authoring.md'] if role in AUTHORING else ['_gate.md']) + [f'{role}.md']
    return '\n\n'.join((charters / part).read_text(encoding='utf-8').strip() for part in parts) + '\n'

def render(plugin, role, tools):
    name, effort = TABLE[role][''].rsplit(' ', 1)
    model = f'model: claude-{name.lower().replace(" ", "-").replace(".", "-")}\neffort: {effort}\n'
    return (f'---\nname: {role}\ndescription: {DESCRIPTIONS[role]}\ntools: {", ".join(tools)}\n{model}---\n\n'
            f'<!-- Generated from charters/ by wuwei agents build; edit the charters, not this file. -->\n\n{charter(plugin, role)}')

def codex_setting(role, models=None, tier='standard'):
    setting = (models or {}).get(f'{role} {tier}') or (models or {}).get(role) or TABLE[role].get(tier, TABLE[role][''])
    model, effort = setting.strip().rsplit(None, 1)
    family = model.lower().removeprefix('claude-').split()[0].split('-')[0]
    return {'opus': 'gpt-6.1-sol', 'sonnet': 'gpt-6-luna', 'haiku': 'gpt-6-luna', 'fable': 'gpt-6-astra'}.get(family, model), effort

def render_codex(plugin, role, models=None, tier='standard'):
    """Native defaults at standard unless a caller knows the item's tier."""
    path = (Path(plugin) / 'bin' / 'wuwei').as_posix()
    if re.search('[\x7f\ud800-\udfff]', path):  # json leaves these as they are, and TOML cannot hold them
        path = 'wuwei'
    body = (f"WUWEI command: {shlex.quote(path)}\n"
            "Use that command for wuwei in sh. If it moves, rerun wuwei init --codex from the new release.\n"
            "On Codex use exec_command for Bash, apply_patch for Write and Edit, spawn_agent for Agent, "
            "request_user_input for AskUserQuestion and send_message for SendMessage.\n\n" + charter(plugin, role))
    model, effort = codex_setting(role, models, tier)
    return ('# Generated from charters/ by wuwei init --codex; edit the charters, not this file.\n'
            f'name = {json.dumps(role)}\ndescription = {json.dumps(DESCRIPTIONS[role])}\n'
            f'model = {json.dumps(model)}\nmodel_reasoning_effort = {json.dumps(effort)}\n'
            f'developer_instructions = {json.dumps(body, ensure_ascii=False)}\n')

def grants(plugin):
    return json.loads((Path(plugin) / 'agents' / 'allowlist.json').read_text(encoding='utf-8'))

def build(plugin):
    for role, tools in grants(plugin).items():
        (Path(plugin) / 'agents' / f'{role}.md').write_text(render(plugin, role, tools), encoding='utf-8')

def stale(plugin):
    base = Path(plugin) / 'agents'
    return [role for role, tools in grants(plugin).items() if not (base / f'{role}.md').is_file()
            or (base / f'{role}.md').read_text(encoding='utf-8') != render(plugin, role, tools)]
