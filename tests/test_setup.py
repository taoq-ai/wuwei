import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from wuwei import agents, setup, ws

PLUGIN = Path(__file__).resolve().parents[1]


def test_pre_tool_use_receives_every_tool(tmp_path):
    for path in (PLUGIN / 'hooks/hooks.json', PLUGIN / '.claude/settings.json', setup.merge_settings(tmp_path, cloud=True)):
        entries = json.loads(path.read_text(encoding='utf-8'))['hooks']['PreToolUse']
        assert any('matcher' not in entry and any('wuwei hook PreToolUse' in h['command'] for h in entry['hooks']) for entry in entries)


def test_init_creates_the_workspace_and_merges_harness_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: 'acme/app')
    settings = tmp_path / '.claude' / 'settings.json'
    settings.parent.mkdir()
    settings.write_text(json.dumps({'permissions': {'allow': ['mcp__slack'], 'deny': ['Bash(rm -rf /:*)']}, 'model': 'x'}))
    setup.init(tmp_path)
    data = json.loads(settings.read_text())
    assert data['model'] == 'x' and data['permissions']['allow'][0] == 'mcp__slack'
    assert 'Bash(git:*)' in data['permissions']['allow']
    assert 'Bash(rm -rf /:*)' in data['permissions']['deny']
    assert 'Bash(git push --force:*)' in data['permissions']['deny']
    assert 'Bash(terraform apply:*)' in data['permissions']['ask']
    assert ws.config(tmp_path)['repos'] == ['acme/app']
    assert (tmp_path / ws.DIR / 'canary').read_text().startswith('wuwei-canary-')
    setup.init(tmp_path)
    again = json.loads(settings.read_text())
    assert again['permissions']['deny'].count('Bash(git push --force:*)') == 1


def test_the_generated_agents_match_the_charters():
    assert agents.stale(PLUGIN) == []


@pytest.mark.parametrize('role', ['sentinel-arch', 'sentinel-goal', 'sentinel-quality', 'sentinel-security'])
def test_every_gate_carries_the_worktree_write_mutant_and_stub_rules(role):
    text = ' '.join((PLUGIN / 'agents' / f'{role}.md').read_text().split())
    for rule in ('check out, reset or build in the main worktree', 'with the Write tool, never a shell heredoc',
                 'Re-run every mutant you list as surviving', 'with a stub program on PATH',
                 '<owner/repo> alone before its draft PR exists'):
        assert rule in text, (role, rule)


def _flat(path):
    return ' '.join((PLUGIN / path).read_text().split())


GUARD_RULES = ('generated combinatorial probe', 'under real bash', 'with a stub program on PATH',
               'how many commands were generated', 'how many really ran the door program', 'the holes',
               're-runs it and adds a class for each hole it finds',
               "When a change to guard parsing makes more commands unreadable or rewrites the guard's parser",
               'the checks that do not rely on door words (the program names and paths a guard matches',
               'written by code (json.dumps or a Python literal), never typed into a shell')


def test_the_guard_probe_rules_are_this_repository_lessons_in_agents_md():
    text = _flat('AGENTS.md')
    for rule in GUARD_RULES:
        assert rule in text, rule


@pytest.mark.parametrize('role', ['builder', 'sentinel-arch', 'sentinel-goal', 'sentinel-quality', 'sentinel-security'])
def test_a_generic_charter_names_the_repository_process_for_parser_probes_not_this_repository(role):
    text = _flat(f'agents/{role}.md')
    assert "the repository's own process names" in text, role
    for lesson in ('routes.json', 'guards.py', 'hook.py', 'generated combinatorial probe'):
        assert lesson not in text, (role, lesson)


def test_equivalence_needs_a_differential_probe_with_0_differences():
    text = _flat('agents/sentinel-quality.md')
    assert ('equivalent or deletable only after a generated differential probe between the head and '
            'the change shows 0 differences') in text
    assert 'a surviving mutant alone is reported as untested, `[low] blocks: no`' in text
    assert 'A mutant that is equivalent' not in text


@pytest.mark.parametrize('gate', ['arch', 'goal', 'quality', 'security'])
def test_a_standards_line_adds_checks_and_the_gate_rules_alone_decide_what_blocks(gate):
    """#1213: a standards line saying an untested guard is a blocking finding met rule 3, and gates split."""
    assert 'Standards lines add checks; rules 3 and 5 alone decide what blocks.' in _flat(f'agents/sentinel-{gate}.md')
    assert 'Without one it is a note; a trust-boundary security finding still blocks.' in _flat(f'agents/sentinel-{gate}.md')
    assert 'A standards line names what to check, never when a finding blocks' in _flat('agents/steward.md')


def test_the_planner_forwards_the_verdicts_for_one_head_together():
    text = _flat('charters/planner.md')
    assert ('every gate verdict for a head goes to the builder together, once the last gate for that '
            'head returns') in text
    assert 'the builder starts fixing only then' in text


def test_the_steward_files_a_repository_lesson_in_its_standards_and_a_seat_lesson_as_a_proposal():
    text = _flat('charters/steward.md')
    assert "a lesson about one repository's code goes in `.wuwei/standards.md` as a line that names that repository" in text
    assert 'A lesson that fits both is a charter proposal' in text
    assert 'a lesson about how seats work in any repository is a charter proposal for the retro' in text


def test_every_agent_has_its_reviewed_tool_grant():
    allow = json.loads((PLUGIN / 'agents' / 'allowlist.json').read_text())
    for role, tools in allow.items():
        text = (PLUGIN / 'agents' / f'{role}.md').read_text()
        assert f'tools: {", ".join(tools)}\n' in text


def test_no_runtime_module_imports_outside_the_standard_library():
    import ast
    import sys
    for path in (PLUGIN / 'cli' / 'wuwei').glob('*.py'):
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module else [])
            for name in names:
                top = name.split('.')[0]
                assert top == 'wuwei' or top in sys.stdlib_module_names, (path.name, name)


