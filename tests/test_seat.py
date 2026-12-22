import json

import pytest
from wuwei import setup, ws
from wuwei.seat import profile

PRIMARY = ('builder', 'sentinel-arch', 'sentinel-quality', 'sentinel-security', 'sentinel-goal')
# Reference box rules, in evaluation order.
RULES = [
    {'action': '*', 'resource': '*', 'effect': 'deny'},
    {'action': 'read', 'resource': '*', 'effect': 'allow'},
    {'action': 'glob', 'resource': '*', 'effect': 'allow'},
    {'action': 'grep', 'resource': '*', 'effect': 'allow'},
    {'action': 'shell', 'resource': '*', 'effect': 'allow'},
]
WORK = [
    {'action': 'external_directory', 'resource': '/tmp/work', 'effect': 'allow'},
    {'action': 'external_directory', 'resource': '/tmp/work/*', 'effect': 'allow'},
]


@pytest.mark.parametrize('role', PRIMARY)
def test_box_profile(role):
    config = profile(ws.PLUGIN, role)
    rules = RULES if role == 'builder' else RULES + WORK
    system = config['agents'][role]['system']
    assert config == {
        'default_agent': role, 'permissions': rules,
        'agents': {role: {'mode': 'primary', 'description': role, 'permissions': rules, 'system': system}},
    }
    assert 'wuwei plan show' not in system and 'SubagentHandback' not in system
    assert '## Evidence' in system
    if role == 'builder':
        assert 'Commit locally' in system and 'git push' not in system and 'gh pr create' not in system
        assert '## Before handoff' in system
    else:
        assert 'final text verdict' in system and 'Verdict file:' not in system
        assert 'git archive <sha>' in system and 'On a delta' in system and 'Verdict: PASS' in system
        assert (ws.PLUGIN / 'charters' / f'{role}.md').read_text().strip() in system
    config['permissions'].clear()
    assert profile(ws.PLUGIN, role)['permissions'] == rules


@pytest.mark.parametrize('role', ['lead', 'sentinel-other', 'unknown'])
def test_only_primaries(role):
    with pytest.raises(ValueError, match='unknown seat role'):
        profile(ws.PLUGIN, role)


@pytest.mark.parametrize('role', ['builder', 'sentinel-goal'])
@pytest.mark.parametrize('change', ['Read', 'Glob', 'Grep', 'Bash', '+Read', '+Task', '+Edit', 'null', 'object'])
def test_reviewed_grants(tmp_path, role, change):
    plugin = setup.vendor(tmp_path) / 'wuwei'
    path = plugin / 'agents/allowlist.json'
    grants = json.loads(path.read_text())
    if change == 'null':
        grants[role][0] = None
    elif change == 'object':
        grants[role] = dict.fromkeys(grants[role])
    elif change.startswith('+'):
        grants[role].append(change[1:])
    else:
        grants[role].remove(change)
    path.write_text(json.dumps(grants))
    with pytest.raises(ValueError):
        profile(plugin, role)


def test_installed_charter(tmp_path):
    plugin = setup.vendor(tmp_path) / 'wuwei'
    with (plugin / 'charters/builder.md').open('a') as charter:
        charter.write('\nExtra check.\n')
    assert 'Extra check.' in profile(plugin, 'builder')['agents']['builder']['system']


def test_native_charter_bytes():
    from wuwei import agents
    for role, tools in json.loads((ws.PLUGIN / 'agents/allowlist.json').read_text()).items():
        native = (ws.PLUGIN / 'agents' / f'{role}.md').read_bytes()
        assert agents.render(ws.PLUGIN, role, tools).encode() == native
        body = native.split(b'-->\n\n', 1)[1]
        assert agents.render_codex(ws.PLUGIN, role).encode().endswith(b"developer_instructions = '''\n" + body + b"'''\n")
        assert agents.charter(ws.PLUGIN, role).encode() == body
