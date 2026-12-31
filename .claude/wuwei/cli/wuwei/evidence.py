"""What a pull request still lacks. One pure reading of the artifacts: it never asks how the work was done."""

import ast, contextlib, datetime, fnmatch, hashlib, json, os, posixpath, re
from pathlib import Path

from wuwei import gh, plan, ws
from wuwei.verdict import parse

REQUIRED = {'light': ('quality',), 'standard': ('arch', 'quality', 'security'), 'full': ('arch', 'quality', 'security', 'goal')}
TEST = re.compile(r'(^|/)(tests?|spec|__tests__)/|(^|/)test_[^/]+$|_test\.\w+$|\.(test|spec)\.\w+$')
DOCS = re.compile(r'\.(md|rst|txt|adoc)$|(^|/)docs/|^(LICENSE|NOTICE)$')
# Prose, a license, specs: may skip CI not started, and outside specs/ never wide; never a .txt, code under docs/ or a seat's file.
PROSE = re.compile(r'^(?!(.*/)?(AGENTS\.md|CLAUDE\.md|(charters|agents)/[^/]+\.md|skills/[^/]+/SKILL\.md)$)(.+\.(md|rst|adoc)|LICENSE|NOTICE|(open)?specs/.+)$')
GENERATED = re.compile(r'(^|/)([\w.-]+\.lock|package-lock\.json|pnpm-lock\.yaml|go\.sum)$|\.min\.(js|css)$' r'|(^|/)(dist|vendor|__snapshots__)/')
TEMPLATES = ('.github/pull_request_template.md', '.github/PULL_REQUEST_TEMPLATE.md', 'PULL_REQUEST_TEMPLATE.md', 'docs/pull_request_template.md')
# Each engine's artifacts per tier, read at the PR head: (path under the feature, rule).
SPEC_RULES = {'.specify': (r'^(specs/[^/]+/)(spec\.md)$', {'standard': (('spec.md', 'present'), ('plan.md', 'present'), ('tasks.md', 'checked')),
                                       'full': (('spec.md', 'clarified'), ('analysis.md', 'clean'), ('checklists/', 'checked'))}),
    'openspec': (r'^(openspec/changes/(?:archive/)?[^/]+/)(proposal\.md|specs/.+)$', {'standard': (('proposal.md', 'present'),
                                                                          ('specs/', 'present'), ('tasks.md', 'checked')), 'full': ()}),}
# The plan item a PR names: the WUWEI footer ([WUWEI <version>](<site>) · Item <id> · ...), or a WUWEI-Item: line.
ITEM = re.compile(r'(?:WUWEI-Item:|\[WUWEI[^\]\n]*\]\([^)\n]*\)[^\n]*?\bItem\b)[ \t:]*\\?`?([\w.-]+)')
BOX = re.compile(r'^\s*[-*] \[([ xX])\]', re.M)
norm = lambda text: ' '.join(text.casefold().split()).rstrip(' .,;:!?').removesuffix('[waiting]').rstrip(' .,;:!?')  # noqa: E731
# Process fit, never a block: recorded at merge for the retro, shown to nobody while the work flows.
PROCESS = re.compile(r"^(specs/|openspec/|no spec in the diff|PR body misses the repository template|[0-9]+ changed lines"
                     r"|open [0-9]+ days|no Rollback: line|owner_paths carried by the gates|not linked to a plan item|no reviewer requested|PR names (its item by the old|[\w.-]+, which is not in the plan))")
RULE = re.compile(r'(^|/)cli/wuwei/(verdict|evidence|ws)\.py$')  # the verdict shapes, and where the owner-review rule lives
OWNER_ONLY = re.compile(r'(^|/)(cli/wuwei/[^/]+\.py|charters/[^/]+\.md|agents/[^/]+\.(md|json)|skills/wuwei-(rules|watch)/SKILL\.md|bin/wuwei(\.cmd)?|\.claude/settings\.json|hooks/hooks\.json|docs/design\.md)$')
CONTRACT = re.compile(r'(^|/)(openapi|swagger)[^/]*\.(ya?ml|json)$|\.proto$|\.graphql$|\.schema\.json$'
                      r'|^(specs|openspec)/(.+/)?contracts/', re.I)  # a contract file, or a spec's contract
# Trust paths raise a light item to standard (#1016); with data, infrastructure and dependencies they call security.
TRUST = r'(^|[/_.-])(auth|oauth|login|session|token|secret|password|permission|grant|polic|iam|acl|rbac)'
RISKY = re.compile(TRUST + r'|(^|[/_.-])(crypt|secur|sql|migrat)|(^|/)(infra|terraform|deploy|\.github/workflows)/|Dockerfile'
                   r'|requirements[^/]*\.txt$|package\.json$|pyproject\.toml$|go\.mod$|Cargo\.toml$', re.I)
RAISE = {'light': 'standard', 'smart': 'standard', 'standard': 'full', 'full': 'full'}
MAX_LINES, STALE_DAYS, BUDGET, TRIVIAL, WIDE = 400, 3, 0.15, 20, 200
FAILED = {'FAILURE', 'CANCELLED', 'TIMED_OUT', 'ACTION_REQUIRED', 'STARTUP_FAILURE', 'ERROR'}
RELEASE_BOTS = ('github-actions[bot]', 'release-please[bot]')  # the logins release-please opens its PRs as
VERSION_LINE = re.compile(r'[+-][ \t]*"([\w./-]+)":[ \t]*"[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?(\+[0-9A-Za-z.-]+)?",?', re.A)
# A duty: work the team owes that does not hold the merge, yet reaches it until done.
DUTY = re.compile(r'^(review not requested|the approval from|orchestration:)')
AUTO = re.compile(r'^(CI running$|required checks? not run yet at |waiting on review: |GitHub reports the merge blocked)')  # GitHub's auto-merge waits on these
GATES = re.compile(r'(?:gates missing at head \w+: |no gate passed at head \w+ \(a delta review by )([\w, ]+)')  # a gate gap's gates
DEFERRED = re.compile(r'^(#+)\s+(?:[0-9]+(?:\.[0-9]+)*\.?\s*)?(Deferred|Out of this PR)\b', re.I)
REASON = re.compile(r'\(.+\)|\bbecause\b|\bwaits? on\b|\bblocked by\b|\breason:', re.I)
REF = re.compile(r'github\.com/([\w.-]+/[\w.-]+)/pull/([0-9]+)|([\w.-]+/[\w.-]+)#([0-9]+)')
SHA = re.compile(r'[0-9a-f]{40}')
# Smart: the lead's domain ("clear: <why>"; else complex), words of what a guard waives or refuses (Exception is Python's), McCabe's decision nodes.
cynefin = lambda item: (re.match(r'(clear|complicated):', str((item or {}).get('domain'))) or ('', 'complex'))[1]  # noqa: E731
NAMED = r'\b(permissionDecision|PROCESS|DUTY)\b'  # a guard's own names, read in context lines too
WAIVE = re.compile(r'\b((?i:deny|denied|refuse[ds]?|ask|allow(ed|s)?|waive[ds]?|excepted)|exceptions?)\b|' + NAMED)
DECIDE, MCCABE = (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.Assert, ast.BoolOp, ast.comprehension, ast.match_case), 10
PR_TTL = 900  # ponytail: a CI re-run or a thread resolved without a reply moves no update time; it shows within this window