def test_the_runtime_holds_its_size_budget():
    forwarders = list((PLUGIN / 'hooks').rglob('*.js'))
    assert len(forwarders) <= 1
    lines = sum(len(path.read_text().splitlines()) for path in [*(PLUGIN / 'cli' / 'wuwei').glob('*.py'), *forwarders])
    assert lines <= 6600, f'{lines} runtime lines: the constitution budget is 6600'


def test_the_runtime_reads_numbers_in_ascii_digits_only():
    found = []
    for path in sorted((PLUGIN / 'cli' / 'wuwei').glob('*.py')):
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if '\\d' in line or re.search(r'(?<!\.isascii\(\) and )\b\w+\.isdigit\(', line):
                found.append(f'{path.name}:{number}')
    assert found == []


def test_hooks_json_routes_every_event_to_the_cli():
    hooks = json.loads((PLUGIN / 'hooks' / 'hooks.json').read_text())['hooks']
    assert set(hooks) == {'SessionStart', 'PreToolUse', 'PostToolUse', 'SubagentStop', 'Stop'}
    for event, entries in hooks.items():
        assert entries[0]['hooks'][0]['command'] == f'"${{CLAUDE_PLUGIN_ROOT}}"/bin/wuwei hook {event}'


def test_agent_front_matter_has_no_bare_colon_in_a_value():
    for path in (PLUGIN / 'agents').glob('*.md'):
        front = path.read_text().split('---\n')[1]
        for line in front.splitlines():
            key, _, value = line.partition(': ')
            assert ': ' not in value, f'{path.name}: "{line}" is not valid YAML front matter'


def test_the_ziran_baseline_records_the_reviewed_grants():
    baseline = json.loads((PLUGIN / 'agents' / 'ziran-baseline.json').read_text())
    allow = json.loads((PLUGIN / 'agents' / 'allowlist.json').read_text())
    assert {name: sorted(agent['tools']) for name, agent in baseline['agents'].items()} == {
        name: sorted(tools) for name, tools in allow.items()}


def test_the_hero_matches_its_generator():
    import importlib.util
    spec = importlib.util.spec_from_file_location('hero', PLUGIN / 'scripts' / 'build-hero.py')
    hero = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hero)
    for name, palette in hero.PAL.items():
        assert (PLUGIN / 'docs' / 'site' / 'assets' / f'hero-{name}.svg').read_text(encoding='utf-8') == hero.svg(palette), name


def test_one_module_holds_the_plugin_path_and_its_version_and_dead_definitions_are_gone():
    texts = {path.name: path.read_text() for path in (PLUGIN / 'cli' / 'wuwei').glob('*.py')}
    assert [name for name, text in texts.items() if 'Path(__file__).resolve().parents[2]' in text] == ['ws.py']
    assert sum(text.count("'plugin.json'") for text in texts.values()) == 1
    assert not [name for name, text in texts.items() if re.search(r'^CONFIDENCE =|def _confidence\(', text, re.M)]
    assert ws.version() == json.loads((PLUGIN / '.claude-plugin' / 'plugin.json').read_text())['version']


def test_version_is_the_plugin_version(capsys):
    from wuwei import __main__ as cli
    assert cli.main(['--version']) == 0
    assert capsys.readouterr().out.strip() == json.loads((PLUGIN / '.claude-plugin' / 'plugin.json').read_text())['version']


def test_init_cloud_vendors_the_plugin_into_the_repository(tmp_path, monkeypatch):
    import os
    import subprocess
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: None)
    setup.init(tmp_path, cloud=True)
    setup.init(tmp_path, cloud=True)
    claude = tmp_path / '.claude'
    cli = claude / 'wuwei' / 'bin' / 'wuwei'
    assert os.access(cli, os.X_OK) and (claude / 'wuwei' / 'charters' / '_common.md').is_file()
    assert (claude / 'skills' / 'wuwei-run' / 'SKILL.md').is_file() and (claude / 'agents' / 'builder.md').is_file()
    assert not list((claude / 'wuwei').rglob('__pycache__'))
    assert (claude / 'wuwei' / '.gitignore').read_text() == '__pycache__/\n'  # running the copy leaves none to commit
    hooks = json.loads((claude / 'settings.json').read_text())['hooks']
    for event in ('SessionStart', 'PreToolUse', 'PostToolUse', 'SubagentStop', 'Stop'):
        assert [h['hooks'][0]['command'] for h in hooks[event]] == [f'"$CLAUDE_PROJECT_DIR"/.claude/wuwei/bin/wuwei hook {event}']
    assert (tmp_path / ws.DIR / '.gitignore').read_text().splitlines()[-1] == '*'
    version = json.loads((PLUGIN / '.claude-plugin' / 'plugin.json').read_text())['version']
    assert subprocess.run(['sh', str(cli), '--version'], capture_output=True, text=True).stdout.strip() == version
    payload = json.dumps({'cwd': str(tmp_path)})
    env = {k: v for k, v in os.environ.items() if k != 'CLAUDE_CODE_REMOTE'}
    run = lambda env: subprocess.run(['sh', str(cli), 'hook', 'SessionStart'], input=payload, capture_output=True,
                                     text=True, env=env, cwd=tmp_path).stdout
    assert run(env) == ''  # on a machine, the installed plugin serves; the vendored copy stays quiet
    assert 'WUWEI' in run({**env, 'CLAUDE_CODE_REMOTE': 'true'})


COMMIT_TYPES = ('feat', 'fix', 'perf', 'revert', 'docs', 'refactor', 'test', 'build', 'ci', 'chore', 'style')


def test_every_commit_type_on_main_has_a_visible_changelog_section():
    """release-please hides docs, refactor, chore, test, ci, build and style by default, so a release
    PR silently drops those commits from its notes. The owner wants every commit on main listed."""
    config = json.loads((PLUGIN / 'release-please-config.json').read_text())
    sections = {s['type']: s for s in config['packages']['.'].get('changelog-sections', [])}
    for kind in COMMIT_TYPES:
        assert kind in sections, f'{kind} has no changelog section: its commits vanish from the release notes'
        assert not sections[kind].get('hidden'), f'{kind} is hidden from the release notes'
        assert sections[kind].get('section'), kind


