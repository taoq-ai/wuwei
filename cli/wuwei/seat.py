"""OpenCode seat profile."""
from wuwei import agents, verdict

TOOLS = {'Read': 'read', 'Glob': 'glob', 'Grep': 'grep', 'Bash': 'shell'}


def profile(plugin, role):
    """Render the primary and its permissions for the box launcher."""
    builder = role == 'builder'
    if not builder and role not in ('sentinel-' + gate for gate in verdict.GATES):
        raise ValueError('unknown seat role')
    grants = agents.grants(plugin).get(role)
    expected = [*TOOLS, 'Write'] + (['Edit'] if builder else [])
    if not isinstance(grants, list) or len(grants) != len(expected) or not all(tool in grants for tool in expected):
        raise ValueError('unsupported seat grants')

    allow = [(tool, '*') for tool in TOOLS.values()]
    if not builder:
        allow += [('external_directory', '/tmp/work'), ('external_directory', '/tmp/work/*')]
    rules = [{'action': '*', 'resource': '*', 'effect': 'deny'}] + [
        {'action': action, 'resource': resource, 'effect': 'allow'} for action, resource in allow]

    body = agents.charter(plugin, role)

    def replace(start, end, instruction):
        nonlocal body
        first = body.index(start)
        body = body[:first] + instruction + body[body.index(end, first) + len(end):]

    replace('## Report', '\n\n# ', 'Use the supplied plan extract, standards and review data. Write via shell.\n\n# ')
    body = body.replace('`wuwei plan show <id>`', 'the supplied plan extract')
    if builder:
        replace('7. Commit and push', '\n\n', '7. Commit locally after each green step. Never push or publish.\n\n')
        replace('Push the branch,', '\n`_common.md` Report.', 'Report the local head, checks and residual risk.')
    else:
        replace('This is the one verdict path', 'its `Verdict file:` line.', 'Return one final text verdict in this format. Do not write a verdict file.')
    agent = {'mode': 'primary', 'description': role, 'permissions': rules, 'system': body}
    return {'default_agent': role, 'permissions': rules, 'agents': {role: agent}}