# Open to additions as new tool, model and vendor names appear.
CREDIT_NAME = (r'(?:claude|codex|chatgpt|gpt[0-9]*o?|gemini|(?:github )?copilot|copilot-swe-agent|devin-ai-integration|cursor|opencode|aider|windsurf|codeium|'
               r'deepseek|grok|mistral|qwen|llama|sonnet|opus|haiku|devin|amazon q|kiro|cline|ai|anthropic|openai(?: codex)?|google|microsoft|meta|xai)'
               r'(?:[ -](?:v?[0-9][0-9.]*[a-z]?|opus|sonnet|haiku|pro|max|mini|flash|code|codex|cli|assist|agent|bot))*(?:\[bot\])?')

def credit(text, signing=False):
    text = re.sub(r'(?ms)^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*\r?$', '', text)
    for line in re.finditer(r'(?im)^[ \t]*(?:\U0001f916\ufe0f?[ \t]*)?([\w-]+-by(?=[ \t]*[:=])|(?:generated|created|written|authored) +(?:with|by)\b)[ \t]*[:=]?[ \t]*(.*)', text):
        if line[1].lower() == 'signed-off-by':
            if signing:
                return f'remove the {line[1]} line because only a person signs off.'
            continue
        if '-' in line[1]:
            folded = re.compile(r'(?:\n[ \t]++(?![\w-]+-by[ \t]*[:=]).*)*').match(text, line.end())[0]
            name, _, address = ' '.join((line[2] + folded).lower().split()).partition('<')
            tool = re.fullmatch(r'(?:(?:no-?reply|claude)@anthropic|(?:no-?reply|codex|chatgpt)@openai|gemini@google|copilot@github)\.com>?', address or name)
            if not tool and (address and name.strip() in ('ai', 'claude', 'cline', 'devin', 'gemini', 'kiro', 'opus') or not re.fullmatch(CREDIT_NAME, name.strip())):
                continue
        elif not re.match(r'(?i)(?:(?:the|an?)\s+|\U0001f916\ufe0f?\s*)*\[?' + CREDIT_NAME + r'(?=$|[.,!?:;)\]]|\s+(?:https?://|\[|\(|$))', line[2]):
            continue
        return f'remove the {line[1]} line that credits AI.'

def gap(text, actionable=True, owner=False):
    kind = 'process' if PROCESS.search(text) else 'duty' if DUTY.search(text) else 'safety'
    return {'text': text, 'actionable': actionable, 'owner': owner, 'kind': kind}
def blocking(found):
    """The safety gaps: the only ones that hold a merge."""
    return [g for g in found if g['kind'] == 'safety']
def visible(found):
    """What reaches the team while it works: safety gaps and duties, never process fit."""
    return [g for g in found if g['kind'] != 'process']
def refs(text):
    """The PRs a text names, as lowercase owner/repo#n."""
    return {f'{m[1] or m[3]}#{m[2] or m[4]}'.lower() for m in REF.finditer(text)}
def review_place(root):
    """Where the team asks for reviews: the Review requests: line in .wuwei/standards.md, or ''."""
    path = Path(root) / ws.DIR / 'standards.md'
    match = re.search(r'^[-*\s]*Review requests:[ \t]*(\S.*)$', path.read_text(encoding='utf-8'), re.M) if path.is_file() else None
    return match[1].strip() if match else ''

def review_duty(root, ref, pr):
    """A ready PR is put in front of reviewers where the team asks, until a post names it or a review is in."""
    place = review_place(root)
    author = (pr.get('author') or {}).get('login', '')
    if not place or pr.get('isDraft') or any((r.get('author') or {}).get('login') != author for r in pr.get('reviews') or ()) \
            or any(ref.lower() in row['data'].get('refs', ()) for row in ws.rows(root, 'sent')):
        return []
    return [gap(f'review not requested in {place}: post the PR link there (posted outside this session? ' f'wuwei sent {ref} <link to the post>)')]

def item_for(root, pr, repo=None):
    """The plan item a PR names in its WUWEI footer, records among its PRs, or whose id starts
    its branch name."""
    if match := ITEM.search(pr.get('body') or ''):
        return plan.find(root, match[1])
    ref = f'{repo}#{pr.get("number")}' if repo else None
    linked = next((item for item in plan.items(root) if ref and ref in item.get('prs', ())), None)
    branch = (pr.get('headRefName') or '').lower()
    return linked or next((item for item in plan.items(root) if branch == item['id'].lower() or branch.startswith(item['id'].lower() + '-')), None)

def release(root, repo, pr):
    """A release-please PR, read as generated (X-1): the owner or a release bot, a release-please-- branch, and only CHANGELOG.md, the
    manifest and the extra-files that release-please-config.json names on the base branch, these changing version lines
    only (a missing patch or a rename does not count). Unreadable keeps every gap."""
    files, allowed = pr.get('files') or (), {'.release-please-manifest.json'}
    author = (pr.get('author') or {}).get('login')
    if not (pr.get('headRefName') or '').startswith('release-please--') or not author:
        return False
    if author not in RELEASE_BOTS and author != owner_login(root):
        return False
    with contextlib.suppress(Exception):  # anything unreadable, malformed or nested too deep counts only the manifest
        packages = json.loads(gh.file(repo, 'release-please-config.json', pr['baseRefName']))['packages'].items()
        allowed |= {posixpath.normpath(posixpath.join(where, e if isinstance(e, str) else e['path'])).lstrip('/')
                    for where, package in packages for e in [] + package.get('extra-files', [])}  # [] + refuses a string
    def bumped(f):  # every +/- line, split on \n only as git does, is a whole "key": "<semver>" line; key "version" bar the manifest
        return isinstance(f.get('patch'), str) and f['patch'] != '' and all((m := VERSION_LINE.fullmatch(x)) and (
            m[1] == 'version' or f['path'] == '.release-please-manifest.json') for x in f['patch'].split('\n') if x[:1] in ('+', '-'))
    return bool(files) and all(not f.get('renamed') and (f['path'] == 'CHANGELOG.md' or f['path'] in allowed and bumped(f)) for f in files)