def test_release_please_is_not_pinned_to_a_version_already_released():
    config = json.loads((PLUGIN / 'release-please-config.json').read_text())
    released = json.loads((PLUGIN / '.release-please-manifest.json').read_text())
    for path, package in config['packages'].items():
        assert package.get('release-as') != released.get(path), (
            f'release-as {package["release-as"]} is already released: remove it, or every release stays there')


def _files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}


def vendored_drift(repository):
    """The paths under repository/.claude/ that differ from what setup.vendor() writes from the tree."""
    import tempfile
    with tempfile.TemporaryDirectory() as fresh:
        want, have = _files(setup.vendor(fresh)), _files(repository / '.claude')
    owned = ('wuwei/',) + tuple(f'skills/{skill.name}/' for skill in (PLUGIN / 'skills').iterdir())
    extra = {path for path in have if path.startswith(owned) and path not in want}
    return sorted({path for path in want if have.get(path) != want[path]} | extra)


def test_the_vendored_plugin_matches_the_tree_it_was_copied_from():
    drift = vendored_drift(PLUGIN)
    assert drift == [], f'.claude/ lags the tree in {drift}: run setup.vendor() (wuwei init --cloud) and commit .claude/'


def test_the_drift_check_names_a_changed_vendored_file(tmp_path):
    setup.vendor(tmp_path)
    assert vendored_drift(tmp_path) == []
    (tmp_path / '.claude' / 'wuwei' / 'cli' / 'wuwei' / 'gh.py').write_text('# stale\n')
    (tmp_path / '.claude' / 'wuwei' / 'cli' / 'wuwei' / 'gone.py').write_text('# removed upstream\n')
    (tmp_path / '.claude' / 'agents' / 'builder.md').unlink()
    (tmp_path / '.claude' / 'agents' / 'mine.md').write_text('a project agent stays\n')
    (tmp_path / '.claude' / 'skills' / 'mine').mkdir()
    (tmp_path / '.claude' / 'skills' / 'mine' / 'SKILL.md').write_text('a project skill stays\n')
    (tmp_path / '.claude' / 'wuwei' / 'cli' / 'wuwei' / '__pycache__').mkdir()
    (tmp_path / '.claude' / 'wuwei' / 'cli' / 'wuwei' / '__pycache__' / 'gh.cpython-311.pyc').write_bytes(b'x')
    assert vendored_drift(tmp_path) == ['agents/builder.md', 'wuwei/cli/wuwei/gh.py', 'wuwei/cli/wuwei/gone.py']


def test_release_please_bumps_the_vendored_plugin_version_with_the_root():
    files = json.loads((PLUGIN / 'release-please-config.json').read_text())['packages']['.']['extra-files']
    bumped = {entry['path'] for entry in files if entry.get('type') == 'json' and entry.get('jsonpath') == '$.version'}
    assert {'.claude-plugin/plugin.json', '.claude/wuwei/.claude-plugin/plugin.json'} <= bumped
    version = lambda path: json.loads((PLUGIN / path).read_text())['version']  # noqa: E731
    assert version('.claude/wuwei/.claude-plugin/plugin.json') == version('.claude-plugin/plugin.json')


def test_doctor_reads_the_code_host_as_wuwei_does_and_says_when_no_hook_fired(tmp_path, monkeypatch):
    from wuwei import gh, hook
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: 'acme/app')

    def cloud_gh(args, timeout=30):  # a cloud session: the proxy token fails auth status, REST works
        if args[:2] == ['auth', 'status']:
            raise gh.GhError('The token in GH_TOKEN is invalid.')
        return [] if '/rules/' in args[1] else 'main'
    monkeypatch.setattr(setup.gh, 'run', cloud_gh)
    setup.init(tmp_path)
    ws.set_config(tmp_path, 'repos', 'acme/app')
    rows = {name: (status, detail) for name, status, detail in setup.doctor(tmp_path)}
    assert rows['gh'] == ('ok', 'reads acme/app')
    assert rows['hooks'][0] == 'warn' and 'no hook fired in the last 2 minutes' in rows['hooks'][1]
    hook.pre_tool(tmp_path, {'tool_name': 'Read', 'tool_input': {}})
    assert {name: status for name, status, _ in setup.doctor(tmp_path)}['hooks'] == 'ok'


def test_init_adds_admin_merge_deny_even_with_admin_merge_in_allow(tmp_path):
    (tmp_path / ws.DIR).mkdir()
    ws.set_config(tmp_path, 'allow', 'admin-merge')
    setup.init(tmp_path, codex=True)
    settings = tmp_path / '.claude' / 'settings.json'
    assert 'Bash(gh pr merge --admin:*)' in json.loads(settings.read_text())['permissions']['deny']
    assert '"--admin"' in (tmp_path / '.codex' / 'rules' / 'wuwei.rules').read_text()


def test_doctor_hooks_is_ok_only_when_pre_tool_fired_in_the_last_two_minutes(tmp_path, monkeypatch):
    import datetime
    from wuwei import hook
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: None)
    monkeypatch.setattr(setup.gh, 'run', lambda args, timeout=30: '')
    hooks = lambda: {name: (status, detail) for name, status, detail in setup.doctor(tmp_path)}['hooks']  # noqa: E731
    setup.init(tmp_path)
    for kind in ('refused', 'prompt', 'seat.started'):  # hook rows from earlier today say nothing about now
        ws.record(tmp_path, kind, {})
    status, detail = hooks()
    assert status == 'warn' and detail == ('no hook fired in the last 2 minutes: inside a session, '
                                           'the doors and attestations are off')
    real = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: real - datetime.timedelta(seconds=5))
    hook.pre_tool(tmp_path, {'tool_name': 'Read', 'tool_input': {}})
    monkeypatch.setattr(ws, 'now', lambda: real)
    assert hooks() == ('ok', f'fired 5s ago under {sys.executable} {sys.version.split()[0]}')  # the interpreter the hook ran under
    monkeypatch.setattr(ws, 'now', lambda: real + datetime.timedelta(seconds=121))
    assert hooks()[0] == 'warn'


def test_doctor_finishes_on_ledger_rows_with_malformed_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: None)
    monkeypatch.setattr(setup.gh, 'run', lambda args, timeout=30: '')
    setup.init(tmp_path)
    with open(tmp_path / ws.DIR / 'ledger' / f'{ws.clone(tmp_path)}.jsonl', 'a', encoding='utf-8') as handle:
        handle.write('{"kind": [1]}\n{"ts": 5, "kind": "refused"}\n{"kind": "refused", "data": [1]}\n')
    rows = {name: status for name, status, _ in setup.doctor(tmp_path)}
    assert rows['hooks'] == 'warn' and rows['ledger'] == 'fail'


def test_init_cloud_twice_keeps_other_hooks_and_writes_the_same_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: None)
    settings = tmp_path / '.claude' / 'settings.json'
    settings.parent.mkdir()
    other = {'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': 'echo other'}]}
    settings.write_text(json.dumps({'hooks': {'PreToolUse': [other]}}))
    setup.init(tmp_path, cloud=True)
    first = settings.read_text()
    setup.init(tmp_path, cloud=True)
    assert settings.read_text() == first and json.loads(first)['hooks']['PreToolUse'][0] == other


def test_the_plan_skill_has_the_planner_read_tracker_measures_into_the_leads_brief():
    skill = (PLUGIN / 'skills' / 'wuwei-run' / 'SKILL.md').read_text()
    launch = skill.index('Launch the lead')
    read = skill.index('tracker')
    assert read < launch, 'the planner reads tracker measures before it launches the lead'
    step = skill[read:launch]
    assert 'own MCP tools' in step and 'unmeasured' in step and "lead's brief" in step


def test_the_run_skill_starts_already_approved_work_before_it_launches_the_lead():
    skill = (PLUGIN / 'skills' / 'wuwei-run' / 'SKILL.md').read_text()
    start = skill.index('already approved')
    assert start < skill.index('Launch the lead'), 'approved work never waits on a plan pass'
    step = ' '.join(skill[start:skill.index('Launch the lead')].split())
    assert 'no pull request and no running seat' in step


def test_the_contributor_docs_run_the_suite_where_python3_lacks_pytest():
    for doc in ('AGENTS.md', 'CONTRIBUTING.md'):
        text = (PLUGIN / doc).read_text()
        assert '`python3 -m pytest -q`' in text and '`pytest -q` where' in text, doc


def test_the_day_starts_with_wuwei_run_and_the_reference_is_wuwei_rules():
    names = {path.parent.name for path in (PLUGIN / 'skills').glob('*/SKILL.md')}
    assert {'wuwei-run', 'wuwei-rules', 'wuwei-watch', 'wuwei-close'} <= names and 'wuwei' not in names
    stub = (PLUGIN / 'skills' / 'wuwei-plan' / 'SKILL.md').read_text()  # kept for one release so old routines still work
    assert '/wuwei-run' in stub and 'renamed' in stub
    for path in [*(PLUGIN / 'charters').glob('*.md'), *(PLUGIN / 'docs').rglob('*.md'), PLUGIN / 'README.md',
                 *(PLUGIN / 'cli' / 'wuwei').glob('*.py'), *(PLUGIN / 'skills').glob('wuwei-[!p]*/SKILL.md')]:
        assert '/wuwei-plan' not in path.read_text(), path


def test_init_cloud_removes_the_retired_wuwei_skill_and_keeps_a_users_own(tmp_path, monkeypatch):
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: None)
    old = tmp_path / '.claude' / 'skills' / 'wuwei'
    old.mkdir(parents=True)
    (old / 'SKILL.md').write_text('---\nname: wuwei\ndescription: How work runs under WUWEI, the process auditor.\n---\n')
    mine = tmp_path / '.claude' / 'skills' / 'deploy'
    mine.mkdir()
    (mine / 'SKILL.md').write_text('---\nname: deploy\n---\n')
    setup.init(tmp_path, cloud=True)
    assert not old.exists() and (mine / 'SKILL.md').is_file()
    assert (tmp_path / '.claude' / 'skills' / 'wuwei-rules' / 'SKILL.md').is_file()


def test_init_rulesets_creates_once_and_preserves_checks(tmp_path, fake, monkeypatch):
    from wuwei import gh
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: 'o/r')
    fake.protection['main'] = ['ci']
    names = []
    def api(args, **kw):
        endpoint = args[1].split('?')[0]
        if endpoint == 'repos/o/r/rulesets' and '--input' in args:
            body = json.loads(kw['input'])
            assert body['bypass_actors'] == [] and body['enforcement'] == 'active'
            assert body['conditions']['ref_name']['include'] == ['~DEFAULT_BRANCH']
            assert {r['type'] for r in body['rules']} == {'pull_request', 'required_status_checks'}
            assert body['rules'][1]['parameters']['required_status_checks'] == [{'context': 'ci', 'integration_id': 15368}]
            names.append({'id': 42})
            return names[-1]
        if endpoint == 'repos/o/r/rulesets':
            return names[:]
        if endpoint == 'repos/o/r/branches':
            return [{'name': 'main'}]
        return fake(args)
    monkeypatch.setattr(gh, 'run', api)
    setup.init(tmp_path, rulesets=True)
    setup.init(tmp_path, rulesets=True)
    assert len(names) == 1


@pytest.mark.parametrize('state,expected', [('empty', 'first push'), ('existing', 'WUWEI keeps guarding: no verified no-bypass PR rule'),
                                            ('denied', 'could not write ruleset with this token')])