def pr_key(repo, number=None):
    slug = repo.lower().replace('/', '__')  # GitHub answers in its own spelling of the name
    return f'prs-{slug}' if number is None else f'pr-{slug}-{number}'
def _cached(root, name, read, max_age=86400):
    value = ws.cache_get(root, name, max_age)
    return ws.cache_put(root, name, read()) if value is None else value
def compare(root, repo, older, newer):
    """gh.compare, kept a day for two commit shas, whose answer never changes (#1161)."""
    if not (SHA.fullmatch(older or '') and SHA.fullmatch(newer or '')):
        return gh.compare(repo, older, newer)
    return _cached(root, f'cmp-{repo.lower().replace("/", "__")}-{older}-{newer}', lambda: {k: v for k, v in gh.compare(repo, older, newer).items() if k in ('status', 'files')})
def ancestor(root, repo, older, newer):
    """True when commit older is newer or an ancestor of it; a commit GitHub does not know (never pushed) is neither (#1455)."""
    if older == newer:
        return True
    try:
        return compare(root, repo, older, newer).get('status') in ('ahead', 'identical')
    except gh.GhError as exc:
        if not re.search(r'\bHTTP 404\b', str(exc)):
            raise
        gh.commit(repo, newer)  # raises unless the repository and newer can be read, so the 404 is older's; nothing is cached
        return False
def spec_engine(root, repo):
    return _cached(root, 'spec-' + repo.replace('/', '__'), lambda: next((path for path in ('.specify', 'openspec') if gh.has_path(repo, path)), ''))
def template_sections(root, repo):
    """The headings of the repository's PR template, which every PR body keeps."""
    def read():
        for path in TEMPLATES:
            with contextlib.suppress(gh.GhError):
                return re.findall(r'^#+\s+(.+?)\s*$', gh.file(repo, path), re.M)
        return []
    return _cached(root, 'template-' + repo.replace('/', '__'), read)

def _counted(text):
    """The checklist lines that count: a box under a Deferred or Out of this PR heading is left out
    when its line says why (#1037); the section ends at the next heading of the same or a higher level."""
    kept, level = [], None
    for line in text.splitlines():
        heading = re.match(r'^(#+)\s', line)
        if heading and level is not None and len(heading[1]) <= level:
            level = None
        if deferred := DEFERRED.match(line):
            level = len(deferred[1])
            continue
        if level is not None and BOX.match(line) and REASON.search(line):
            continue
        kept.append(line)
    return '\n'.join(kept)
def _unchecked(path, text):
    if not (boxes := BOX.findall(_counted(text))):
        return f'{path} has no checklist items'
    return f'{path} has {boxes.count(" ")} unchecked item{"s" if boxes.count(" ") > 1 else ""}' if ' ' in boxes else None
def _rule(repo, path, rule, head):
    """The artifact's gaps at the head, [] when it meets its rule: one per open finding row, as (whole, cut), and per checklist with an open box (#1228)."""
    if path.endswith('/'):
        if not (entries := gh.listing(repo, path.rstrip('/'), head)):
            return [f'{path} missing: run the spec engine step that writes it']
        return [_unchecked(e['path'], gh.file(repo, e['path'], head)) for e in entries if rule == 'checked' and e.get('type') == 'file' and e['name'].endswith('.md')]
    try:
        text = gh.file(repo, path, head)
    except gh.GhError:
        return [f'{path} missing: run the spec engine step that writes it']
    if rule == 'checked':
        return [_unchecked(path, text)]
    if rule == 'clarified' and not re.search(r'^##\s+(?:[0-9]+(?:\.[0-9]+)*\.?\s*)?Clarifications\b', text, re.M | re.I):
        return [f'{path} has no ## Clarifications section: run clarify']
    rows = [line.strip() for line in text.splitlines() if rule == 'clean' and line.lstrip().startswith('|') and (cells := {
        cell.strip().upper() for cell in line.strip().strip('|').split('|')}) & {'CRITICAL', 'HIGH'} and not any(
            c.startswith(('RESOLVED', 'FIXED', 'CLOSED')) for c in cells)]  # a recorded resolution (#1047)
    lead = f'{path} has an open CRITICAL or HIGH finding: '
    return [(lead + row, lead + (row[:row.rfind('|', 1, 100) + 1] or row[:100] if len(row) > 100 else row)) for row in rows]  # cut at a cell edge

def spec_gaps(repo, engine, tier, files, head):
    """The spec engine's steps, judged by their artifacts at the head, for each feature whose spec
    (spec-kit spec.md, OpenSpec proposal or spec deltas) the PR adds or edits. A PR that only amends an
    older feature's other files is held to its own scope, not to that feature's whole set (#1032)."""
    if not engine:
        return []
    pattern, rules = SPEC_RULES[engine]
    if not (features := sorted({m[1] for m in (re.match(pattern, path) for path in files) if m})):
        return [] if any(p.startswith(('specs/', 'openspec/')) for p in files) else [gap(f'no spec in the diff (the repository uses {engine})')]
    wanted = rules['standard'] + (rules['full'] if tier == 'full' else ())
    found = [*dict.fromkeys((feature, *((p, p) if isinstance(p, str) else p)) for feature in features for name, rule in wanted
                            for p in _rule(repo, feature + name, rule, head) if p)]  # (feature, whole, cut)
    seen = [n for _, *texts in found for n in {*map(norm, texts)}]  # what an exception reads each gap as, over the whole PR
    shown = [(feature, cut if seen.count(norm(cut)) == 1 else whole) for feature, whole, cut in found]
    keys = [norm(text) for _, text in shown]  # gaps that still read alike carry their place after the feature folder
    return [gap(text if keys.count(k) == 1 else f'{f}({keys[:i].count(k) + 1} of {keys.count(k)}) {text[len(f):]}') for i, ((f, text), k) in enumerate(zip(shown, keys))]