def test_init_rulesets_when_it_cannot_create(tmp_path, fake, monkeypatch, state, expected):
    from wuwei import gh
    monkeypatch.setattr(setup.guards, 'origin', lambda cwd: 'o/r')
    def api(args, **kw):
        if '--input' in args:
            assert state == 'denied'
            raise gh.GhError('HTTP 403')
        endpoint = args[1].split('?')[0]
        if endpoint == 'repos/o/r/rulesets':
            return [{'id': 42}] if state == 'existing' else []
        if endpoint == 'repos/o/r/branches':
            return [] if state == 'empty' else [{'name': 'main'}]
        return fake(args)
    monkeypatch.setattr(gh, 'run', api)
    assert sum(expected in line for line in setup.init(tmp_path, rulesets=True)) == 1


@pytest.fixture
def oc(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'xdg/.config'))
    config = tmp_path / 'direct/.config/opencode'
    monkeypatch.setenv('OPENCODE_CONFIG_DIR', str(config))
    monkeypatch.setattr(setup, 'MANAGED', tmp_path / 'policy.json', raising=False)
    root = tmp_path / 'project'
    root.mkdir()
    return root, config / 'plugins/wuwei.js', root / '.opencode/commands/wuwei-run.md'


def test_opencode_unsupported(oc, monkeypatch, capsys):
    from wuwei import __main__
    monkeypatch.setattr(sys, 'platform', 'win32')
    assert __main__.main(['init', str(oc[0]), '--opencode']) == 2
    assert re.fullmatch('.*Linux.*\n', capsys.readouterr().err)
    assert not list(oc[0].iterdir()) and not oc[1].exists()


@pytest.mark.skipif(sys.platform != 'linux', reason='OpenCode support is Linux only')
class TestOpenCode:
    def test_install(self, oc, capsys):
        from wuwei import __main__
        root, js, command = oc
        duplicate = root / '.claude/skills/wuwei-run/SKILL.md'
        duplicate.parent.mkdir(parents=True)
        duplicate.write_bytes(b'mine')
        assert __main__.main(['init', '--opencode', str(root)]) == 0
        out = capsys.readouterr().out
        plan = (PLUGIN / 'specs/harness-host/plan.md').read_text()
        exe = str(PLUGIN / 'bin/wuwei')
        def stamped(body, marker=b'<!-- wuwei sha256 %s -->\n'):
            return body + marker % hashlib.sha256(body).hexdigest().encode()
        rendered = (PLUGIN / 'hooks/wuwei.js').read_bytes().replace(b'"WUWEI_BIN"', json.dumps(exe).encode())
        assert js.read_bytes() == stamped(rendered, b'// wuwei sha256 %s\n')
        prompt = plan.split('```text\n', 1)[1].split('```')[0]
        assert 'If missing, failed or OFF' in prompt and 'stop this pass' in prompt
        assert command.read_bytes() == stamped(prompt.replace('<executable>', shlex.quote(exe)).encode())
        assert duplicate.read_bytes() == b'mine'
        for skill in (PLUGIN / 'skills').glob('*/SKILL.md'):
            assert (root / '.agents' / skill.relative_to(PLUGIN)).read_bytes() == stamped(skill.read_bytes())
        for word in ('installed doctor directly', 'user folder', 'session can still switch', 'doctor', 'OFF', 'owner-on-github', 'WUWEI_OWNER',
                     'distinct', 'WUWEI_BOT_LOGIN', '/etc/opencode/opencode.json', 'opencode serve', '--server',
                     'PATH', 'Python', 'Keep provider keys out', 'OPENCODE_DISABLE_PROJECT_CONFIG=1', 'XDG_CONFIG_HOME', 'OPENCODE_MODELS_PATH',
                     plan.split('```json\n')[1].split('```')[0]):
            assert word in out
        assert not setup.MANAGED.exists()
        assert not (root / ws.DIR / 'cache/opencode.json').exists()
        def snapshot():
            return {p: p.stat().st_mtime_ns for p in root.parent.rglob('*')}
        before = snapshot()
        setup.init(root, opencode=True)
        assert before == snapshot()
        command.unlink()
        setup.init(root, opencode=True)
        assert command.exists() and js.stat().st_mtime_ns == before[js]

    @pytest.mark.parametrize('kind', ['edit', 'directory', 'link', 'parent', 'plugin', 'partial'])
    def test_conflict(self, oc, kind):
        root, js, command = oc
        target = root / '.agents/skills/wuwei-watch/SKILL.md'
        if kind == 'partial':
            setup.init(root, opencode=True)
            command.unlink()
        if kind == 'plugin':
            target = js
        target.parent.mkdir(parents=True, exist_ok=True)
        if kind == 'directory':
            target.mkdir()
        elif kind in ('link', 'plugin'):
            target.symlink_to(root / 'missing')
        elif kind == 'parent':
            target.parent.rmdir()
            target.parent.symlink_to(root)
        else:
            target.write_bytes(b'mine')
        with pytest.raises(ValueError) as err:
            setup.init(root, opencode=True)
        assert str(target) in str(err.value) and len(str(err.value).splitlines()) == 1
        assert not command.exists() and not (root / 'SKILL.md').exists()
        assert js.is_file() == (kind == 'partial')
        if kind in ('edit', 'partial'):
            assert target.read_bytes() == b'mine'

    @pytest.mark.parametrize('where', ['home', 'xdg', 'unsafe', 'inside', 'folder', 'file'])
    def test_config(self, oc, monkeypatch, where):
        root, js, command = oc
        if where in ('home', 'xdg'):
            monkeypatch.delenv('OPENCODE_CONFIG_DIR')
            if where == 'home':
                monkeypatch.delenv('XDG_CONFIG_HOME')
            setup.init(root, opencode=True)
            assert (Path.home() / ('' if where == 'home' else 'xdg') / '.config/opencode/plugins/wuwei.js').exists()
            return
        if where in ('folder', 'file'):
            monkeypatch.setattr(setup.guards, 'opencode_path', lambda p: Path(p) != (js if where == 'file' else js.parents[1]))
        else:
            monkeypatch.setenv('OPENCODE_CONFIG_DIR', str(root / '.config/opencode' if where == 'inside' else root.parent / 'unsafe'))
        with pytest.raises(ValueError, match='wuwei.js'):
            setup.init(root, opencode=True)
        assert not command.exists()

    @pytest.mark.parametrize('case', ['root', 'stamped', 'foreign', 'modified', 'relative-exe', 'number', 'user', 'bad', 'empty', 'relative', 'duplicate', 'missing', 'link',
                                      'parent', 'group', 'world', 'policy', 'special', 'index', 'folder', 'unreadable', 'policy-owner'])
    def test_policy(self, oc, case, monkeypatch):
        folder = oc[0].parent / 'managed/plugin'
        folder.mkdir(parents=True)
        index, path = folder / 'index.js', setup.MANAGED
        if case == 'link':
            index.symlink_to(path)
        elif case != 'missing':
            exe = {'relative-exe': 'bin/wuwei', 'number': 42}.get(case, '/other install/bin/wuwei')
            body = (PLUGIN / 'hooks/wuwei.js').read_bytes().replace(b'"WUWEI_BIN"', json.dumps(exe).encode())
            if case == 'modified':
                body = b'//' + body[2:]
            if case == 'stamped':
                body += b'// wuwei sha256 %s\n' % hashlib.sha256(body).hexdigest().encode()
            index.write_bytes(b'// unrelated' if case == 'foreign' else body)
        monkeypatch.chdir(folder.parent)
        policy = json.dumps({'plugins': [folder.name if case == 'relative' else str(folder)]})
        path.write_text({'bad': '[', 'empty': '', 'duplicate': '{"plugins": [],' + policy[1:]}.get(case, policy))
        before = path.read_bytes()
        original = Path.lstat
        def metadata(p):
            if case == 'unreadable' and p == path:
                raise PermissionError
            result = original(p)
            mode = result.st_mode & ~0o022
            if p == {'group': folder.parent, 'world': folder, 'policy': path}.get(case):
                mode |= 2 if case == 'world' else 0o020
            if p == {'special': path, 'index': index}.get(case):
                mode = 0o010644  # simulate a FIFO without blocking a read
            if case == 'folder' and p == folder:
                mode = 0o120755
            uid = int(p == {'user': index, 'parent': folder.parent, 'policy-owner': path}.get(case))
            return os.stat_result((mode, *result[1:4], uid, *result[5:]))
        monkeypatch.setattr(Path, 'lstat', metadata)
        assert ('root-owned plugin' if case in ('root', 'stamped') else 'cannot tell') in '\n'.join(setup.init(oc[0], opencode=True))
        assert path.read_bytes() == before

    @pytest.mark.parametrize('order', ['old-first', 'new-first', 'uninstalled'])
    @pytest.mark.parametrize('removed', [False, True])
    def test_upgrade(self, oc, monkeypatch, order, removed):
        root, js, command = oc
        old, second = root.parent / 'old\nversion', root.parent / 'second'
        second.mkdir()
        for folder in ('hooks', 'skills', 'bin', '.claude-plugin'):
            shutil.copytree(PLUGIN / folder, old / folder)
        skill = Path('skills/wuwei-run/SKILL.md')
        (old / skill).write_bytes(b'old')
        saved = root / '.agents' / skill
        if order == 'new-first':
            setup.init(root, opencode=True)
        with monkeypatch.context() as m:
            m.setattr(ws, 'PLUGIN', old)
            setup.init(second, opencode=True)
            if order == 'old-first':
                setup.init(root, opencode=True)
        earlier = (second / '.agents' / skill).read_bytes()
        if removed:
            shutil.rmtree(old)
        if order == 'old-first':
            setup.init(second, opencode=True)
        saved.parent.mkdir(parents=True, exist_ok=True)
        before = js.read_bytes()
        for edit in (b'old', b'edit' + earlier):
            saved.write_bytes(edit)
            with pytest.raises(ValueError, match='SKILL.md'):
                setup.init(root, opencode=True)
            assert saved.read_bytes() == edit and js.read_bytes() == before
        saved.write_bytes(earlier)
        setup.init(root, opencode=True)
        assert saved.read_bytes().startswith((PLUGIN / skill).read_bytes())
        assert str(PLUGIN / 'bin/wuwei') in command.read_text()
        assert json.dumps(str(PLUGIN / 'bin/wuwei')).encode() in js.read_bytes()

    @pytest.mark.skipif(not shutil.which('node') or not shutil.which('sh'), reason='needs node and sh')
    def test_quoting(self, oc, monkeypatch):
        root, js, command = oc
        plugin = root / """a ' "$`\\ b"""
        for folder in ('hooks', 'skills', '.claude-plugin'):
            shutil.copytree(PLUGIN / folder, plugin / folder)
        exe = plugin / 'bin/wuwei'
        exe.parent.mkdir()
        exe.write_text("""#!/bin/sh
echo "$*" >> calls
cat >/dev/null
echo '{"kind":"before","ok":true,"text":""}'
""")
        exe.chmod(0o755)
        monkeypatch.setattr(ws, 'PLUGIN', plugin)
        setup.init(root, opencode=True)
        subprocess.run(['sh', '-c', command.read_text()[4:].split(' alone first.')[0]],
                       input=b'', check=True, cwd=root)
        shutil.copyfile(js, root / 'plugin.mjs')
        subprocess.run(['node', '--input-type=module'], cwd=root, check=True, text=True, timeout=10, input="""
import plugin from './plugin.mjs'
const hooks = {}, session = {id:'root',location:{directory:process.cwd()}}
await plugin.setup({tool:{hook:(k,f)=>hooks[k]=f}, session:{get:async()=>({data:session})}})
await hooks['execute.before']({sessionID:'root',tool:'shell',input:{command:'pwd'}})
""")
        assert (root / 'calls').read_text().splitlines() == ['doctor', 'hook OpenCode']

    def test_interleaved_edit(self, oc, monkeypatch):
        root, js, command = oc
        write = ws.atomic_write
        def intervening_write(*args, **kwargs):
            command.parent.mkdir(parents=True, exist_ok=True)
            command.write_bytes(b'mine')
            write(*args, **kwargs)
        monkeypatch.setattr(ws, 'atomic_write', intervening_write)
        with pytest.raises(ValueError, match='wuwei-run.md'):
            setup.init(root, opencode=True)
        assert command.read_bytes() == b'mine'

    def test_dangling_policy(self, oc):
        setup.MANAGED.symlink_to(oc[0] / 'missing')
        assert 'cannot tell' in '\n'.join(setup.init(oc[0], opencode=True))

    @pytest.mark.parametrize('case', ['path', 'forwarder', 'cache', 'trailing', 'blank', 'js', 'command'])
    def test_foreign_content(self, oc, case):
        root, js, command = oc
        setup.init(root, opencode=True)
        target = js if case in ('path', 'cache', 'js') else command
        if case in ('js', 'command'):
            target.write_bytes(b'edit' + target.read_bytes()[4:])
        elif case == 'cache':
            target.write_bytes(b'mine')
            ws.cache_put(root, 'opencode', {str(js): hashlib.sha256(b'mine').hexdigest()})
        elif case == 'path':
            js.write_bytes(js.read_bytes().replace(json.dumps(str(PLUGIN / 'bin/wuwei')).encode(), b'"/other/bin/wuwei"'))
        else:
            command.write_bytes({'forwarder': js.read_bytes(), 'trailing': command.read_bytes() + b'\n', 'blank': b''}[case])
        before = target.read_bytes()
        with pytest.raises(ValueError) as err:
            setup.init(root, opencode=True)
        assert str(target) in str(err.value) and target.read_bytes() == before
        assert 'OPENCODE_CONFIG_DIR' not in str(err.value)

    @pytest.mark.parametrize('case', ['tree', 'ancestor', 'inside', 'step', 'loop', 'marker'])
    def test_config_path(self, oc, case, monkeypatch):
        root, js, command = oc
        config = js.parents[1]
        if case in ('tree', 'ancestor', 'inside'):
            if case == 'inside':
                config = root / '.config/opencode'
                monkeypatch.setenv('OPENCODE_CONFIG_DIR', str(config))
            subprocess.run(['git', 'init', '-q', config if case == 'tree' else config.parents[1]], check=True)
            monkeypatch.setenv('PATH', '')
        elif case == 'marker':
            js.parent.mkdir(parents=True)
            (js.parent / '.git').symlink_to(root / 'missing')
        elif case == 'step':
            monkeypatch.setattr(ws, 'atomic_write', lambda *args: pytest.fail('write before validation'))
            monkeypatch.setenv('OPENCODE_CONFIG_DIR', str(config / '../opencode'))
        else:
            config.parent.mkdir(parents=True)
            config.symlink_to(config)
        with pytest.raises(ValueError) as err:
            setup.init(root, opencode=True)
        message = str(err.value)
        assert len(message.splitlines()) == 1 and not command.exists()
        if case in ('tree', 'ancestor', 'inside'):
            assert str(config) in message and 'OPENCODE_CONFIG_DIR' in message

    @pytest.mark.parametrize('case', ['missing', 'file', 'readonly', 'linked', 'newline', 'cloud', 'template'])
    def test_workspace(self, oc, case, monkeypatch):
        root, js, command = oc
        if case == 'linked':
            link = root.parent / 'alias'
            link.symlink_to(root)
            setup.init(link, opencode=True)
            assert link.is_symlink() and command.exists() and (root / '.agents/skills').is_dir()
            return
        if case in ('cloud', 'template'):
            for folder in ('hooks', 'bin', 'skills', '.claude-plugin'):
                shutil.copytree(PLUGIN / folder, root / folder)
            if case == 'template':
                (root / 'hooks/wuwei.js').unlink()
            else:
                shutil.rmtree(root / 'skills')
            monkeypatch.setattr(ws, 'PLUGIN', root)
        elif case == 'newline':
            root = root.rename(root.parent / 'a\nb')
            command = root / '.opencode/commands/wuwei-run.md'
            command.parent.mkdir(parents=True)
            command.write_bytes(b'mine')
        elif case == 'readonly':
            monkeypatch.setattr(os, 'access', lambda p, mode: p != root)
        else:
            root.rmdir()
            if case == 'file':
                root.touch(mode=0o755)
        with pytest.raises(ValueError) as err:
            setup.init(root, opencode=True)
        message = str(err.value)
        expected = {'template': 'full installation', 'cloud': 'full installation', 'newline': r'a\nb/.opencode/commands/wuwei-run.md'}
        assert expected.get(case, f'Cannot write workspace {str(root)!r}') in message and len(message.splitlines()) == 1
        assert not js.exists()

    def test_rooted_write(self, oc, monkeypatch):
        root, js, command = oc
        write = ws.atomic_write
        def redirect(path, data, base=None):
            if path == js:
                js.parent.parent.mkdir(parents=True)
                js.parent.symlink_to(root)
            write(path, data, base)
        monkeypatch.setattr(ws, 'atomic_write', redirect)
        with pytest.raises(ValueError, match='wuwei.js'):
            setup.init(root, opencode=True)
        assert not (root / js.name).exists()