def failures(repo, merged, deploys, strict=False):
    failing, restored = {}, []
    if strict and any(not d.get('environment') for d in deploys):
        raise gh.GhError('deployment environment missing')
    prod = [d for d in deploys if d.get('production_environment') or re.search(r'(?<![a-z])(?<!pre[-_ ])(?<!non[-_ ])prod(uction)?(?![a-z])', d.get('environment') or '', re.I)]
    for d in sorted(prod, key=lambda d: d['created_at'])[0 if strict else -100:]:
        path = f'repos/{repo}/deployments/{d["id"]}/statuses'
        states = gh.pages(path) if strict else gh.run(['api', path])
        state = next((s['state'] for s in states if s['state'] != 'inactive'), '')
        if strict and state not in ('failure', 'error', 'success'):
            raise gh.GhError(f'deployment {d["id"]} has no final status')
        if state in ('failure', 'error'):
            failing.setdefault(d['environment'], d['created_at'])
        restored += [(failing.pop(d['environment']), d['created_at'])] if state == 'success' and d['environment'] in failing else []
    return sum(1 for pr in merged if re.match(r'revert\b', pr.get('title') or '', re.I)) + len(restored) + len(failing), restored

def budget(root, repo, fresh=False):
    """Fresh reads require every deployment and compare the unrounded 28-day rate."""
    def read():
        since, merged, failed = (ws.now() - datetime.timedelta(days=28)).date().isoformat(), [], 0
        try:  # a refused merged read leaves no rate; a refused deploy or status read leaves the reverts (CWE-636)
            merged = [pr for pr in gh.merged_prs(repo, since) if pr.get('mergedAt')]
            failed = failures(repo, merged, [])[0]
            failed = failures(repo, merged, gh.deployments(repo, since), fresh)[0]
        except gh.GhError:
            if fresh:
                raise
        rate = min(failed / len(merged), 1) if merged else None
        return {'cfr': rate if fresh or rate is None else round(rate, 2), 'merged': len(merged)}
    found = read() if fresh else _cached(root, 'budget-' + repo.replace('/', '__'), read)
    return {**found, 'raised': found['cfr'] is not None and found['merged'] >= 5 and found['cfr'] > BUDGET}

def owner_login(root):  # WUWEI_OWNER on a host whose gh is a machine identity (gh-ask-in), else gh's own login
    with contextlib.suppress(gh.GhError):  # unknown login (#1332): a name no GitHub login can match, so no review or reply counts as the owner's
        return os.environ.get('WUWEI_OWNER', '').strip() or _cached(root, 'login', gh.login)
    return '(unknown)'

def verdicts(root, item_id, repo, ref='', strict=False):
    """Attested, well-formed verdicts for an item (or its PR) in this repository, oldest first (#1268: another repository's
    head never reaches a compare here). An edited file no longer counts."""
    found = []
    for row in ws.rows(root, 'attest'):
        data = row['data']
        if str(data.get('item', '')).lower() != str(item_id).lower() and not (ref and data.get('pr', '').lower() == ref.lower()):
            continue
        try:
            body = (Path(root) / data.get('path', '')).read_bytes()
        except OSError:
            body = None
        changed = body is None or hashlib.sha256(body).hexdigest() != data.get('sha256')
        if strict and (changed or data.get('imported')):
            raise gh.GhError(f'{data["gate"]} verdict {data["path"]} missing, edited or imported ({data["verdict"]})')
        if changed or data.get('imported'):  # a replaced finding still holds as recorded (#1039)
            if not changed or data.get('verdict') not in (None, 'PASS'):
                found.append({'gate': data['gate'], 'verdict': data['verdict'], 'head': data['head'], 'path': data['path'], 'ref': data.get('pr')})
            continue
        parsed = parse(body.decode('utf-8', 'replace'), strict)
        if strict and parsed['errors']:
            raise gh.GhError(f'{data["gate"]} verdict {data["path"]}: {parsed["errors"][0]}')
        if not parsed['errors']:
            found.append(dict(parsed, path=data['path'], ref=f'{parsed["repo"]}#{parsed["pr"]}' if parsed['pr'] else parsed['repo']))
    return [v for v in found if (v['ref'] or repo).split('#')[0].lower() == repo.lower()]
def newer(root, repo, v, held, head):
    """The ancestry walk: v replaces the verdict held when none is, or when v read newer code on the PR head's line."""
    return not held or v['head'][:7] != held['head'][:7] and ancestor(root, repo, v['head'], head) \
        and ancestor(root, repo, held['head'], v['head'])  # v on the head's line first: an unknown commit is never newer
def needed(root, tier, files, item=None, rose=bool):
    """The tier sets the ceiling, the diff decides (#1050). At smart, measured signals can raise the domain floor."""
    code = [f['path'] for f in files if f['path'].endswith('.txt') and RISKY.search(f['path'])
            or not DOCS.search(f['path']) and not f['path'].startswith(('specs/', 'openspec/'))]
    wide = [f for f in files if not PROSE.match(f['path']) or f['path'].startswith(('specs/', 'openspec/'))]
    risky = owned(root, code) or any(RISKY.search(p) for p in code)
    if tier == 'full' and code:
        return REQUIRED['full']
    contract = any(CONTRACT.search(f['path']) for f in files)
    std, smart = tier in ('standard', 'smart'), tier == 'smart' and bool(code)
    deep = cynefin(item) == 'complex' and (contract or lines(wide) > TRIVIAL)  # a small diff on a complex item takes its own gates
    wants = {'quality': code, 'security': std and risky or smart and (deep or rose()), 'arch': contract
             or std and (lines(wide) > WIDE or len(code) > 10) or smart and (deep or any(not isinstance(f.get('patch'), str) and lines([f])
             or WAIVE.search(changed(f)) or re.search(TRUST, f['path'], re.I) and cynefin(item) != 'clear' for f in files if f['path'] in code)),
             'goal': smart and (deep or risky or (item or {}).get('in_doubt'))}
    return tuple(g for g in REQUIRED['full'] if wants[g])
def changed(f):  # a patch's changed lines and hunk headers, and context lines only where they name a guard
    return '\n'.join(n for n in (f.get('patch') or '').splitlines() if n.startswith(('+', '-', '@@')) or re.search(NAMED, n))