@pytest.mark.parametrize('age', [-1, 0, 5, 6])
def test_stamp_age(root, stamp, monkeypatch, capsys, age):
    import datetime

    from wuwei import __main__ as cli
    now = ws.now()
    monkeypatch.setattr(ws, 'now', lambda: now)
    token = stamp('doctor')
    now += datetime.timedelta(seconds=age)
    cli.main(['doctor'])
    out, err = capsys.readouterr()
    assert ('OpenCode doors checked for this call' in out) == (0 <= age <= 5)
    assert ('ok    hooks:' in out) == (0 <= age <= 5)
    assert err.count('doors are OFF') == int(age not in (0, 5))
    assert token not in out + err and 'WUWEI_CALL' not in os.environ


@pytest.mark.parametrize('reverse', [True, False])
def test_stamp_overlap(root, stamp, capsys, monkeypatch, reverse):
    from wuwei import __main__ as cli
    calls = [(stamp(*a, call=a[0]), a) for a in (['plan', '--json'], ['doctor'])]
    monkeypatch.delenv('WUWEI_CALL')
    assert cli.main(['plan', '--json']) == 0
    out, err = capsys.readouterr()
    assert json.loads(out) == [] and err.count('doors are OFF') == 1
    for token, args in calls[::(-1 if reverse else 1)]:
        for replay in (False, True):
            monkeypatch.setenv('WUWEI_CALL', token)
            cli.main(args)
            assert capsys.readouterr().err.count('doors are OFF') == int(replay)


@pytest.mark.parametrize('bad', ['args', 'session', 'empty', 'token', 'format', 'record', 'call', 'link', 'after', 'different-call'])
def test_stamp_binding(root, stamp, monkeypatch, capsys, bad):
    from test_hook import oc
    from wuwei import __main__ as cli
    from wuwei import hook
    token = stamp('plan', '--json')
    path, = (root / ws.DIR / 'cache').glob('hook-seen-*.json')
    if bad in ('session', 'empty'):
        monkeypatch.setenv('OPENCODE_SESSION_ID', 'other' if bad == 'session' else '')
    if bad in ('token', 'format'):
        monkeypatch.setenv('WUWEI_CALL', 'a' * 32 if bad == 'token' else '../bad')
    if bad in ('record', 'call'):
        path.write_text('[]' if bad == 'record' else path.read_text(encoding='utf-8').replace('"call"', '"?"'), encoding='utf-8')
    if bad in ('format', 'empty'):
        path.rename(ws._cached(root, hook._slot(ws.caller()[1], os.environ['WUWEI_CALL'])))
    if bad == 'link':
        path.rename(root / 'other')
        path.symlink_to(root / 'other')
    if bad in ('after', 'different-call'):
        hook.handle(root, 'OpenCode', oc(root, kind='after', token=token, id='call' if bad == 'after' else 'other', data={'command': 'wuwei plan --json'}))
    assert cli.main(['plan', 'show', '--json'] if bad == 'args' else ['plan', '--json']) == 0
    out, err = capsys.readouterr()
    assert json.loads(out) == [] and err.count('doors are OFF') == int(bad != 'different-call')
    if bad == 'record':
        assert path.exists()


def test_stamp_init(root, stamp, monkeypatch, capsys):
    from wuwei import __main__ as cli
    monkeypatch.setattr(setup, 'init', lambda *a, **k: pytest.fail('import'))
    assert cli.main(['init']) == 2 and capsys.readouterr().err.count('doors are OFF') == 1


def test_stamp_parallel(root, stamp):
    from concurrent.futures import ThreadPoolExecutor

    from wuwei import hook
    first, second = stamp('doctor'), stamp('doctor', call='second')
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda token: hook.consume(root, 'root', token, ['doctor']), [first, second] * 2))
    assert sorted(s['id'] for s in results if s) == ['call', 'second']


def test_stamp_pruning_and_unsafe_cache(root, stamp):
    from test_hook import oc
    from wuwei import hook
    stamp('doctor')
    folder = root / ws.DIR / 'cache'
    path, = folder.glob('hook-seen-*.json')
    os.utime(path, (1, 1))
    stamp('plan')
    assert not path.exists()
    folder.rename(root / 'outside')
    folder.symlink_to(root / 'outside', target_is_directory=True)
    assert hook.handle(root, 'OpenCode', oc(root, data={'command': 'wuwei doctor'}))['text']


def test_stamp_not_in_children(root, stamp, monkeypatch, capsys):
    from wuwei import __main__ as cli
    token = stamp('doctor')
    def child(*a, **k):
        assert 'WUWEI_CALL' not in os.environ
        return 'main'
    monkeypatch.setattr(cli.gh, 'default_branch', child)
    cli.main(['doctor'])
    assert token not in str(capsys.readouterr())
    for file in (root / ws.DIR).rglob('*'):
        if file.is_file():
            assert token not in file.read_text(encoding='utf-8')


def test_stamp_entry(root, stamp, monkeypatch, capsys):
    from conftest import stdin
    from test_hook import oc
    from wuwei import __main__ as cli
    from wuwei import hook
    for option in ('--version', '--help'):
        token = stamp(option)
        for replay in (False, True):
            monkeypatch.setenv('WUWEI_CALL', token)
            if option == '--help':
                with pytest.raises(SystemExit) as exit:
                    cli.main([option])
                assert exit.value.code == 0
            else:
                assert cli.main([option]) == 0
            assert capsys.readouterr().err.count('doors are OFF') == int(replay)
    monkeypatch.setattr(sys, 'stdin', stdin(oc(root)))
    assert cli.main(['hook', 'OpenCode']) == 0
    out, err = capsys.readouterr()
    assert json.loads(out)['ok'] and not err
    monkeypatch.setattr(ws, 'cache_get', lambda *a: pytest.fail('no workspace'))
    assert hook.consume(None, 'root', token, []) is None


@pytest.mark.skipif(sys.platform != 'linux', reason='Linux seats')
def test_box_doctor(root, monkeypatch):
    from test_seat import install
    monkeypatch.setenv('OPENCODE_SESSION_ID', 's')
    folder = root / 'box'
    folder.mkdir()
    monkeypatch.setenv('WUWEI_BOX', str(folder))

    def status():
        return dict((key, detail) for key, _, detail in setup.doctor(root))['seat box']

    assert 'missing' in status() and 'qualify.py' in status()
    for part in ('box', 'profile.json', 'qualified.json'):
        install(folder)
        assert status() == 'qualified'
        path = folder / part
        path.write_bytes(b'bad')
        detail = status()
        assert 'stale' in detail and part in detail and 'qualify.py' in detail
        assert path.read_bytes() == b'bad'
    install(folder)
    folder.chmod(0o775)
    assert 'stale WUWEI_BOX' in status()