def rose(repo, pr, files):
    """A function's decision nodes (summed by name, ast) rise to MCCABE or more from base to head; an unread head is a rise."""
    def count(path, ref, found):  # '(' never parses: a ref that is no sha is never read (no default branch stands in)
        with contextlib.suppress(gh.GhError, SyntaxError, ValueError, RecursionError):
            for f in [n for n in ast.walk(ast.parse(gh.file(repo, path, ref) if SHA.fullmatch(ref or '') else '(')) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                found[f.name] = found.get(f.name, 0) + sum(isinstance(n, DECIDE) for n in ast.walk(f))
            return found
    return any(now is None or any(n >= MCCABE and n > (was or {}).get(k, 0) for k, n in now.items()) for path in [f['path'] for f in files
               if f['path'].endswith('.py') and f.get('additions') and not TEST.search(f['path'])]
               for was, now in [(count(path, pr.get('baseRefOid'), {}), count(path, pr.get('headRefOid'), {}))])
def lines(files):
    return sum(f.get('additions', 0) + f.get('deletions', 0) for f in files if not GENERATED.search(f['path']))
def owned(root, files):
    return [path for path in files if any(fnmatch.fnmatch(path, p.removeprefix('always:')) for p in ws.config(root)['owner_paths'])]
def owner_due(root, repo, ref, item_id, pr, owners):
    """Why owner review is owed, or '': a change to the owner-review rule or a verdict shape, on any path (an omitted patch is one);
    on owner paths an always: entry, or the latest arch Breaking: yes or security Trust: widened for this PR, or either unmeasured."""
    if rule := [f['path'] for f in pr.get('files') or () if RULE.search(f['path']) and (f['path'].endswith('verdict.py')
                or not isinstance(f.get('patch'), str) or re.search(r'\bown(er|ed)', changed(f)))]:
        return f'the owner-review rule or a verdict shape changed: {", ".join(rule[:3])}'
    if always := [p for p in owners if any(fnmatch.fnmatch(p, g[7:]) for g in ws.config(root)['owner_paths'] if g.startswith('always:'))]:
        return f'owner_paths always-review: {", ".join(always[:3])}'
    if not owners:
        return ''
    said = {v['gate']: v for v in verdicts(root, item_id, repo, ref) if (v['ref'] or repo).lower() in (ref.lower(), repo.lower())}  # latest per gate
    arch, security = said.get('arch', {}), said.get('security', {})
    marked = (['arch says Breaking: yes' + (f': {arch["breaking"]}' if arch['breaking'] != 'yes' else '')] if arch.get('breaking') else []) \
        + ([f'security says Trust: {security["trust"]}'] if security.get('trust') else [])
    unmeasured = 'breaking' not in arch or security.get('trust') is None  # no verdict, or one that never read it, is never clean
    return '; '.join([f'owner_paths: {", ".join(owners[:3])}'] + marked) if marked or unmeasured else ''

def gates_for(root, repo, pr, files, item, spent=None):
    """(item id, tier, the gates the change needs, why) for a PR, or for a branch about to open one."""
    trailer = ITEM.search(pr.get('body') or '')
    tier, why, spent = (item or {}).get('tier', 'standard'), '', spent or budget(root, repo)
    if spent['raised'] and tier != 'full':
        tier, why = RAISE[tier], f' (tier raised to {RAISE[tier]}: change failure rate {spent["cfr"]:.0%} over 28 days)'
    elif tier == 'light' and any(re.search(TRUST, f['path'], re.I) and not DOCS.search(f['path']) for f in files):
        tier, why = 'standard', ' (tier raised to standard: the diff touches a trust path)'
    cached = lambda: _cached(root, f'cc-{repo.replace("/", "__")}-{pr.get("baseRefOid")}-{pr.get("headRefOid")}', lambda: rose(repo, pr, files))  # noqa: E731
    gates = REQUIRED[tier] if why else needed(root, tier, files, item, cached)  # an overrun budget trims nothing
    if spent['raised']:  # and keeps every gate the unraised item owed
        gates = tuple(g for g in REQUIRED['full'] if g in gates + tuple(needed(root, (item or {}).get('tier', 'standard'), files, item, cached)))
    return (item or {}).get('id') or (trailer[1] if trailer else ''), tier, gates, why

def gate_gaps(root, repo, item_id, gates, head, why='', ref='', tier='standard', base='', audit=None):
    """Passes follow this PR, findings any ancestor in the repository. Only Supersedes can clear a FIX at the same head.
    With a base sha, delta review follows the PR's own diff (#1230)."""
    latest, last = {}, None
    for found in verdicts(root, item_id, repo, ref, audit is not None):  # oldest first
        prior, said, fix = latest.get(found['gate']), (found.get('ref') or repo).lower(), found['verdict'] != 'PASS'
        named = prior and prior['verdict'] == 'FIX' and prior['head'][:7] == found['head'][:7] and (fix or any(  # #1162
            ('/' + s.replace('\\', '/')).endswith('/' + '/'.join(Path(prior['path']).parts[-2:])) for s in found.get('supersedes', ())))
        if (fix or not ref or said in (repo.lower(), ref.lower())) and ancestor(root, repo, found['head'], head) \
                and (newer(root, repo, found, prior, found['head']) or fix and prior['verdict'] == 'PASS' or named):  # head asked above
            latest[found['gate']] = found
            last = found['head'] if found['verdict'] == 'PASS' else last
    passed = {gate: v for gate, v in latest.items() if v['verdict'] == 'PASS'}
    if audit is not None:
        audit.update(passes={g: v['head'] for g, v in passed.items()}, findings=sorted(latest.keys() - passed.keys()))
    if missing := [gate for gate in gates if gate not in passed]:
        return [gap(f'gates missing at head {head[:7]}: {", ".join(missing)}{why}')] + uncounted(root, item_id, missing)
    if not gates or any(head.startswith(v['head']) for v in passed.values()):
        return []
    delta = compare(root, repo, last, head)['files']
    if base:  # a file whose patch from the base, line numbers aside, is the same at both heads is out; one GitHub omits moves
        was, now = ({f['path']: (re.sub(r'(?m)^@@.*', '@@', f['patch']) if isinstance(f.get('patch'), str) else object(), f)
                     for f in compare(root, repo, base, sha)['files']} for sha in (last, head))
        made = re.findall(r'[^\s`,]+', ' '.join(re.findall(rf'(?im)^[-*\s]*Generated \({re.escape(repo)}, [0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}\):(.*)$',
            path.read_text(encoding='utf-8')))) if (path := Path(root) / ws.DIR / 'standards.md').is_file() else []
        moved = [p for p in was.keys() | now.keys() if (was.get(p) or [0])[0] != (now.get(p) or [0])[0] and (not any(fnmatch.fnmatch(p, g) for g in made)
                 or RISKY.search(p) or CONTRACT.search(p) or owned(root, [p]))]  # a dated Generated glob never drops a risky, owner or contract path
        delta = [next((f for f in delta if f['path'] == p), (now.get(p) or was.get(p))[1]) for p in moved] if len(was) < 300 > len(now) else delta
    want = needed(root, 'light' if tier == 'light' else 'standard', delta)
    gate = next((g for g in ('security', 'arch', 'quality') if g in want), '')
    if not gate or lines(delta) <= TRIVIAL and gate == 'quality' or gate in passed and head.startswith(passed[gate]['head']):
        return []
    return [gap(f'no gate passed at head {head[:7]} (a delta review by {gate})')] + uncounted(root, item_id, [gate])

def uncounted(root, item_id, gates=REQUIRED['full'], ref=''):
    """Explain uncounted files for these gates. A strict PR read also finds verdicts filed under other names."""
    base = Path(root) / ws.DIR / 'verdicts'
    if not (item_id or ref) or not base.is_dir():
        return []
    attested = {(Path(root) / row['data']['path'], row['data'].get('sha256')) for row in ws.rows(root, 'attest') if row['data'].get('path')}
    found = []
    for path in sorted(base.rglob('*.md')):
        named = path.parent.name.lower() == item_id.lower() or path.name.lower().startswith(item_id.lower() + '-')
        if not named and not ref:
            continue
        body = path.read_bytes()
        if (path, hashlib.sha256(body).hexdigest()) in attested:
            continue
        parsed = parse(body.decode('utf-8', 'replace'))
        if not named and not (item_id and parsed['item'].lower() == item_id.lower() or f'{parsed["repo"]}#{parsed["pr"]}'.lower() == ref.lower()):
            continue
        if parsed['gate'] in REQUIRED['full'] and parsed['gate'] not in gates:
            continue
        why = parsed['errors'][0] if parsed['errors'] else (f'not attested: launch the gate as a supported seat of agent type sentinel-{parsed["gate"]} and end its '
            f'report with "Verdict file: {path.relative_to(root).as_posix()}" (without a verified planner status/result read, a companion task job never attests; native seats require protected launch/report proof. For claude -p, check the transcript as in the Codex guide)')
        found.append(gap(f'verdict {path.relative_to(root).as_posix()} not counted: {why}'))
    return found

def breaking_gaps(root, ref, pr, item_id):
    """A breaking change (declared with ! or BREAKING CHANGE:, or an arch yes on this PR, its repository or a head on its line, no later
    no cleared from a strict descendant of its head on the PR head's line) needs an announcement, then the owner's confirmation at this head."""
    body, head, repo, said = pr.get('body') or '', pr['headRefOid'], ref.split('#')[0], None
    declared = re.match(r'^\w+(\([^)]*\))?!:', pr.get('title') or '') or re.search(r'^BREAKING[ -]CHANGE:', body, re.M)
    for v in (v for v in verdicts(root, item_id, repo, ref) if v['gate'] == 'arch' and 'breaking' in v):  # oldest first
        ours = v['ref'].lower() in (ref.lower(), repo.lower())  # another PR's yes holds only on this line: a squash leaves it (#1292)
        if ours and newer(root, repo, v, said, head) or v['breaking'] and (ours or ancestor(root, repo, v['head'], head)):
            said = v
    rulings = [r['data'] for r in ws.rows(root, 'ruling') if r['data'].get('kind') == 'breaking' and r['data'].get('pr') == ref
               and head.startswith(r['data'].get('head') or '-')]
    owner = [r['breaking'] for r in rulings if 'breaking' in r][-1:]  # the owner's latest classification at this head
    if not (declared or (owner[0] if owner else said and said['breaking'])):
        return []
    if not re.search(r'^Announcement:[ \t]*https?://[^\s/?#]\S*[ \t\r]*$', body, re.M):  # one host char: linear
        return [gap('breaking change without an announcement: add "Announcement: <http(s) URL of the published client '
                    'communication, release note or migration guide>", the URL alone on its line, without brackets')]
    if any(r.get('approved') and 'breaking' not in r for r in rulings):
        return []
    return [gap(f'breaking change needs the owner\'s confirmation: ask "breaking: {ref} at {head[:7]}: <what breaks>. ' 'Announced at <link>. Proceed?"', owner=True)]

def review_contexts(root, repo, rollup):
    """Unsettled statuses whose target_url run is of a workflow the repo runs on pull_request_review (1067-probe)."""
    try:
        runs = {c['context']: m[1] for c in rollup or () if 'context' in c and c.get('state') != 'SUCCESS'
                and (m := re.search(rf'github\.com/{re.escape(repo)}/actions/runs/([0-9]+)', c.get('url') or '', re.I))}
        paths = runs and _cached(root, 'review-' + repo.replace('/', '__'), lambda: gh.workflow_paths(repo))
        return {context for context, run in runs.items() if paths and gh.workflow_paths(repo, f'/{run}')[0] in paths}
    except (gh.GhError, AttributeError, KeyError, IndexError, TypeError):
        raise gh.GhError('review status classification unreadable')  # auto-merge may wait on CI, never on an unreadable host

def ci_gaps(rollup, review=(), strict=False):
    failed, running, found = [], False, []
    for check in rollup or ():
        name = check.get('name') or check.get('context') or 'check'
        state = (check.get('conclusion') or check.get('state') or '').upper()
        if check.get('context') in review:
            found.append(gap(('change request outstanding: ' if state in FAILED else 'waiting on review: ') + name))
        elif state in FAILED or strict and check.get('status', 'COMPLETED') == 'COMPLETED' and state not in (
                ('SUCCESS',) if 'security' in name.lower() else ('SUCCESS', 'SKIPPED', 'NEUTRAL', 'PENDING', 'EXPECTED')):
            failed.append(name)
        elif check.get('status', 'COMPLETED').upper() != 'COMPLETED' or state in ('PENDING', 'EXPECTED'):
            running = True
    return found + ([gap('CI failing: ' + ', '.join(failed))] if failed else [gap('CI running', actionable=False)] if running else [])

def check(root, repo, number, listed=None):
    audit = {} if 'auto-merge' in ws.config(root)['allow'] else None
    try:
        found = gaps(root, repo, number, listed, audit)
    except (ValueError, AttributeError, OSError) as exc:
        return [gap(f'evidence unreadable: {exc}', False)], None
    return (found if listed else blocking(found)), audit

def duplicates(body):  # each item a PR body names twice, with the line to remove: an old line before a footer
    links, found = {}, []
    for m in ITEM.finditer(body):
        links.setdefault(m[1].lower(), []).append(m)
    for group in links.values():
        old = [m for m in group if m[0].startswith('WUWEI-Item')]
        if len(group) > 1:
            found.append(gap('duplicate plan item: remove ' + (
                f'WUWEI-Item: {old[0][1]}' if 0 < len(old) < len(group) else f'all but one link to {group[0][1]}')))
    return found

def approved(repo, author, head, reviews):
    # REST lists reviews oldest first. Association alone does not establish write access.
    latest = {(r['author']['login'] or '').lower(): r for r in reviews}
    bot = os.environ.get('WUWEI_BOT_LOGIN', '').strip().lower()
    for login, review in latest.items():
        if (author and login and login not in (author.lower(), bot) and review['type'] == 'User'
                and review['state'] == 'APPROVED' and review['commit'] == head and SHA.fullmatch(head)):
            try:
                if gh.run(['api', f'repos/{repo}/collaborators/{login}/permission'])['permission'] in ('write', 'admin'):
                    return True
            except (gh.GhError, KeyError, TypeError):
                continue
    return False

def gaps(root, repo, number, listed=None, audit=None, created=False):
    """Only listed PRs reuse a settled host read while the head and update time hold (#1161)."""
    try:
        required = 'require-approval' in ws.config(root)['allow']
        name, sig = pr_key(repo, number), not required and audit is None and listed and [listed.get('headRefOid'), listed.get('updatedAt')]
        hit = (sig and ws.cache_get(root, name, PR_TTL)) or {}
        hit = hit if hit.get('sig') == sig else {}
        pr = hit.get('pr') or gh.pr(repo, number, audit is not None, required)
        item, ref, generated = item_for(root, pr, repo), f'{repo}#{number}', release(root, repo, pr)
        if created:
            for key in ITEM.findall(pr.get('body') or '') or [(item or {}).get('id')]:
                ws.record(root, 'pr.raised', {'pr': ref, 'item': key, 'lane': plan.session_lane()})
        found = [] if item else [gap(f'PR names {m[1]}, which is not in the plan: add it with wuwei plan add {m[1]} "<title>" ... --pr {ref}'
                                     if (m := ITEM.search(pr.get('body') or '')) else 'not linked to a plan item (end the PR body with the WUWEI footer naming its item)')]
        tier = (item or {}).get('tier', 'standard')
        spent = budget(root, repo, fresh=True) if audit is not None else None
        item_id, raised, gates, why = gates_for(root, repo, pr, () if generated else pr.get('files') or (), item, spent)
        files, body, head = [f['path'] for f in pr.get('files') or ()], pr.get('body') or '', pr['headRefOid']
        if reason := credit(pr.get('title') or '') or credit(body):
            found.append(gap('PR credit: ' + reason))
        found += duplicates(body)
        if (links := [m[0] for m in ITEM.finditer(body)]) and all(m.startswith('WUWEI-Item') for m in links):  # pre-4.x (#1178)
            found.append(gap('PR names its item by the old WUWEI-Item line: end the body with the WUWEI footer'))
        if missing := [s for s in template_sections(root, repo) if s.lower() not in body.lower()]:
            found.append(gap(f"PR body misses the repository template's sections: {', '.join(missing)}"))
        if tier != 'light' and (tier != 'smart' or cynefin(item) == 'complex'):  # smart: complex only, and then they hold
            # At full tier the spec is part of the safety case; below it, process fit for the retro.
            # the artifacts at a head never change, CI or not; the file list does when the base is retargeted (a path may hold a newline)
            listing = hashlib.sha256(json.dumps(sorted(files)).encode()).hexdigest()[:32]
            key, kept = f'{ws.version()} {spec_engine(root, repo)} {tier} rows pr-wide', f'{name}-{head}-{listing}'  # not an older rule's result
            if key not in (spec := ws.cache_get(root, kept, 86400) or {}):
                spec[key] = spec_gaps(repo, spec_engine(root, repo), tier, files, head)
                if not any(' missing: ' in g['text'] for g in spec[key]):  # a host error reads as missing
                    ws.cache_put(root, kept, spec)
            found += [dict(g, kind='safety') if tier in ('full', 'smart') else g for g in spec[key]]
        code = [] if generated else [path for path in files if not DOCS.search(path) and not path.startswith(('specs/', 'openspec/'))]
        if code and not any(TEST.search(path) for path in files) and not re.search(r'^No test:\s*\S', body, re.M):
            found.append(gap('no test in the diff'))
        if (size := lines(pr.get('files') or ())) > MAX_LINES and not re.search(r'^Size:\s*\S', body, re.M):
            found.append(gap(f'{size} changed lines: split it, or add a Size: <reason> line'))
        owners = owned(root, files)
        if (tier == 'full' or owners) and not re.search(r'^Rollback:\s*\S', body, re.M):
            found.append(gap('no Rollback: line (how to undo this change)'))
        found += gate_gaps(root, repo, item_id, gates, head, why, ref, raised, pr.get('baseRefOid'), audit)
        found += breaking_gaps(root, ref, pr, item_id)
        rollup = pr.get('statusCheckRollup')
        found += ci_gaps(rollup, review_contexts(root, repo, rollup), audit is not None)
        try:  # no check run and no status at a code head of a repository that ran a pull_request(_target) workflow (#1085)
            held = not files or any(not PROSE.match(p) for f in pr['files'] for p in (f['path'], f.get('renamed')) if p)
            ci, why = not rollup and held and _cached(root, 'ci-' + repo.replace('/', '__'), lambda: gh.workflow_paths(
                repo, '?event=pull_request&per_page=1') or gh.workflow_paths(repo, '?event=pull_request_target&per_page=1')), ''
        except (gh.GhError, AttributeError, TypeError) as exc:  # an unreadable Actions host shows the gap, never a pass
            ci, why = True, f' (Actions host unreadable: {exc})'
        found += [gap(f'CI not started at {head[:7]}{why}', actionable=False)] if ci else []
        settled = all(c.get('status', 'COMPLETED') == 'COMPLETED' and c.get('state') not in ('PENDING', 'EXPECTED') for c in rollup or ())
        try:  # a check the base (protection, rulesets) requires with no run at the head; kept by repo and branch; unreadable holds
            key = f'required-{repo.replace("/", "__")}-{hashlib.sha256(pr["baseRefName"].encode()).hexdigest()[:16]}'
            want = gh.required_checks(repo, pr['baseRefName']) if audit is not None else _cached(root, key, lambda: gh.required_checks(repo, pr['baseRefName']), PR_TTL)
            if missing := [c for c in want if c not in {c.get('name') or c.get('context') for c in rollup or ()}]:  # a job's run
                found.append(gap(f'required check{"s" if len(missing) > 1 else ""} not run{"" if settled else " yet"} at {head[:7]}: '
                                 f'{", ".join(missing)}' + (' (release-please pushed with the workflow token, which starts no workflow: '
                                 'close and reopen the PR, or give release-please a token)' if generated and settled else ''),
                                 actionable=settled))  # is created once it is queued: wait while CI runs
        except (gh.GhError, KeyError, TypeError, AttributeError) as exc:
            found.append(gap(f'required checks unreadable on {pr["baseRefName"]}: {exc}', actionable=False))
        author = (pr.get('author') or {}).get('login', '')
        threads = hit['threads'] if 'threads' in hit else gh.unanswered_threads(repo, number, (author, owner_login(root)))
        if sig and not hit and rollup and settled:  # written on a miss only, so its age is the read's; CI settled
            ws.cache_put(root, name, {'sig': sig, 'pr': pr, 'threads': threads})
        found += [gap(f'{threads} review thread{"s" if threads > 1 else ""} unanswered')] if threads else []
        found += [gap('no reviewer requested')] if not pr.get('reviewRequests') and all((r.get('author') or {}).get('login') == author for r in pr.get('reviews') or ()) else []
        found += review_duty(root, f'{repo}#{number}', pr)
        approvals = [r for r in pr.get('reviews') or () if r.get('state') == 'APPROVED' and (r.get('author') or {}).get('login') != author]
        if listed is not None:
            listed['approved'] = pr.get('state') == 'OPEN' and pr.get('isDraft') is False and listed.get('headRefOid') == head and any(head == r.get('commit') for r in approvals)
        if approvals and not any(head.startswith(r.get('commit') or '-') for r in approvals) and \
                any(g['text'].startswith(('CI failing', 'change request outstanding')) for g in found):
            last = approvals[-1]
            found.append(gap(f'the approval from {last["author"]["login"]} is for {str(last.get("commit"))[:7]}, not the head '
                             f'{head[:7]}: re-request review if a check wants it at the head'))
        if (due := owner_due(root, repo, ref, item_id, pr, owners)) and not owner_approved(root, repo, pr):
            found.append(gap(f'owner review needed ({due})', actionable=False, owner=True))
        elif owners and not due:  # the merge records it and the day report lists it with its gates
            found.append(gap(f'owner_paths carried by the gates ({", ".join(gates)}): {", ".join(owners[:3])}'))
        age = (ws.now() - datetime.datetime.fromisoformat(pr['createdAt'].replace('Z', '+00:00'))).days
        found += [gap(f'open {age} days: finish, rebase or close')] if age >= STALE_DAYS and pr.get('state', 'OPEN') == 'OPEN' else []
        if pr.get('mergeableState') == 'blocked' and not blocking(found) and 'admin-merge' not in ws.config(root)['allow']:  # a hold no gap names, or the owner's bypass
            found.append(gap('GitHub reports the merge blocked for a reason WUWEI cannot name: read the merge box on the PR', False))
        if required and not approved(repo, author, head, pr['reviews']):
            found.append(gap(f'approval needed at {head[:7]} from a person other than the author'))
        if audit is not None:
            paths = [p for f in pr['files'] for p in (f['path'], f.get('renamed')) if p]
            owned_paths = owned(root, paths) + [p for p in paths if OWNER_ONLY.search(p)]
            prior = next((d for r in ws.rows(root, 'auto.merge') if (d := r['data'])['pr'] == ref and d['head'] == head), None)
            if owned_paths or prior:
                found.append(gap('owner merge needed: ' + (owned_paths[0] if owned_paths else prior.get('reason', 'merge already recorded')), False, True))
            if not SHA.fullmatch(head) or not 0 < len(files) < 3000 or pr['changedFiles'] != len(files):
                found.append(gap('unattended merge needs a full head and complete file list'))
            if pr['state'] != 'OPEN' or pr['isDraft'] is not False or pr['mergeableState'] != 'clean':
                found.append(gap(f'PR not ready: {pr["state"]}, draft={pr["isDraft"]}, merge state {pr["mergeableState"]}', False))
            if spent['raised']:
                found.append(gap('unattended merges paused: change failure rate over 15%'))
            if audit['findings']:
                found.append(gap('unresolved verdict: ' + ', '.join(audit['findings'])))
            found += [g for g in uncounted(root, item_id, ref=ref) if g not in found]
            audit.update(pr=ref, head=head, item=item_id, gates=gates, budget=spent, gaps=blocking(found), process=[g['text'] for g in found if g['kind'] == 'process'],
                         ci=[{k: v for k, v in c.items() if k != 'url'} for c in rollup])
            return found
        if pr.get('state') == 'MERGED':  # what it lacked when it merged is an escape for the retro (#1050)
            return [dict(g, text='post-merge: ' + g['text']) for g in blocking(found)]
        return excepted(root, ref, head, found)
    except (gh.GhError, KeyError, TypeError) as exc:
        return [gap(f'evidence unreadable: {exc}', actionable=False)]

def excepted(root, ref, head, found):
    """Drop each gap the owner accepted at this head by its exact text or its gate gap's exact gates, never by a part
    of either (case, spacing, end marks and a printed [waiting] aside); each acceptance is an exception on the record."""
    accepted = {norm(row['data']['gap']) for row in ws.rows(root, 'ruling') if isinstance(row['data'].get('gap'), str)
                and row['data'].get('kind') == 'exception' and row['data'].get('approved')
                and row['data'].get('pr') == ref and head.startswith(row['data'].get('head') or '-')} - {''}
    kept = [g for g in found if not {norm(g['text']), norm((GATES.match(g['text']) or ('', ''))[1])} & accepted]
    gone = any(GATES.match(g['text']) for g in found if g not in kept)  # its "verdict ... not counted" lines go with it (#1168)
    return [g for g in kept if not (gone and g['text'].startswith('verdict ') and ' not counted: ' in g['text'])]

def owner_approved(root, repo, pr):
    login, head, ref = owner_login(root), pr['headRefOid'], f'{repo}#{pr["number"]}'  # a review or ruling at the head only (#886)
    return any((r.get('author') or {}).get('login') == login and r.get('state') == 'APPROVED'
               and head.startswith(r.get('commit') or '-') for r in pr.get('reviews') or ()) or \
        any(row['data'].get('pr') == ref and head.startswith(row['data'].get('head') or '-') and row['data'].get('approved')
            and 'kind' not in row['data'] for row in ws.rows(root, 'ruling'))  # an owner review ruling has no kind
