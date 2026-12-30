"""The few doors WUWEI holds. Everything else passes; the harness's own permission rules decide
who may call which tool. A door that cannot read its evidence stays shut; a guard that cannot
read a command lets it through unless it names a door program (the audit still sees it)."""

from fnmatch import fnmatchcase
from functools import reduce
from itertools import pairwise
import contextlib, json, ntpath, os, re, shlex, subprocess
from os.path import realpath
from pathlib import Path, PurePosixPath, PureWindowsPath
from posixpath import join, normpath  # a command reads the same on every OS
from tempfile import gettempdir
from urllib.parse import quote, unquote

from wuwei import evidence, gh, plan, ws

SHELLS = {'sh', 'bash', 'zsh', 'dash'}
WRAPPERS = {'env', 'command', 'builtin', 'exec', 'nohup', 'time', 'sudo', 'xargs', 'nice', 'timeout', 'stdbuf', 'setsid', 'coproc'}
CONTROL, REDIRECTS = {'&&', '||', ';', '|', '&', ';;', '(', ')', '|&'}, {'>', '>>', '>|', '&>', '&>>', '<', '<>', '>&', '<&', '<<', '<<<'}
OPS = r'&>>|<<<|&&|\|\||>>|<<|>&|<&|<>|>\||&>|\|&|[();<>|&]'  # sh's operators in a run of punctuation, longest first (;; splits the same)
INFRA = {'terraform': {'apply', 'destroy', 'import'}, 'tofu': {'apply', 'destroy', 'import'},
         'pulumi': {'up', 'destroy'}, 'kubectl': {'apply', 'delete', 'create', 'replace', 'patch', 'scale'},
         'helm': {'install', 'upgrade', 'uninstall', 'rollback'}}
NETWORK = {'gh', 'curl', 'wget', 'nc', 'ssh', 'scp', 'http', 'https'}
WRITERS, FIND = {'tee', 'truncate', 'rm', 'mv', 'cp', 'dd', 'chmod', 'ln', 'shred'}, {'-delete', '-exec', '-execdir', '-ok', '-okdir', '-fprint', '-fprint0', '-fprintf', '-fls'}
READERS = {'cat', 'head', 'tail', 'grep', 'rg', 'find', 'du', 'jq', 'wc', 'diff', 'cmp', 'ls', 'stat', 'test', '[', 'shasum', 'sha256sum', 'cd', 'pushd'}  # a seat's only programs on records
READ = {'git', 'gh', 'wuwei', 'sed', 'find', 'eval', 'trap', 'alias'} | SHELLS | set(INFRA) | NETWORK | WRITERS  # the programs a door reads
UNREAD, ASSIGNED = ([], ['<an unreadable sh -c body>']), ([], ['<an unreadable assignment>'])  # the segment each leaves for the raw-text rule
def nonblank(value):
    return isinstance(value, str) and value.strip()
def files(value):
    return isinstance(value, list) and value and all(isinstance(f, dict) and nonblank(f.get('path')) and isinstance(f.get('content'), str) for f in value)
PR_NUMBER = {'pullNumber': lambda n: type(n) is int and n > 0}
PUSH = {'branch': nonblank, 'message': nonblank}
MCP = {'merge': {'merge_pull_request': PR_NUMBER, 'enable_pr_auto_merge': PR_NUMBER},
       'create': {'create_pull_request': {'head': nonblank, 'base': nonblank, 'title': nonblank}},
       'push': {'push_files': dict(PUSH, files=files), 'create_or_update_file': dict(PUSH, path=nonblank, content=lambda v: isinstance(v, str)),
                'delete_file': dict(PUSH, path=nonblank)},
       'ready': {'update_pull_request': PR_NUMBER, 'request_copilot_review': PR_NUMBER}}
DOORS = {'edit': ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'), **{family: tuple(ops) for family, ops in MCP.items()}}
REQUIRED = {name: {'owner': nonblank, 'repo': nonblank, **fields} for ops in MCP.values() for name, fields in ops.items()}
OPTIONAL = {'draft': lambda v: isinstance(v, bool), 'reviewers': lambda v: isinstance(v, list) and all(map(nonblank, v)),
            'body': lambda v: isinstance(v, str), 'title': nonblank, 'base': nonblank}
def opencode_mcp(name, data):
    return name in REQUIRED and all(check(data.get(k)) for k, check in REQUIRED[name].items()) and all(
        check(data[k]) for k, check in OPTIONAL.items() if k in data)
DOOR_WORDS = ((r'\bgit\b', r'\bpush\b'), (r'\bgh\b', r'\b(pr|api|repo)\b'), (r'\bwuwei(\.__main__)?[\'"]?(\s|\\\n)+[\'"]?hook\b',), (r'\.wuwei[/.]*(/ledger|/canary|(?![\w./-]))',))
SECRETS = re.compile(r'gh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{22,}|sk-ant-[\w-]{20,}|sk-[A-Za-z0-9]{32,}'
                     r'|AKIA[0-9A-Z]{16}|xox[abpr]-[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|AIza[\w-]{35}')
LEDGER, CACHE, OWNED = ('ledger', 'ledger.jsonl', 'canary'), ('ledger', 'ledger.jsonl', 'canary', 'cache'), ('config.toml', 'plan.json', 'goals.md')  # below .wuwei: none, no seat
CLI = r'(wuwei(\.__main__)?|executable[)`]?)[\'"]?(\s|\\\n)+(--\s+)?[$\'"]*'  # a wuwei call up to its first word, in an unreadable command's text
SEAT_WORDS = ((r'\.wuwei[/.]*/(config|plan|goals)\b',), (CLI + r'(config|plan|sync|ask|watch)\b',), (CLI + r'init\b', r'--r\w*'))  # door words for a seat only
SEAT_CLI = r'(^|(^wuwei|executable[)`]?|\0-[^\0-]*m\0?(runpy\0)?(cli\.)?wuwei(\.__main__)?)\0)(--\0)?(config\0|ask\0|init\0([^\0]*\0)*--r(u(l(e(s(e(t(s)?)?)?)?)?)?)?(\0|$)|sync(\0|$)|watch(\0|$)|plan\0([\s\S]*\0)?(add|park|drop|done|restore|run|session|tier|approve)(\0|$))'  # a seat's wuwei calls that set a key, the plan or the day
WRITE, REPO = ('POST', 'PUT', 'PATCH', 'DELETE'), r'repos/([^/]+/[^/]+)'
API = ((r'(.*/)?\.\.(/.*)?', WRITE, 'dots'), (REPO + '/pulls', ('POST',), 'create'), (REPO + r'/pulls/[^/0-9]*([0-9]+)[^/]*/(merge|ccr/auto_merge)', ('PUT',), 'merge'),
       (REPO + r'/pulls/[^/0-9]*([0-9]+)[^/]*/(ccr/ready_for_review|requested_reviewers)', ('POST',), 'ready'),  # 7abc, %207: PR 7
       (REPO + '/(merges|git/refs(?:/.+)?|contents/.+)', WRITE, 'push'), (REPO, ('DELETE',), 'delete'),
       (r'.*(/branches/.+/protection|/rulesets|/statuses/|/collaborators|/hooks|/keys|/actions/secrets|/environments).*',
        WRITE, 'rules'))  # gh api routes to a door, matched on the whole endpoint
API_VALUED = set('XfFHqtp') | {'method', 'raw-field', 'field', 'input', 'header', 'jq', 'template', 'preview', 'hostname', 'cache'}
MUTATIONS = re.compile(r'\w*(mergePullRequest|enablePullRequestAutoMerge|createPullRequest|updateRef|deleteRef|createCommitOnBranch'
                       r'|mergeBranch|enqueuePullRequest|BranchProtectionRule|RepositoryRuleset|(?:create|update|delete)Environment|markPullRequestReadyForReview|requestReviews)\w*')
TRUE, FALSE = ('1', 't', 'T', 'true', 'TRUE', 'True'), ('0', 'f', 'F', 'false', 'FALSE', 'False')  # pflag's; any other makes gh exit
VALUED = set('aBbFHlmpTtR') | {'assignee', 'base', 'body', 'body-file', 'head', 'label', 'milestone', 'project', 'template', 'title', 'repo'}
PR_VALUED = {'A', 'r', 'reviewer', 'recover', 'subject', 'match-head-commit', 'author-email', *(f'{verb}-{what}' for verb in (
    'add', 'remove') for what in ('reviewer', 'assignee', 'label', 'project'))}  # gh pr create, edit and merge add these
UNVALUED = set('defw') | {'draft', 'editor', 'fill', 'web', 'dry-run', 'fill-first', 'fill-verbose', 'no-maintainer-edit'}  # gh pr create's
OPEN = 'opens ready for review only once its gates pass at its head: open a draft now (gh pr create --draft, gh api -F draft=true)'
READY = 'leaves draft or asks reviewers only once its gates pass at the PR head (gates run before review)'
PUSHED = 'refused: every change reaches it through a pull request with its evidence. Push a branch and open a PR.'
PUSH_VALUED = {'o', *(n[:i] for n in ('push-option', 'repo', 'receive-pack', 'exec', 'recurse-submodules') for i in range(1, len(n) + 1))}
REF_RULES = ('{}', 'refs/{}', 'refs/tags/{}', 'refs/heads/{}', 'refs/remotes/{}', 'refs/remotes/{}/HEAD')  # refs.c ref_rev_parse_rules
WINDOWS = os.name == 'nt'
TEMP = ()  # folders whose local remotes take any push; () is gettempdir() and /tmp, where a session's scratch and mktemp -d lie
GIT_OPTS = re.compile(r'(?=(?P<steer>(-c|--config-env)[=\0](?i:(?P<run>alias|include\w*)\.|(remote|branch|url)\.|push\.default)))?((?P<pair>-[Cc]|'
                      r'--(git-dir|work-tree|namespace|config-env|attr-source|shallow-file))|-[pPhv]|--(paginate|no-pager|bare|no-replace-objects|'
                      r'((no-)?literal|(no)?glob|icase)-pathspecs|no-optional-locks|(exec|html|man|info)-path|help|version|(git-dir|work-tree|namespace|'
                      r'config-env|attr-source|exec-path|list-cmds)=[^\0]*))\0')  # git 2.43's options (git.c) on word\0next\0: a -c that steers, a pair, a word
OWNER_CLASSES = ('one-way:', 'scope:', 'goal:', 'trust:', 'infra:', 'owner review:', 'exception:', 'plan:', 'breaking:')
GITHUB = lambda root: 'owner-on-github' in ws.config(root)['allow']  # noqa: E731 (gh-ask-out)
NOT_OWNERS = ('''question sent back: the process answers it, not the owner.
Take your recommendation, record it under Assumptions in the spec or PR body (what you assumed, why, what would overturn it) and go on. Ask the owner only for a
decision of one of these classes, named at the start of the question: ''' + ', '.join(OWNER_CLASSES)
              + '. The plan is your mandate: never ask whether to continue planned work.')
HARNESS = ("the harness's session transcripts (.claude/projects, .codex/sessions) are written only by the harness: WUWEI confirms owner answers and "
           'seat stops against them. Reading passes: the Read tool, cat, grep, or python3 - < <path>. Claude Code\'s memory '
           '(<project>/memory/<file>) takes Write, Edit, a redirect, tee, sed -i, truncate or rm on its literal path, from outside memory. '
           'A script (python3, a heredoc into python) cannot edit it: use the Edit tool on its full path, or one line from outside memory: '
           "sed -i 's/old/new/' ~/.claude/projects/<project>/memory/MEMORY.md.")
LEDGER_DENIED = ("the ledger is written only by WUWEI's hooks; it is the audit record. The cache (.wuwei/cache) is written only by WUWEI: "
                 'its entries feed gate inputs (ci-, review-, default-branch). Removing a cache file passes; the next read fetches it.')
OWNER_ONLY = (" From a seat: .wuwei/config.toml, .wuwei/plan.json and .wuwei/goals.md set the gates a change owes, who reviews it and what starts, so only the owner's own session changes "
              'them (wuwei config <key> <value>, wuwei plan add, done, park, ..., wuwei sync, wuwei ask, a push to wuwei/state): ask the owner. Reads pass: wuwei plan show, wuwei plan view, wuwei config, cat, head, grep, jq, diff.')
READER_ONLY = ('from a seat, a command naming .wuwei, its config, plan, ledger or canary, or run inside .wuwei, passes only for a reading program: '
               f'{", ".join(sorted(READERS))}. A wrapper (sudo, env, timeout) counts as the program. A record path in a title or -m message counts too: '
               "drop it, or pass the text with -F or --body-file. A test fixture's .wuwei: write its files with the Write tool, or make them in the test's "
               "own code. The config and the plan change in only the owner's own session: ask the owner.")
PR_STANDARD = ws.PLUGIN / 'charters' / '_pr.md'

def records(path, below=LEDGER, cap=512, name=ws.DIR, bare=True):  # .wuwei (or name), or what lies below it (None: anything), as sh expands it
    win = windows(path)  # a backslash is / on Windows and a name character elsewhere: either reading that names it counts
    return win != path and _records(win, below, cap, name, bare) or _records(path, below, cap, name, bare)

def windows(path):  # as Windows reads a path: \ is /, a drive-relative X: goes, and a name drops its :stream, trailing dots and spaces
    parts = re.sub(r'^[A-Za-z]:', '', path.replace('\\', '/')).split('/')
    return '/'.join(p if p in ('.', '..') else re.sub(r':.*', '', p).rstrip('. ') or p for p in parts)

def named(n, p):  # p names n as sh globs it, in any case (macOS and Windows), or as a Windows 8.3 short name (WUWEI~1 for .wuwei)
    short = re.fullmatch(r'([^~.]{1,6})~[0-9]+(\.[^.]*)?', p)
    return fnmatchcase(n, p) or fnmatchcase(n, p.lower()) or bool(short) and n.replace('.', '').upper().startswith(short[1].upper())

def _records(path, below, cap, name, bare):  # bare False: .wuwei itself only in a spelling with more than . * ? (a regex .* is no path)
    if m := re.search(r'\{(?:([^{},]*,[^{}]*)|(\w)\.\.(\w)(\.\.-?[0-9]+)?)\}', path):  # brace expansion, innermost first: {a,b}, {z..a..2}
        alts = m[1].split(',') if m[1] is not None else [*map(chr, range(lo := ord(min(m[2], m[3])), min(ord(max(m[2], m[3])), lo + cap) + 1))]
        return len(alts) > cap or any(records(path[:m.start()] + a + path[m.end():], below, cap // max(len(alts), 2), name, bare) for a in alts)
    path = re.sub(r'(?<![^/])([^/[]*)\[(?=[^/]*?\[[:=.])[^/]*\]', r'\1*', path.replace('[^', '[!'))  # [^x] is [!x]; [[:a:]x] [[=a=]] [[.a.]]: *
    parts = [p for p in re.split(r'[/=]', normpath(path)) if p not in ('', '.')]  # //, /./, .. and of= too
    if name == '.opencode' and parts and (any(named(n, parts[-1]) for n in ('opencode.json', 'opencode.jsonc')) or any(
            named('opencode', a) and (named('plugin', b) or named('plugins', b)) for a, b in pairwise(parts))):
        return True
    return any((p[:1] == '.' or '~' in p) and named(name, p) and (below is None or (bare or bool(re.search(r'[^.*?]', p))) if i + 1 == len(parts) else below is None or any(  # * ? [..] skip a leading dot
        named(n, parts[i + 1]) for n in below)) for i, p in enumerate(parts))

OPENCODE = 'OpenCode configuration and plugins are protected: the owner changes them outside this session.'
def opencode_path(path):  # a project's .opencode, the user's .config/opencode (and .config, its parent), a config file or plugin folder by name
    return records(path, None, name='.opencode') or records(path, ('opencode',), name='.config')
def opencode_write(lands, paths):
    return len(lands) > 64 or any(map(opencode_path, lands)) or any(opencode_path(join(d, p)) for p in paths for d in lands)
def harness(path, cap=512, keep=False):  # protected transcript roots and their parents, in the spellings records reads
    full = re.sub(r'^(~|\$HOME|\$\{HOME\})(?=/)', lambda m: os.environ.get('HOME') or str(Path.home()), path)  # keep: a file in
    full = full.replace('\\', '/') if WINDOWS else full  # <project>/memory, as a literal path; \ is a separator on Windows only
    return records(path, ('sessions',), cap, '.codex') or records(path, ('projects',), cap, '.claude') and not (keep and re.fullmatch(r'([A-Za-z]:)?/[\w./@+-]*' if WINDOWS else r'/[\w./@+-]*', full) and (  # resolves, links read
        real := Path(realpath(full))).parent.name == 'memory' and real.parent.parent.parent == Path(realpath(ws.PROJECTS)))

def progname(word):  # the program a word runs: macOS and Windows find it in any case, Windows by name.exe and a backslash path too
    return re.sub(r'\.exe$', '', PurePosixPath(word.replace('\\', '/')).name.lower())

def deny(reason):
    return {'decision': 'deny', 'reason': reason}

def _git(cwd, *args, failed=''):  # failed on launch error or timeout. None also rejects a nonzero exit
    env = {**os.environ, 'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': 'none'}  # no read reaches a remote, a lazy fetch included
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        return subprocess.run(['git', '-C', cwd, *args], env=env, capture_output=True, timeout=5, check=failed is None).stdout.decode('utf-8', 'replace').strip()
    return failed

UNSURE = re.compile(r'[(|]|(?<![&>])&(?![&>])|sh\s+-\w*c\b|\b(then|else|do)\b|&&\s*(cd|pushd)\b[^;\n]*[;\n]')  # a cd that may not move a later push
def _enter(folder, path):  # where cd, env -C or git -C leads on this OS; Git Bash spells C:/x as /c/x
    path = os.path.expanduser(path)
    return os.path.join(folder, re.sub('^/([A-Za-z])(/|$)', r'\1:/', path) if os.name == 'nt' else path)

def origin(cwd):  # owner/repo of the origin remote at cwd, or ''
    match = re.search(r'github\.com[:/]([\w.-]+/[\w.-]+?)(\.git)?$', _git(cwd, 'remote', 'get-url', 'origin'))
    return match[1] if match else ''

def current_branch(cwd):
    return _git(cwd, 'rev-parse', '--abbrev-ref', 'HEAD')

EXECUTABLE = r'\$\(cat [\w./-]*\.wuwei/executable\)|`cat [\w./-]*\.wuwei/executable`'  # a seat's wuwei, read from the file WUWEI wrote
HEREDOC = re.compile(r'''<<(-?)[ \t]*(?:'([^'\n]*)'|"([^"\\\n]*)"|\\?([\w.@%+:/-]+))(?=[\s;&|()<>]|$)''')  # its whole delimiter
SHELL_TEXT = re.compile(r'''(?P<word>'[^']*'|"(\\[\s\S]|[^"\\])*"|\\[\s\S]|<<<|[^'"\\#<`()\n${}]+)|(?P<other>[\s\S])''')

def _body_end(dash, delim, text, i):
    return re.compile('^' + r'\t*' * bool(dash) + re.escape(delim) + r'$\n?', re.M).search(text, i)

def heredocs(command):
    """sh's comments dropped and each here-document outside quotes, ( ) and backticks made a here-string: its body is the stdin
    of the command on its line, never commands (#1068, #1117). From a delimiter line that never comes, the rest stays as text."""
    out, i, depth, pending, lost, word, subs, brace, case = [], 0, 0, [], False, False, [], 0, False
    while i < len(command):
        if command[i] == '#' and not word and not brace:  # a comment starts a word: not after \x, inside ${ }, or after $( )'s )
            i = command.find('\n', i) % (len(command) + 1)
            continue
        if not depth and not lost and (m := HEREDOC.match(command, i)):
            pending.append((len(out), m[1], ''.join(d for d in m.groups()[1:] if d is not None), not re.search(r'''['"\\]''', m[0])))
        else:
            m, t = SHELL_TEXT.match(command, i), command[i - 1:i]
            case = case or m[0][0] not in '\'"\\' and bool(re.search(r'\bcase\b|\[\[', m[0]))  # from a case or [[ on, a ) may close a
            depth = (depth + (m[0] == '(') - (m[0] == ')' and not case and depth % 2048 > 0)) ^ (2048 * (m[0] == '`'))  # pattern: it closes nothing
            subs += [t not in ' \t\n;&|()'] * (m[0] == '(')  # a ( glued to a word ($( <( x=( @( ...) is part of it; a subshell's ( ) are not
            brace += (m[0] == '{' and t == '$') - (m[0] == '}' and brace > 0)
            word = (case or (subs.pop() if subs else False)) if m[0] == ')' else word if m[0] == '\\\n' else m[0][0] == '\\' or m[0][-1] not in ' \t\n;&|()<>'
        out.append(m[0])
        i = m.end()
        if m[0] == '\n' and not depth:  # a body starts after the newline that ends its line, outside $( ), <( ) and backticks
            for slot, dash, delim, expands in pending:  # each body in turn, up to its delimiter line (tabs dropped after <<-)
                end = _body_end(dash, delim, command, i)
                if not end or expands and re.search(r'\$\(|`', command[i:end.start()]):  # no end, or an unquoted EOF's $( ) runs:
                    lost = True  # WUWEI reads the rest as commands
                    break
                out[slot], i = '<<< ' + shlex.quote(command[i:end.start()].removesuffix('\n')), end.end()
            pending = []
    return ''.join(out)

OPENS = r'do|then|else|elif|if|while|until|!|\{'  # a command may follow these: a body opens
SHAPE = re.compile(r'(?<![\w\v])(?:\v|[^\WA-Za-z_]\w*+)*+[A-Za-z_][\w\v]*+(?:\[|\+?\v*=)')  # \v: see _joined; one try per word, or it is quadratic
VAR = r'\$(?:\w++|\{\w++(?:(?:##?|%%?|:[-+=]?|/)[\w./:*?%@,+ -]*+)?\}|[?!#@*$-])'
TOKEN = re.compile(rf"""[ \t]++|\n|(?!<<(?!<)|[<>]\()(?:{OPS})|\$\((?!\()|"|'[^']*+'|{VAR}|[\w./:@%,+=~^\]\[*?!{{}}#-]++|\\(?!\\\n)[^\n]""")
DOUBLE = re.compile(rf'(?:[^"\\`$]|\\[^`$])++|{VAR}|\$\((?!\()|"')
ALONE = re.compile(r'(?:[ \t]|\\\n)*+(?:\n|;|&&|\|\||\))')
DATA = READERS - {'find'} | set('git gh echo printf sed awk python3 python cp mv mkdir rm sort cut tr node curl tee touch chmod ln date true false wuwei export set read'.split())

def _joined(text):
    """text with a \\v for each line end behind a backslash, and for the quotes there: a word goes on over it, or starts behind it."""
    return re.sub(r"""(?<![\\'"])(?=['"]*\\)[\\'"]++\n[\\'"\n]*+""", '\v', text)

def unread_assignment(text):
    """Stop at unfamiliar syntax. Count every shape from the unfinished word onwards."""
    text, stack, docs, i, start, head, quoted, odd, inner = text + '\n', [], [], 0, None, None, False, False, False  # inner: in a $( ) in ".."
    while i < len(text):
        if start is None and text[i] == '#':
            i = text.index('\n', i)
        if start is None and text.startswith('\\\n', i) and text[i - 1:i] in ' \t\n':  # inside a word or an operator it stops the reader
            i += 2
            continue
        doc = None if quoted or stack else HEREDOC.match(text, i)
        if doc and (doc[2] or doc[3]):  # a quoted delimiter: its body is plain text
            docs.append((doc[1], doc[2] or doc[3]))
        else:
            doc = None
        if not (m := doc or (DOUBLE if quoted else TOKEN).match(text, i)) or (t := '<<' if doc else m[0]) == '(' and not quoted and (start is not None or head is not None):
            break
        if start is not None and t in ('<', '>') and text.startswith('\\\n', m.end()):  # it may join to <( ), a part of the word
            break
        if stack and quoted and '\\' in t or inner and t[0] in "'\"" and head not in DATA:  # segments() may cut such a body short
            break
        if quoted or t[0] not in ' \t\n;&|()<>':
            start, quoted = i if start is None else start, quoted ^ (t == '"')
            odd |= '\n' in t or '\\' in t and (quoted or t[0] == '\\') or t.startswith('${') and ' ' in t or bool(stack and t[0] in "'\"")
        elif start is not None:
            if head not in DATA and (a := SHAPE.match(text, start)):
                if a[0].endswith('[') or (odd or a[0].endswith('+=')) and not ALONE.match(text, i):
                    return True
            word = '' if odd else text[start:i]
            if head not in DATA and word in ('case', '[['):  # a ) in it may close nothing
                break
            head = word if head is None and not re.fullmatch(OPENS, word) else head
            start, odd = None, False
        if t == '$(' or not quoted and t == '(':
            stack.append((start, head, quoted, inner))
            start, head, quoted, odd, inner = None, None, False, False, inner or quoted
        elif not quoted and t == ')':
            if not stack:
                break
            start, head, quoted, inner = stack.pop()
            odd = start is not None  # a subshell's ) ends no word
        elif not quoted and (t in CONTROL or t == '\n' or t in REDIRECTS):
            head = (head or '') if t in REDIRECTS else None
        i = m.end()
        if t == '\n' and not quoted:
            while docs and not stack and (end := _body_end(*docs[0], text, i)):
                i = end.end()
                docs.pop(0)
            if docs:
                break
    rest = text[next((s for s, *_ in stack if s is not None), i if start is None else start):]
    return bool(SHAPE.search(rest := _joined(rest)) or SHAPE.search(re.sub(r'''[\\'"]''', '', rest)))

def segments(command, depth=0, stdout=False):
    """Each simple command as (argv, redirect targets), with sh -c bodies and wrappers unwrapped."""
    if depth > 64:  # eval or sh -c nested 65 deep: bash() refuses it, rather than reading it slowly or overflowing Python's stack
        raise RecursionError('nested too deep')
    assigned, command = unread_assignment(command), heredocs(command)
    if stdout:  # Advice reads non-stdout redirects as inputs in each shell body.
        command = re.sub(r"""'[^']*'|"(\\[\s\S]|[^"\\])*"|\\[\s\S]|(?<![^\s;&|()<>])((?!1>)[0-9]+>(?:[>&|])?|(?:1)?>&(?=[0-9-]))""",
                         lambda m: '<' if m[2] else m[0], command)
    try:
        lexer = shlex.shlex(re.sub(r"'[^']*'|\"(\\[\s\S]|[^\"\\])*\"|\\[\s\S]|\n|(?<![^\s;&|()<>])(?<![<>]&)([0-9]+|\{[A-Za-z_]\w*\})(?=[<>])|" + EXECUTABLE,
            lambda m: {'\n': ' ; ', '\\\n': ''}.get(m[0], '' if m[0][0] in '{0123456789' else f'"{m[0]}"' if m[0][0] in '$`' else m[0] + '\v' * bool(re.fullmatch(r'''['"\\][();<>|&]+['"]?''', m[0]))), command),
            posix=True, punctuation_chars=True)  # $(cat .wuwei/executable) is one word, as "$( )" is: the program WUWEI wrote
        lexer.whitespace_split = True  # sh's lines: an unquoted newline ends a command; the 2 of 2>&1 and {fd} of {fd}>x are a redirect, not a word
        lexer.commenters = ''  # '#' inside a word is literal in sh: owner/repo#42 must not hide the rest (#1038)
        tokens, current, joins = [], [], []  # joins: where eval goes on behind a quoted operator (its \v) or a $( )
        for word in lexer:
            tokens += re.findall(OPS, word) if re.fullmatch(r'[();<>|&\v]+', word) else [word.replace('\v', '')]
            joins += ['\v' in word or t == '(' for t in tokens[len(joins):]]
        tokens, joins, shape = tokens + [';'], joins + [False], re.search(r'\w\+?[=[]', re.sub(r'''[\\\n'"]''', '', command))
        dollar = any(m[0][0] == '$' for m in re.finditer(r'\$[\'"]|\'[^\']*\'|"(\\[\s\S]|[^"\\])*"|\\[\s\S]', command))
        # '' keeps the last pair: zip stops at its shortest list, so without it `x >` reads as clean (8,400 of 82,944 probes change)
        glued = any(a in REDIRECTS and (b in REDIRECTS and c != '(' or b in CONTROL - {'('})
                    for a, b, c in zip(tokens, tokens[1:], tokens[2:] + ['']))
        out = [UNREAD] * (dollar or glued) + [ASSIGNED] * assigned
        for token, ahead in zip(tokens, joins):  # $'..', $".." or a redirect with no word after it (<(x) is one) is unread; its segments are still read
            if token in CONTROL:  # <( ;> &&( |& ); split into the operators sh reads
                out[len(out):], current = _unwrap(current, depth, stdout, ahead and shape) if current else [], []  # in place: a copy per token is quadratic
            else:
                current.append(token)
        for m in re.finditer(r"'[^']*'|\"(\\[\s\S]|[^\"\\])*\"|\\[\s\S]|`[^`]*`?", command):  # $( ) in "..", and `..`: commands sh runs
            t = re.sub(r'\\[\s\S]', '', m[0])  # \` and \$ in ".." are literal
            subs = [t[1:-1] if t[-1:] == '`' and t[1:] else None] if t[:1] == '`' else re.findall(r'`([^`]*)`', t) + [
                t[t.find('$(') + 2:t.rfind(')')] if t.rfind(')') > t.find('$(') else None] * ('$(' in t) if t[:1] == '"' else []
            for s in subs:  # from the first $( to the last ): an over-read, never an under-read
                out += n if s is not None and (n := segments(s, depth + 1, stdout)) is not None else [UNREAD]
        return out
    except ValueError:
        return [ASSIGNED] + [UNREAD] * (depth > 0) if assigned else None  # an unread body counts as a write

def _unwrap(tokens, depth, stdout, joined):
    argv, targets, fed, i = [], [], [], 0
    while i < len(tokens):
        if tokens[i] in REDIRECTS and i + 1 < len(tokens):
            targets[len(targets):], i = [tokens[i + 1]] * (not re.fullmatch(r'<[<&]*', tokens[i])), i + 1  # an input redirect's word is only read
            fed += [tokens[i]] * (tokens[i - 1] == '<<<')  # a here-string, or a here-document's body: the program's stdin
        else:
            argv.append(tokens[i])
        i += 1
    argv = argv[next((i for i, a in enumerate(argv) if not re.fullmatch(r'[A-Za-z_]\w*=.*|' + OPENS, a)), len(argv)):]
    if full := argv and progname(argv[0]) in WRAPPERS and argv:  # a wrapper's options hide nothing: the command is the first program read
        argv = next((argv[i:] for i, a in enumerate(argv) if not a.startswith('-') and '=' not in a  # not an option or VAR=
                     and (progname(a) in READ or progname(a).startswith('python'))), argv)
    cut = [(full[:len(full) - len(argv)], [])] if full and full != argv else []  # the words before the cut, for a seat's records check
    program, code = progname(argv[0]) if argv else '', '\n'.join(fed)
    xargs = 'xargs' in map(progname, (full or argv)[:len(full or argv) - len(argv) + 1]) and (  # xargs runs words it reads on stdin
        program in {'git', 'gh', 'wuwei', 'eval', *SHELLS} or program.startswith('python'))  # through a door program: unread
    python = fed and program.startswith('python')  # its stdin is its code, read as python -c's: a door it names as a program is unread
    var = program == 'alias' or any(re.match(r'(?!(' + EXECUTABLE + r')$)(`|\$(\(|$|(\w+|\{[^}]*(\}|$)|[@*])(?![\w/])))', a) for a in (  # a program,
        argv if program in WRAPPERS else argv[:2] if program in ('git', 'gh', 'wuwei') else argv[:1]))  # or a door's subcommand, made by $x "$@" $( ) `..`, or an alias
    joined = joined or program == 'eval' and any('$(' in a or '`' in a for a in argv) and any(SHAPE.search(a) for a in argv)  # a "$( )" is one word
    cut += [ASSIGNED] * bool(joined and any(re.match(r'eval$|(e(v(al?)?)?)?([$`][^/]*|\{(?=[^/\s":]*(,|\.\.))[^/\s]*)$', a) for a in (  # eval, or a word that may become it,
        argv if program in WRAPPERS else argv[3:4] if program == 'function' else argv[:1])))  # joins the rest of the line to its words: an assignment there is unread
    unread = [UNREAD] * bool(xargs or var or (re.search(r'''['"][^'"\n]*?\b(git|gh)['"]?[\s,]*['"]?\s*(push|pr|api|repo)\b|''' + DOOR_WORDS[2][0], code, re.I)
                                       if python else fed and program not in READERS | {'tee', 'gh', 'git'}))  # others' stdin is data
    body = next((i for i, a in enumerate(argv) if i and not a.startswith('-')), 0)  # bash -c, -lc, -e -c
    if body and (program in ('eval', 'trap') or program in SHELLS and any(re.fullmatch(r'-\w*c\w*', a) for a in argv[1:body])):
        text = ' '.join(argv[body:]) if program == 'eval' else argv[body]
        cut += [ASSIGNED] * ('\\\n' in text and unread_assignment(text.replace('\\\n', '')))  # a line that ".." joined before the shell reads it
        return cut + (n if (n := segments(text, depth + 1, stdout)) is not None else [UNREAD]) + (
            [([], targets)] if targets else []) + unread  # eval runs its words joined, sh -c its body, and later trap its action
    return cut + [(argv + fed * bool(python), targets)] + ([UNREAD] if program in SHELLS | {'source'} or argv[:1] == ['.'] else unread)  # its
    # commands come from stdin or a file

def _staged(parts):  # a file this command writes, then names to any program but git or a reader (a wrapper, cp, gh -F may run it)
    staged, name = set(), lambda w: PurePosixPath(re.sub('^[^=@]*[=@]', '', w)).name
    for argv, targets in parts:
        program = progname(argv[0]) if argv else ''
        reads = program == 'git' or program in READERS and not (program == 'find' and FIND & {*argv})
        if any(w and name(w) in staged for w in (argv[:1] if reads else argv)):
            return True
        staged |= {name(t) for t in targets if not re.fullmatch(r'[0-9]*-?|/dev/\w+', t)} | ({name(w) for w in re.findall(
            r'[^\s\'"(),;]*[./][^\s\'"(),;]*', ' '.join(argv[1:]))} if program in ('tee', 'dd') or program.startswith('python') else set())  # paths
    return False

def _branch(root, repo):
    return evidence._cached(root, 'default-' + repo.replace('/', '__'), lambda: gh.default_branch(repo), 30)

def _default(root, repo):
    with contextlib.suppress(gh.GhError):
        if repo and (branch := _branch(root, repo)):
            return {branch}
    return {'main', 'master'}

def _delegated(root, repo):
    if os.environ.get('GH_HOST', 'github.com') != 'github.com' or not re.fullmatch(r'[\w.-]+/[\w.-]+', repo):
        return ''
    with contextlib.suppress(gh.GhError, AttributeError, KeyError, TypeError):
        branch = _branch(root, repo)
        return branch if branch and evidence._cached(root, 'policy-pr-' + quote(repo, safe='') + '~' + quote(branch, safe=''),
                                                     lambda: gh.enforces_pr(repo, branch), 30) else ''
    return ''

def _sources(cwd, words):  # each symbolic ref's final target, and the ref git resolves each word to; None if git did not finish
    listed = _git(cwd, 'for-each-ref', '--format=%(refname) %(symref)', failed=None)
    found = _git(cwd, '-c', 'core.warnAmbiguousRefs=false', 'rev-parse', '--symbolic-full-name', '--revs-only', '--end-of-options', *words, failed=None)
    return None if None in (listed, found) else (dict(re.findall(r'(?m)^([^ \n]+) ([^ \n]+)$', listed)), found.split(), 'refs/tags/' in listed)

STATES = ('refs/heads/wuwei/state', 'heads/wuwei/state', 'wuwei/state')  # each spelling a glob destination may start a state branch with

def push_credit(cwd, remote):
    # Only HEAD. Other branches, tags and work pushed from another branch are outside this check. rev-list, unlike log, follows no display setting.
    log = _git(cwd, '--no-replace-objects', 'rev-list', '--encoding=UTF-8', '--format=%h%x00%B%x00', 'HEAD', '--not', '--remotes', '--', failed=None)
    if log is None and _git(cwd, 'rev-parse', '--revs-only', 'HEAD', failed=None) != '':  # an unborn HEAD has no revision
        return {**deny('push refused: git could not read HEAD history. If commits are missing on this machine, fetch them first from the remote that has them. '
                       'Check the repository and retry the push.'), 'commit': None}
    for sha, message in re.findall(r'([a-f0-9]+)\0([^\0]*)\0', log or ''):
        if reason := evidence.credit(message):
            return {**deny(f"{sha} contains {reason.removeprefix('remove ')} Run git fetch {remote} '+refs/heads/*:refs/remotes/{remote}/*' "
                           f"and push again. If the fetch succeeded and {sha} is still named, it is on no branch of {remote}. "
                           "If unpublished elsewhere, amend the tip or reword the earlier commit."), 'commit': sha}

TAG_QUESTION = 'infra: Create tag {} in {} at {}?'
TAG_PATTERN = re.compile(TAG_QUESTION.replace('?', '[?]').format(r'[\w@][\w@./+-]*', r'[\w.-]+/[\w.-]+', '[a-f0-9]{40}'))
TAG_DENIED = ('Tag write refused. Ask the owner with AskUserQuestion "' + TAG_QUESTION.format('<tag>', '<owner/repo>', '<40-digit-sha>') +
              '" then use gh api repos/<owner>/<repo>/git/refs -f ref=refs/tags/<tag> -f sha=<sha> once on the default branch. Never move or delete a tag.')

def _tags(root, repo, tags):
    questions = [TAG_QUESTION.format(tag, repo, sha) for tag, sha in tags.items()]
    if os.environ.get('GH_HOST', 'github.com') != 'github.com' or not all(map(TAG_PATTERN.fullmatch, questions)):
        return deny(TAG_DENIED)
    with contextlib.suppress(gh.GhError, KeyError, TypeError, AttributeError, OSError):
        if not set(questions) <= ws.tag_approvals(ws.ledger(root)):
            return deny(TAG_DENIED)
        branch = gh.default_branch(repo)  # no cached or fallback branch for a release
        if not branch:
            return deny(TAG_DENIED)
        tip = gh.run(['api', f'repos/{repo}/branches/{quote(branch, safe="/")}', '--jq', '.commit.sha'])
        if not re.fullmatch('[a-f0-9]{40}', tip):
            return deny(TAG_DENIED)
        for sha in set(tags.values()):
            diff = gh.compare(repo, sha, tip)
            if diff['status'] not in ('ahead', 'identical') or diff['base_commit']['sha'] != sha:
                return deny(TAG_DENIED)
        if ws.record(root, 'tag.used', {'questions': questions}):
            return None
    return deny(TAG_DENIED)

def _follow_tags(root, cwd, name, repo, refspecs):
    # Git follows only annotated tags reachable from a pushed tip and missing at the destination.
    merged = ['--merged=' + r.split(':')[0] for r in refspecs]
    with contextlib.suppress(gh.GhError, KeyError, TypeError, OSError):
        rows = _git(cwd, '--no-replace-objects', 'for-each-ref', *merged, '--format=%(objecttype) %(refname:strip=2) %(*objectname)', 'refs/tags', failed=None)
        if rows is None:
            return deny(TAG_DENIED)
        tags = dict(re.findall(r'(?m)^tag (\S+) (\S+)$', rows))
        if not tags:
            return None
        if repo:
            published = {t['name'] for t in gh.pages(f'repos/{repo}/tags')}
        else:
            url = _git(cwd, 'remote', 'get-url', '--push', '--all', name)
            top = _git(cwd, 'rev-parse', '--show-toplevel')
            if not url or not top or not Path(top, url).is_dir():
                return deny(TAG_DENIED)
            published = set(_git(str(Path(top, url)), 'for-each-ref', '--format=%(refname:strip=2)', 'refs/tags').splitlines())
        missing = {tag: sha for tag, sha in tags.items() if tag not in published}
        if len(missing) > 1:
            return deny(TAG_DENIED)
        return _tags(root, repo, missing) if missing else None
    return deny(TAG_DENIED)

def git_push(root, args, cwd, seat=False, command='', seen=()):  # git 2.43 (refspec.c): the last colon splits a refspec; main, heads/main and refs/heads/main name main
    flags = _flags(args, PUSH_VALUED, ('--', '--end-of-options'))  # -o x, -vo x, --rep x: x is a value; after the first end, a refspec
    operands, named = [v for n, v in flags if not n], [n for n, v in flags if n]  # parse-options takes a unique prefix: --mirr is --mirror
    if any(a.startswith('--force') or re.match('-[^-]*f', a) for a in args) or any('mirror'.startswith(n) for n in named):  # git reads a cluster letter by letter: -4f, -qf6, -fo=x
        return deny('force push refused: history on a shared branch does not come back. Push a new commit instead.')
    if any(ref.startswith('+') for ref in operands[1:]):
        return deny('force push refused (a + refspec): push a new commit instead.')
    deleting = any('delete'.startswith(n) for n in named)  # -d, -vd, --del
    tags = [n for n in named if n[1:] and ('tags'.startswith(n) or 'no-tags'.startswith(n))]  # the last wins; -n is --dry-run
    refspecs = operands[1:] or ([] if tags and tags[-1][0] == 't' else ['HEAD'])  # --tags alone sends tags alone
    name = (operands or [v for n, v in flags if n in ('rep', 'repo')][-1:] or [''])[0] or ''
    name = name if re.fullmatch(r'[\w][\w.-]*', name) else 'origin'
    deletes_only = deleting or refspecs and all(re.fullmatch(':[^:]+', r) for r in refspecs)
    for folder in dict.fromkeys(filter(None, (cwd, *seen))) if not deletes_only else ():
        if (found := push_credit(folder, name)) and (found['commit'] or folder == cwd):  # a folder it only may run in need not be a repository
            return found
    # rev-parse reads no word after one it cannot resolve, where git push fails too; tag, ^x and globs are not sources. A ref named --
    words = [r for r in refspecs if not re.search('^\\^|[:*]', r) and r != 'tag']  # is read per worktree and only plumbing writes one: refused
    if (read := _sources(cwd, words)) is None:
        return deny('push refused: git could not read the refs in 5 s, so the door cannot tell whether it reaches the default branch. Push fewer refspecs.')
    (refs, targets, has_tags), head = read, current_branch(cwd)  # one read per push, whatever the number of refspecs
    targets += ['refs/heads/*'] if '--' in refspecs or any('all'.startswith(n) or 'branches'.startswith(n) for n in named) else []  # --all, --branches, --
    for ref in refspecs:
        source, colon, destination = ref.rpartition(':')
        deleting = deleting or bool(colon and not source and destination)
        if not colon:  # a source alone goes to the ref its name finds by git's rules: any candidate counts, as git may take any one
            targets += [refs[n] for rule in REF_RULES if (n := rule.format('HEAD' if ref == '@' else ref)) in refs]
        if destination in ('', 'HEAD'):
            destination = '*' if ref == ':' else head  # : pushes each branch both sides hold
        targets.append(destination if '*' in destination else 'refs/heads/' + re.sub('^(refs/)?heads/', '', destination))  # a glob is whole
    pushes_tag = (has_tags and (tags and tags[-1][0] == 't' or 'tag' in refspecs)
            or any(t.startswith('refs/tags/') for t in targets) or any(re.match(r'(refs/)?tags/', r.rpartition(':')[2]) for r in refspecs))
    remote = _push_repo(cwd, args, command)
    protected = _default(root, remote or origin(cwd))  # wuwei sync takes the plan and the config from it
    if seat and any(re.fullmatch('refs/heads/wuwei/state(?:-.+)?', t) or '*' in t and any(
            s.startswith(prefix) or prefix.startswith(s) for prefix in [t.partition('*')[0]] for s in STATES) for t in targets):
        return deny(OWNER_ONLY.strip())
    if hit := [b for b in sorted(protected) for t in targets if t == 'refs/heads/' + b or '*' in t and fnmatchcase('refs/heads/' + b, t)]:
        branch = hit[0]
        if remote and not pushes_tag and not deleting and set(targets) == {'refs/heads/' + branch} and (
                _delegated(root, remote) == branch or len(refspecs) == 1 and _first_push(remote, cwd, branch, refspecs[0])):
            return None
        return deny(f'{"deleting" if deleting else "pushing to"} the default branch {branch} ' + PUSHED)
    if pushes_tag:
        return deny(TAG_DENIED)
    follow = [n for n in named if 'follow-tags'.startswith(n) or 'no-follow-tags'.startswith(n)]
    if has_tags and follow and follow[-1].startswith('f') and not deletes_only:
        repo = _push_repo(cwd, [a for a in args if a != '--follow-tags'], command)
        return _follow_tags(root, cwd, operands[0] if operands else name, repo, refspecs)

def _first_push(repo, cwd, branch, refspec):
    source = refspec.split(':', 1)[0]
    commit = _git(cwd, '--no-replace-objects', 'cat-file', '-p', source + '^{commit}')
    with contextlib.suppress(gh.GhError):
        return (commit.startswith('tree ') and '\nparent ' not in commit.partition('\n\n')[0]
                and gh.default_branch(repo) == branch and gh.empty(repo) and not gh.rules(repo, branch))
    return False

def _push_repo(cwd, args, command):  # a single explicit push remote, after Git's URL rewrites; none with a helper or submodule recursion set
    words = [a for a in args if a not in ('-u', '--set-upstream')]
    if len(words) < 2 or not re.fullmatch(r'git +push +[\w./=@:+-]+(?: +[\w./=@:+-]+)* *', command) or any(a.startswith('-') for a in words) or _git(
            cwd, 'config', '--get-regexp', rf'^(remote\.{re.escape(words[0])}\.(vcs|receivepack)|submodule\.recurse|push\.recursesubmodules)$', failed='?'):
        return ''
    match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?', _git(cwd, 'remote', 'get-url', '--push', '--all', words[0]))
    return match[1] if match else ''

def scratch(cwd, opts, args, command):  # one plain git call pushing to git directories below TEMP: not the working one nor one holding .wuwei
    if not (args and args[0][:1] != '-' and re.fullmatch(r'[ \t]*git([ \t]+[\w./=@:+-]+)+[ \t]*', command) and not any(  # remote first, no cd,
            a[:2] == '--' and (n := a[2:].split('=')[0]) and ('receive-pack'.startswith(n) or 'exec'.startswith(n)) for a in args)):  # $, ~ or program
        return False
    inside, top, own = (_git(cwd, *opts, 'rev-parse', '--path-format=absolute', '--is-inside-work-tree', '--show-toplevel', '--git-common-dir')
                        + '\n\n').split('\n')[:3]  # git reads a relative remote from the top when the shell is inside the work tree
    urls = (named := [u for u in _git(cwd, *opts, 'remote', 'get-url', '--push', '--all', args[0]).split('\n') if u]) or args[:1]  # push urls
    moved = [e.split('\n', 1) for e in _git(cwd, *opts, 'config', '-z', '--get-regexp', r'^url\..*insteadof$|^remote\.').split('\0') if '\n' in e]
    homes = [_git(top, '--git-dir=' + join(top, m[2]), 'rev-parse', '--path-format=absolute', '--git-common-dir') if top and (  # from the top,
        m := re.fullmatch(r'(file://(?=/))?([\w./-]+)', u)) and not Path(top, m[2], '.git').exists() else '' for u in urls]  # as git enters it
    return inside == 'true' and not any(k[:4] == 'url.' and any(u.startswith(v) for u in urls) or k.endswith(('.vcs', '.receivepack')) or not named
                                        and k.startswith(f'remote.{args[0]}.') for k, v in moved) and all(  # config that sends it elsewhere
        h and own and (c := Path(realpath(h))) != Path(realpath(own)) and any(c.is_relative_to(realpath(t)) for t in TEMP or (gettempdir(), '/tmp'))
        and not any((p / ws.DIR).exists() for p in (c, *c.parents)) for h in homes)

def _flags(args, valued, ends=('--',)):  # (name, value) per flag as pflag reads it (a value takes =x, the cluster's rest or the next word)
    out, words = [], iter(args)
    for word in words:
        if word in ends or word[:1] != '-' or word == '-':
            out += [('', w) for w in (words if word in ends else [word])]
        elif long := re.fullmatch(r'--([^=]+)(?:=(.*))?', word, re.S):
            out.append((long[1], long[2] if long[2] is not None or long[1] not in valued else next(words, None)))
        elif rest := word[1:]:
            while rest:  # a short cluster: -fd, -dt x, -d=t, -Rx/y
                name, rest = rest[0], rest[1:]
                out.append((name, rest[1:] if rest[:1] == '=' else (rest or next(words, None)) if name in valued else None))
                rest = '' if rest[:1] == '=' or name in valued else rest
    return out

def _repo_number(flags, cwd=None):  # the last -R (or the URL's repository) and the first positional
    url = re.fullmatch(r'https://github\.com/([\w.-]+/[\w.-]+)/pull/([0-9]+)/?', word := next((v for n, v in flags if not n), ''))
    repo = url[1] if url else ([v for n, v in flags if n in ('R', 'repo') and v] or [''])[-1]
    return repo or (origin(cwd) if cwd is not None else ''), int(url[2]) if url else int(word) if word.isascii() and word.isdigit() else None

def _draft(args):
    """gh pr create's --draft as pflag reads it (the last wins); a reviewer, --recover, a bad flag or value or a positional: no."""
    flags = _flags(args, VALUED)
    return not any(n not in VALUED | UNVALUED or n in VALUED and v is None or n in ('d', 'draft') and v not in (None, *TRUE, *FALSE)
                   for n, v in flags) and ([v in (None, *TRUE) for n, v in flags if n in ('d', 'draft')] or [False])[-1]

def _read(cwd, path, limit=None):
    if path == '-' or not (file := Path(cwd, path)).is_file():  # gh reads - as stdin
        return ''
    with file.open(encoding='utf-8', newline='' if limit else None) as stream:
        return stream.read(limit)

def _api_words(args):
    """gh api's options, other words, fields as typed (-XPUT, --method=put, -fk=v), method and endpoint (//, %xx and . read as GitHub does)."""
    flags = _flags(args, API_VALUED)  # an empty attached value (-X=, --method=) is a value; a flag with none takes the next word
    opts, rest = [('-' * min(len(n), 2) + n, v or '') for n, v in flags if n], [v for n, v in flags if not n]
    pairs = [(f, *kv.split('=', 1)) for f, kv in opts if f in ('-f', '--raw-field', '-F', '--field') and '=' in kv]
    method = ([v.upper() for f, v in opts if f in ('-X', '--method')] or ['POST' if pairs or '--input' in dict(opts) else 'GET'])[-1]
    endpoint = '/'.join(p for p in unquote(re.sub(r'(?i)^[a-z][\w+.-]*://[^/]*|[?#].*$', '', rest[0] if rest else '')).split('/') if p not in ('', '.'))
    return opts, rest, pairs, method, endpoint

def _api(args, cwd, alone=True):
    """gh api's method, endpoint and fields, with the files it reads (-F k=@file, --input)."""
    opts, _, pairs, method, endpoint = _api_words(args)
    fields = {}
    for f, k, v in pairs:
        value = _read(cwd, v[1:]) if f in ('-F', '--field') and v.startswith('@') else v
        if '[]' in k:
            fields.setdefault(k, []).append(value)
        else:
            fields[k] = value
    files = [v for f, v in opts if f == '--input']
    data = ''.join(_read(cwd, v) for v in files)
    fields |= dict(re.findall(r'"(head|base|body)"\s*:\s*"((?:\\.|[^"\\])*)"', data))  # the --input file's JSON
    fields |= {'query': fields.get('query', '') + data.encode().decode('unicode_escape', 'replace')} if alone and data else {}  # all of it, \u read
    unread = any(not (alone and _read(cwd, p)) for f, v in opts if (p := v if f == '--input' else v[7:] if f in ('-F', '--field')
                                                                     and v[:7] == 'query=@' else None) is not None)  # stdin, missing, cd
    body = json.loads(data) if files and data.lstrip().startswith('{') else None
    draft = (bool(alone and body and body.get('draft') is True) if files  # gh reads
             else ([f in ('-F', '--field') and v == 'true' for f, k, v in pairs if k == 'draft'] or [False])[-1])  # the file in its own cwd
    owner, name = ((origin(cwd) if '{' in endpoint else '') or '{owner}/{repo}').split('/')
    write = (body if len(files) == 1 and not unread and not pairs and body is not None else None) if files else fields
    return method, endpoint.replace('{owner}', owner).replace('{repo}', name), fields, draft, unread, write, body

def gh_args(args):
    i, path = 0, []
    while i < len(args) and len(path) < 2 and args[i] != '--' and [args[j] for j in path] != ['api']:  # gh's command words first, as cobra finds them: gh pr -R o/A merge 5 (api is a leaf)
        path += [i] if args[i][:1] not in ('', '-') else []
        i += 2 if re.fullmatch(r'-[^-=]|--[^=]+', args[i]) and args[i] not in ('-h', '--help') else 1  # a flag with no value in it takes the next word
    return [args[j] for j in path] + [a for j, a in enumerate(args) if j not in path]
def gh_command(root, args, cwd, session, command='', interactive=False):
    plain, args = command == shlex.join(['gh', *args]), gh_args(args)
    if args[:1] in (['pr'], ['issue']) and (found := credit_flags(cwd, args[2:])):
        return found
    if args[:2] == ['pr', 'merge']:
        valued = (VALUED | PR_VALUED) - {'m', 'r'}  # merge's -m and -r are bools; the last --admin or --auto pflag reads wins
        flags = _flags(args[2:], valued)
        repo, number = _repo_number(flags)
        on = lambda name: ([v in (None, *TRUE) for n, v in flags if n == name] or [False])[-1]  # noqa: E731
        if on('admin'):
            return deny('--admin bypasses branch protection; WUWEI never merges around the repository rules.')
        return merge_door(root, repo or origin(cwd), number, auto=on('auto'),
                          delegate=bool(repo) and plain and not os.environ.get('GH_REPO')
                          and next((v for n, v in reversed(flags) if n in ('R', 'repo')), repo) == repo)
    if args[:2] == ['repo', 'delete']:
        return deny('deleting a repository is the owner\'s act, never an agent\'s.')
    flag = lambda *names: next((args[i + 1] for i, a in enumerate(args[:-1]) if a in names), '')  # noqa: E731
    opening = args[:2] in (['pr', 'create'], ['pr', 'new']) and (_repo_number(_flags(args, VALUED | PR_VALUED), cwd)[0], flag('--head', '-H'), flag(
        '--base', '-B'), _read(cwd, flag('--body-file', '-F')), _draft(args[2:]))
    undo = ([a[6:] for a in args if a == '--undo' or a.startswith('--undo=')] or ['no'])[-1] in ('', *('=' + t for t in TRUE))
    if args[:2] == ['pr', 'ready'] and not undo or args[:2] == ['pr', 'edit'] and any(a.startswith('--add-reviewer') for a in args):
        flags = _flags(args[2:], VALUED | PR_VALUED)
        return ready_door(root, *_repo_number(flags, cwd), rewrites=any(n in ('b', 'body', 'F', 'body-file') for n, _ in flags))
    if args[:1] == ['api'] and len(args) > 1:
        opts, rest, pairs, method, endpoint = _api_words(args[1:])
        files = [v for f, v in opts if f == '--input']
        alone = (words := shlex.split(command))[:1] == ['gh'] and all(re.fullmatch(r'[\w./=@:-]+', w) for w in words)  # one plain gh call: its files are the ones gh reads
        if method in WRITE and '..' not in endpoint.split('/') and re.fullmatch(REPO + r'/(rulesets(/[0-9]+)?|branches/[^/]+/protection|environments(/[^/]+(/deployment-branch-policies(/[0-9]+)?)?)?)', endpoint, re.I):
            if 'repo-settings' not in ws.config(root)['allow']:
                return deny(ws.SETTINGS)
            if not interactive or GITHUB(root):
                return deny('repo-settings needs an interactive owner prompt without owner-on-github. Park this as an owner-run step.')
            retry = deny(('Replace -f/-F with' if pairs else 'Use one plain gh api call with a literal endpoint and at most one') +
                         ' --input file.json (a readable UTF-8 JSON object up to 4096 bytes with unique keys and whole numbers, never stdin).')
            if not (plain and alone and endpoint.isascii()) or ':' in endpoint or rest not in ([endpoint], ['/' + endpoint]) or len(files) > 1 or set(dict(opts)) - {'-X', '--method', '--input'}:
                return retry
            try:
                raw = _read(cwd, files[0], 4097) if files else ''
                if files and (len(raw.encode()) > 4096 or not isinstance(obj := json.loads(raw, object_pairs_hook=ws.unique, parse_float=int), dict)):
                    return retry
                body = json.dumps(obj, allow_nan=False) if files else '(none)'
            except (OSError, ValueError, RecursionError):
                return retry
            action = {'DELETE': 'deletes the existing setting or rule', 'PUT': 'creates or replaces the setting or rule', 'PATCH': 'changes an existing rule'}.get(method, 'creates a rule')
            return leak(root, body) or {'decision': 'ask', 'reason': mask(f'gh api {method} {endpoint} {action}. Body: {body}', ws.canary(root))}
        method, endpoint, fields, draft, unread, write, body = _api(args[1:], cwd, alone)
        if method in WRITE and endpoint.lower() != 'graphql' and (found := credit_fields(body or fields)):
            return found
        if endpoint.lower() == 'graphql' and unread:
            return deny('a gh api graphql query WUWEI cannot read (stdin, a missing file, a file outside one plain gh call): pass -f query=...')
        if method in WRITE and re.match('(?i)repositories/', endpoint):
            return deny(f'gh api {method} {endpoint}: spell the endpoint repos/<owner>/<repo>/... so WUWEI can read which door it is.')
        if endpoint.lower() == 'graphql' and (named := MUTATIONS.search(fields.get('query', ''))):
            return deny(f'gh api graphql {named[0]} goes around the doors: use gh pr merge, gh pr create --draft, gh pr ready or gh pr '
                        'edit --add-reviewer (in a cloud session gh api -X POST repos/<o>/<r>/pulls[/<n>/ccr/ready_for_review]).')
        door, m = next(((d, m) for pattern, methods, d in API if method in methods and (m := re.fullmatch(pattern, endpoint, re.I))),
                       ('', None))
        # Only a plain, explicit GitHub endpoint can use the policy read for this target.
        explicit = plain and endpoint in args and '--hostname' not in args and not any(
            a.startswith(('--hostname=', '--header', '-H')) for a in args)
        if door in ('merge', 'ready'):
            return merge_door(root, m[1], int(m[2]), auto=m[3].lower() != 'merge', delegate=explicit) if door == 'merge' else ready_door(root, m[1], int(m[2]))
        if door == 'push' and m[2].lower().startswith('git/refs'):
            ref = str((body or fields).get('ref', ''))
            if ref.startswith('refs/tags/') or m[2].lower().startswith('git/refs/tags/'):
                methods = [v for f, v in opts if f in ('-X', '--method')]
                if (method == 'POST' and m[2] == 'git/refs' and explicit and rest == [endpoint] and len(methods) <= 1
                        and len(opts) == len(methods) + 2 and len(pairs) == 2 and all(f in ('-f', '--raw-field') for f, k, v in pairs)):
                    return _tags(root, m[1], {ref.removeprefix('refs/tags/'): fields.get('sha', '')})
                return deny(TAG_DENIED)
        if door == 'push' and explicit and write is not None:
            resource = m[2].lower()
            if resource.startswith('contents/'):
                target = write.get('branch')
            elif resource == 'merges':
                target = write.get('base', '')
            else:
                ref = write.get('ref', '') if resource == 'git/refs' and method == 'POST' else m[2][4:]
                target = ref.removeprefix('refs/heads/') if isinstance(ref, str) and ref.startswith('refs/heads/') else ''
            if (not resource.startswith('git/') or method != 'DELETE' and write.get('force', False) in (False, 'false')) and (
                    delegated := _delegated(root, m[1])) and target in (None, delegated):
                return leak(root, json.dumps(write, ensure_ascii=False))
        if door in ('push', 'delete', 'rules', 'dots'):
            return deny({'push': f'gh api {method} {endpoint} writes a branch outside a pull request: like pushing to the '
                                 'default branch it is ' + PUSHED, 'dots': f'gh api {endpoint} has a .. segment: spell the '
                                 'endpoint plainly.', 'delete': 'deleting a repository is the owner\'s act, never '
                         'an agent\'s.'}.get(door, f'gh api {method} {endpoint} changes protection, statuses, merges or access: '
                                                    'the repository rules and the merge door are not changed from an agent session.'))
        opening = door == 'create' and (m[1], fields.get('head', ''), fields.get('base', ''), fields.get('body', ''), draft)
    if opening:
        repo, head, base, body, draft = opening  # a draft opens before its gates (#1050, #1074); the flip to ready waits
        found = None if draft else create_door(root, repo, head or current_branch(cwd), base, command + body)
        if found:
            return found
        key = f'notes-{session}'
        if not session or 'pr-standard' not in (ws.cache_get(root, key, 7 * 86400) or []):
            if session:
                ws.cache_put(root, key, ['pr-standard'])
            return {'decision': 'note', 'reason': PR_STANDARD.read_text(encoding='utf-8').strip().replace('<version>', ws.version())}

def create_door(root, repo, branch, base, text, act=OPEN, ref=''):
    """Gates run on the pushed head before review (#1050): a PR opens ready, or a draft leaves draft, at a gated head."""
    try:
        diff = gh.compare(repo, base or sorted(_default(root, repo))[0], branch)
    except gh.GhError as exc:
        return deny(f'cannot read {branch} on {repo} ({exc}): push the branch; it {act}.')
    pr = {'body': f'WUWEI-Item: {named[1]}' if (named := evidence.ITEM.search(text or '')) else '', 'headRefName': branch,
          'headRefOid': (head := (diff.get('commits') or [{}])[-1].get('sha', '')), 'baseRefOid': (diff.get('merge_base_commit') or {}).get('sha')}
    item_id, tier, gates, why = evidence.gates_for(root, repo, pr, diff['files'], evidence.item_for(root, pr, repo))
    found = evidence.gate_gaps(root, repo, item_id, gates, head, why, '', tier, pr['baseRefOid'])
    found = evidence.excepted(root, ref, head, found) if ref else found  # the owner's exception for this PR at this head (#1168)
    found += [{'text': 'no plan item is named, so no gate verdict can count: end the PR body with the WUWEI footer, '
               'passed by --body or a --body-file path WUWEI can read (a literal path, not $VAR)'}] if found and not item_id else []
    return deny(f'{repo} {branch} {act}:\n' + '\n'.join('- ' + g['text'] for g in found)) if found else None

def ready_door(root, repo, number, body=None, rewrites=False):  # body: the one this call submits; rewrites: a shell call replaces it
    """The flip to ready and a reviewer request on a draft wait for the gates at the PR head: the create door on its head."""
    if not repo or number is None:
        return deny(f'name the PR by number or URL (and --repo when outside its checkout): a draft {READY}.')
    try:
        pr = gh.pr(repo, number)
    except gh.GhError as exc:
        return deny(f'cannot read {repo}#{number} ({exc}): a draft {READY}.')
    if not pr['isDraft']:
        return None
    ref, body = f'{repo}#{number}', str((pr['body'] if body is None else body) or '')
    holds = [g for g in evidence.gaps(root, repo, number) if g['text'].startswith(('CI ', 'required check', 'evidence unreadable', 'PR credit'))]
    holds += [{'text': 'this call also replaces the PR body: edit the body in its own call first'}] if rewrites else []
    holds += evidence.excepted(root, ref, pr['headRefOid'], evidence.duplicates(body))
    return deny(f'{ref} {READY}, and with green CI at its head (#1221):\n' + '\n'.join('- ' + g['text'] for g in holds)) if holds \
        else create_door(root, repo, pr['headRefName'], pr['baseRefName'], body, READY, ref)

def merge_door(root, repo, number, auto=False, delegate=True):
    """Check merge evidence or defer to a verified GitHub policy on the PR base."""
    if repo and number is not None and delegate and 'require-approval' not in ws.config(root)['allow'] and (branch := _delegated(root, repo)):
        with contextlib.suppress(gh.GhError, KeyError, TypeError):
            if gh.run(['api', f'repos/{repo}/pulls/{number}'])['base']['ref'] == branch:
                ws.record(root, 'merge.checked', {'pr': f'{repo}#{number}', 'auto': auto, 'delegated': True})
                return None
    if not repo or number is None:
        return deny('name the PR by number or URL (and --repo when outside its checkout) so WUWEI can read '
                    'its evidence before the merge.')
    found = evidence.gaps(root, repo, number)
    gaps = [g for g in evidence.blocking(found) if not (auto and evidence.AUTO.match(g['text']))]  # running CI, not none (#1085)
    if gaps:
        return deny(f'{repo}#{number} is not ready to merge:\n' + '\n'.join('- ' + g['text'] for g in gaps))
    ws.record(root, 'merge.checked', {'pr': f'{repo}#{number}', 'auto': auto,
                                      'process': [g['text'] for g in found if g['kind'] == 'process']})

def mask(text, canary=''):  # the canary first: a token glued to it would take its 'wuwei' start and leave the rest
    return mask(text.decode('utf-8', 'surrogateescape'), canary).encode('utf-8', 'surrogateescape') if isinstance(text, bytes) \
        else SECRETS.sub('***', text.replace(canary, '***') if canary else text)  # bytes (a verdict file) keep every byte that is no match

def credit(text):
    if reason := evidence.credit(text, signing=True):
        return deny(reason)

def credit_fields(data):
    for key, value in data.items():
        if key.rsplit('[', 1)[-1].rstrip(']') in ('body', 'title', 'message', 'commit_message', 'commit_title'):
            for text in value if isinstance(value, list) else [value]:
                if found := credit(str(text)):
                    return found
    for comment in data.get('comments') or ():
        if isinstance(comment, dict) and (found := credit(str(comment.get('body', '')))):
            return found

def credit_flags(cwd, args, git=''):
    names = {'m', 'message', 'F', 'file', 'trailer'} if git else {'b', 'body', 't', 'title', 'subject', 'F', 'body-file'}
    args = ('-S=' if git and a == '-S' else a for a in args)  # Git takes a signing key only attached to -S
    sign = False
    for name, value in _flags(args, names | ({'c', 'C', 't', 'S'} if git else {'R', 'repo'})):
        if git and (name == 's' and git != 'merge' or len(name) >= 2 and 'signoff'.startswith(name)):
            sign = True
        elif git and name.startswith('no-si') and 'no-signoff'.startswith(name):
            sign = False
        if git in ('', 'commit') and value and name in names and (found := credit(_read(cwd, value) if name in ('F', 'file', 'body-file') else value)):
            return found
    if sign:
        return credit('Signed-off-by:')

def leak(root, text):
    canary_file = Path(root) / ws.DIR / 'canary'
    canary = canary_file.read_text(encoding='utf-8').strip() if canary_file.is_file() else ''
    if canary and canary in text:
        return deny('the workspace canary is in this outward call: workspace content would leave the machine.')
    if found := SECRETS.search(text):
        return deny(f'a secret ({found[0][:6]}...) is in this outward call; remove it before sending.')

def unquoted(text):  # quotes gone, then the escapes $'..' decodes that can spell a word (\x77, \167, \u0077), then backslashes
    return re.sub(r'\\', '', re.sub(r'\\(x[0-9a-fA-F]{1,2}|u[0-9a-fA-F]{1,4}|U[0-9a-fA-F]{1,8}|[0-7]{1,3})', lambda e: chr(min(int(
        e[1].lstrip('xuU'), 8 if e[1][0] in '01234567' else 16), 0x10FFFF)), re.sub('\\$?[\'"]', '', text)))  # at any depth of quoting

def _copies(program, args):  # literal destinations only, for advice
    if program == 'cp':
        flags = _flags(args, {'t', 'target-directory'})
        if any(n in ('r', 'R', 'a', 'recursive', 'archive') for n, _ in flags):
            return [v for n, v in flags if n in ('t', 'target-directory')] or [v for n, v in flags if not n][-1:]
    if program == 'git' and args[:1] == ['archive']:
        return [v for n, v in _flags(args[1:], {'o', 'output'}) if n in ('o', 'output')][-1:] or None  # stdout
    if program == 'git' and (args[:1] == ['clone'] or args[:2] == ['worktree', 'add']):
        flags = _flags(args[1:], set('b B branch depth o origin reference reference-if-able reason c config filter template u upload-pack '
                                     'shallow-since shallow-exclude separate-git-dir j jobs server-option bundle-uri revision ref-format'.split()))
        return [v for n, v in flags if n == 'separate-git-dir'] + ([v for n, v in flags if not n][1:2] or ['.'])
    return []

def _scratch(root, command, cwd, parts, copies):
    parts = segments(command, stdout=True) if '>' in command and 'archive' in command else parts
    outputs = (targets for argv, targets in parts or () if argv and progname(argv[0]) in ('git', 'cp'))
    home = os.environ.get('HOME') or os.path.expanduser('~')
    paths, pure = (ntpath, PureWindowsPath) if ntpath.splitdrive(str(root))[0] else (os.path, Path)
    for (program, args, base), targets in zip(copies, outputs):
        if (destinations := _copies(program, args)) is None:
            destinations, base = targets[-1:], cwd  # shell redirects ignore git -C
        for dest in destinations:
            if dest and not re.match(r'\$(?!HOME/|\{HOME\}/)', dest):
                path = pure(paths.normpath(paths.join(cwd, base, re.sub(r'^(~|\$HOME|\$\{HOME\})(?=/|$)', lambda _: home, dest))))
                if path.is_relative_to(root) or home != '~' and path.is_relative_to(pure(home, '.cache')):
                    return 'WUWEI: keep copies and archives in the session scratchpad, outside the workspace and ~/.cache.'

def bash(root, command, cwd, session, seat=False, interactive=False):  # seat: the payload names an agent_type, so OWNED is not its to write
    try:
        parts = segments(command)
    except RecursionError:  # eval in eval, hundreds deep: no door can read it, so none lets it through
        return deny('a command nested too deep to read is refused: run what the innermost eval runs as its own Bash call.')
    if assigned := ASSIGNED in (parts or ()):  # it writes nothing: only the raw text is searched for it
        parts = [p for p in parts if p != ASSIGNED]
    raw = (joined := _joined(command)) + ' ' + joined.replace('\v', '') if assigned else command
    own, text = OWNED * seat, raw + ' ' + unquoted(raw) * (assigned or seat) + ' ' + re.sub(r'''\\|\$?['"]''', '', raw) * assigned  # incl\ude decodes to another word
    doors = DOOR_WORDS + SEAT_WORDS * seat + ((r'\bgit\b', r'\b(include\w*+|alias)\.|--config-env'),) * assigned
    doors += ((r'\bgit\b', r'\bcommit\b'), (r'\bgh\b', r'\bissue\b')) * ("$'" in command)
    doors += ((r'\.opencode|opencode[/.]|\.config/opencode',),) * (opencode := ws.caller()[0] == 'opencode')
    doors = [[re.sub('(?<=[a-z])(?=[a-z])', r'\\v*', w) for w in d] for d in doors] if assigned else doors  # a word may go on over a break
    if (parts is None or UNREAD in parts or assigned or '\r' in command or _staged(parts) or 'BASH_ENV' in unquoted(command)) and (found := [' '.join(re.sub(r'[\s\\\'"]+', ' ', re.search(
            w, text, re.I)[0]).strip()[:40] for w in d) for d in doors if all(re.search(w, text, re.I) for w in d)]):
        return deny("an unreadable command (an unclosed quote, $'..', a carriage return, xargs, a shell or script fed its commands, or a file "
                    f'it writes and then runs or hands a door) naming a door program (found: {", ".join(found)}) is refused; in it a door name '
                    'anywhere in the text counts, a heredoc body or quoted prose included: run the door command in its own one-line Bash call, '
                    'and pass long text by --body-file, -F or a file written with the Write tool.' + ' Here an assignment made it unreadable: put it in its own call.' * assigned + OWNER_ONLY * any(
                        all(re.search(w, text, re.I) for w in d) for d in SEAT_WORDS * seat))  # #1117
    wd = {*re.findall(r'''(?:-C|--chdir|-D)[=\s]*['"]?([^\s'"]+)''', command)}  # env -C, sudo -D
    inside, held = records(cwd, None) or any(records(w, None, 64) for w in wd), harness(cwd) or any(harness(w, 64) for w in wd)
    lands = {cwd, *(join(cwd, w) for w in wd)}  # where a seat's bare words land: a record dir, or a word joined to it, needs a reader
    deep, soft = inside and not any(records(d, CACHE + own) for d in lands), None  # in a .wuwei folder holding no record (a day's): its words decide
    copies, directory, once, seen = [], cwd, None, [cwd]
    for argv, targets in parts or ():
        program, words = progname(argv[0]) if argv else '', {*argv[1:], *re.findall(r'[^\s\'"(),;]+', ' '.join(argv[1:]))}  # and python -c's paths
        writer = program in WRITERS or opencode and program in ('touch', 'mkdir') or program == 'sed' and any(re.match('-[^-]*[iI]|--i', a) for a in argv) or program.startswith('python') or program == 'find' and FIND & {*argv} or (
            program == 'rg' and any(a.startswith('--pre') for a in argv))  # rg --pre runs a program on each file
        if any(records(t, CACHE + own) for t in targets) or writer and any(records(a, (LEDGER if program == 'rm' else CACHE) + own) for a in words) or (
                inside and (writer or any(not re.fullmatch(r'[0-9]*-?|/dev/\w+', t) for t in targets)) and (not deep or any(
                    re.search(r'\.\.|[$`]', w) for w in [*targets, *(words if writer else ())]))):  # a word with no .., $ or ` stays below it (#1257)
            return deny(LEDGER_DENIED + OWNER_ONLY * seat)
        deep = deep and program not in ('cd', 'pushd', 'popd')
        if seat and program not in READERS and (len(lands) > 64 or any(records(d, LEDGER + own) or any(records(join(d, b), LEDGER + own, bare=False) for a in words for b in (
                a, a.rpartition('=')[2], *(a[i:] for i in range(2, len(re.match(r'-?\w*', a)[0]) + 1)[-13:] if a[:1] == '-'))) for d in lands)):  # -ov, -xov: a name starts in the last 12
            return deny(READER_ONLY)
        lands |= {join(d, a) for d in lands for a in argv[1:] if '$' not in a or records(a, None) or opencode and opencode_path(a)} if program in ('cd', 'pushd') and len(lands) <= 64 else set()  # cd $X: unread
        if opencode and (writer or targets) and opencode_write(lands, (*targets, *(words if writer else ()))):
            return deny(OPENCODE)
        if any(harness(t, keep=True) for t in targets) or writer and any(harness(w, keep=program in ('tee', 'sed', 'truncate', 'rm')) for w in words) or (
                held and (writer or any(not re.fullmatch(r'[0-9]*-?|/dev/\w+', t) for t in targets))):  # ln, mv, cp, find, python can stage a link
            return deny(HARNESS)
        if opencode and program == 'wuwei' and argv[1:2] == ['seat'] and argv[2:3] != ['opencode'] and not (
                len(argv) == 4 and argv[2] == 'join' and re.fullmatch('[a-f0-9]{32}', argv[3])):
            return deny('OpenCode seat admission is unavailable.')
        inside = inside or program in ('cd', 'pushd') and any(records(a, None) for a in argv[1:])
        held = held or program in ('cd', 'pushd') and any(map(harness, argv[1:]))
        if re.search(r'(^wuwei|\0-[^\0-]*m\0?(runpy\0)?(cli\.)?wuwei(\.__main__)?)\0(--\0)?hook(\0|$)', '\0'.join([program, *argv[1:]])):  # literal spellings
            return deny('wuwei hook is called by the harness, never by a session: a hand-made call would forge the record.')
        if seat and re.search(SEAT_CLI, '\0'.join([program, *argv[1:]])):
            return deny(OWNER_ONLY.strip())
        if program in NETWORK and (found := leak(root, ' '.join(argv))):
            return found
        here, moves, once = _enter(directory, once) if once and directory else directory, [once] if once else [], None
        if program in ('cd', 'pushd', 'popd'):
            directory = _enter(directory, argv[1]) if len(argv) == 2 and directory and argv[1] != '-' else ''
            seen = [*dict.fromkeys(seen + [_enter(f, argv[1]) for f in seen if len(argv) == 2])][:64]  # moved or not: every folder it may be in
        if program == 'env':
            once = ([v for n, v in _flags(argv[1:], {'C', 'chdir'}) if n in ('C', 'chdir') and v] or [None])[-1]  # env takes the last
        if program in ('git', 'git-clean'):
            rest, i, plain, odd = ['clean'] * (program == 'git-clean') + argv[1:], 0, lambda w: re.fullmatch(r'[\w./-]+', w or ''), ''
            while i < len(rest) and rest[i].startswith('-'):  # git 2.43's options (git.c): the first steering -c or other word is odd, an alias -c wins
                moves += rest[i + 1:i + 2] if rest[i] == '-C' else []
                here, m = _enter(here, rest[i + 1]) if here and rest[i] == '-C' and i + 1 < len(rest) else here, GIT_OPTS.match('\0'.join(rest[i:i + 2]) + '\0')
                i, odd = (j := i + 1 + bool(m and m['pair'])), (m and m['run'] or not odd and (not m or m['steer'])) and ' '.join(rest[i:j]) or odd
            if odd and ((run := (m := GIT_OPTS.match(odd.replace(' ', '\0', 1) + '\0')) and m['run']) or 'push' in rest):  # alias or include: anywhere
                return deny(f'git {odd}: ' + ('an alias or include can run a command the guard cannot read: set it with git config first.' if run else
                            'an unknown option, or -c remote, branch, url or push.default, hides a push: run git push without it, or use git config.'))
            flags, dirs, top = _flags(rest[i + 1:], ex := {'exclude'[:j] for j in range(1, 8)}), rest[1:i:2], normpath(join('.', *rest[1:i:2]))
            if 'clean' in str(rest) and ((other := {*rest[:i:2]} - {'-C'}) or rest[i:i + 1] == ['clean']) and ('GIT_' in command or other or any(  # only -C
                    n in ('x', 'X') or n in ex and not plain(v) for n, v in flags) and (inside or not (paths := [v for n, v in flags if not n]) or any(
                    not plain(w) for w in dirs + paths) or any(re.match(r'\.{0,2}(/|$)', normpath(p := join(top, w))) or records(p, None) for w in paths))):
                return deny(LEDGER_DENIED)
            if rest[i:i + 1] and rest[i] in ('commit', 'merge', 'cherry-pick', 'revert', 'am') and (found := credit_flags(here, rest[i + 1:], rest[i])):
                return found
            unsure = not directory or UNSURE.search(re.sub(r"""'[^']*'|"[^"$`]*\"""", '', command.strip()))
            if rest[i:i + 1] == ['push'] and (found := git_push(root, rest[i + 1:], here, seat, command, [reduce(_enter, moves, f) for f in seen] if unsure else ())) and (
                    'commit' in found or found['reason'] == TAG_DENIED or not scratch(cwd, rest[:i], rest[i + 1:], command)):
                return found
        if seat and program in ('git', 'cp'):
            copies.append((program, rest[i:], here) if program == 'git' else (program, argv[1:], cwd))
        found = gh_command(root, argv[1:], here, session, command, interactive and not seat) if program == 'gh' else None  # a clean gh falls to INFRA: no gh key
        if not found and program in INFRA and INFRA[program] & set(argv[1:]):
            said = f'{program} {" ".join(a for a in argv[1:] if a in INFRA[program])} changes infrastructure: a one-way door the owner decides'
            found = deny(said + ', never a session (owner-on-github): park it as an owner-run step, wuwei plan park <id> --reason '
                         '"owner-run: <the command>".') if GITHUB(root) else {'decision': 'ask', 'reason': said + '.'}
        if found and found['decision'] == 'deny':
            return found
        soft = found if found and (not soft or soft['decision'] == 'note') else soft  # a note or an ask waits for a later command's refusal
    with contextlib.suppress(OSError, RuntimeError, ValueError):  # advice must never interrupt a permission decision
        if copies and (note := _scratch(root, command, cwd, parts, copies)):
            if soft and soft['decision'] != 'note':
                return {**soft, 'additionalContext': note}
            return {'decision': 'note', 'reason': (soft['reason'] + '\n' if soft else '') + note}
    return soft

def shell_tool(tool, data):
    return tool in ('Bash', 'PowerShell', 'bash', 'shell') or (isinstance(data, dict) and 'command' in data
        and tool not in ('Agent', 'Task', 'codex_spawn_unconfirmed', 'AskUserQuestion', 'request_user_input'))
def async_owner(data):
    return isinstance(data, dict) and isinstance(questions := data.get('questions'), list) and any(
        re.sub(r'^[\W_0-9]+', '', str(q.get('title', ''))).lower().startswith(OWNER_CLASSES) for q in questions if isinstance(q, dict))
def pre_tool(root, payload):
    tool = payload.get('tool_name', '')
    data = payload.get('tool_input') or {}
    cwd, seat = payload.get('cwd') or '.', bool(payload.get('agent_type'))  # the harness names a seat's agent_type, never the owner's session
    if tool in DOORS['edit']:
        paths = [str(data.get('file_path') or data.get('notebook_path') or ''), *map(str, data.get('file_paths') or ())]
        if ws.caller()[0] == 'opencode' and any(map(opencode_path, paths)):
            return deny(OPENCODE)
        if not seat and any(records(p, OWNED[:1]) for p in paths):
            content, why = data['content'] if 'content' in data else _read(cwd, paths[0]), ''
            if data.get('file_paths'):  # a patch shows neither the file's other lines nor a moved file's
                why = 'Edit .wuwei/config.toml in place, never move a file onto it.' * any(
                    records(p.strip(), OWNED[:1]) for p in re.findall(r'(?m)^\*\*\* Move to: (.+)$', content))
                content += '\n' + _read(root, f'{ws.DIR}/config.toml')
            for edit in data.get('edits', [data]):
                old, new = edit.get('old_string') or '', edit.get('new_string') or ''
                if old not in content:  # the host matches some text loosely, so its result is unknown
                    why = 'old_string is not in .wuwei/config.toml as written. Read the file and copy the text.'
                if not new and old[-1:] not in ('', '\n') and f'{old}\n' in content:  # the host then deletes the newline too
                    old += '\n'
                content = content.replace(old, new) if old else f'{content}\n{new}'
            if (why or ws.owner_set(content)) and 'repo-settings' not in ws.config(root)['allow']:
                return deny(why or ws.SETTINGS)
        return deny(LEDGER_DENIED + OWNER_ONLY * seat) if any(records(p, CACHE + OWNED * seat) for p in paths) else deny(HARNESS) if any(harness(p, keep=True) for p in paths) else None
    if tool == 'request_user_input_async' and async_owner(data):
        return deny('WUWEI cannot confirm async owner answers. Use wuwei ask and continue approved work.')
    if tool == 'AskUserQuestion':
        if payload.get('codex_unread'):
            return deny('WUWEI cannot read every question of this batch. Send an object with a list of questions, each an object with its own text id and question.')
        if payload.get('codex_repeated'):
            return deny('Use distinct question ids and texts. A repeated one cannot confirm an answer.')
        try:
            questions = [str(q.get('question', '')) for q in data.get('questions') or () if isinstance(q, dict)]
            process = [q for q in questions if q.strip().lower().startswith('exception:') and re.search(
                r"template's sections|changed lines|open [0-9]+ days", q)]  # a spec gap is safety at full tier (#1223)
            if process:
                return deny('process gaps never block a merge and are nobody\'s decision: merge when the safety '
                            'evidence is complete; the merge records the process fit for the retro.')
            unparsed = [q for q in questions if q.strip().lower().startswith(('exception:', 'owner review:', 'breaking:')) and not re.match(
                        r'(?i:exception:)[^#]*?(?<![\w.-])[\w.-]+/[\w.-]+#[0-9]+ at [0-9a-f]{7,40}\b(?: and (?:[\w.-]+/[\w.-]+)?#[0-9]+ at [0-9a-f]{7,40}\b)*'
                        r' *: *+(?![\s\S]*#[0-9]+ at [0-9a-f]{7,40}\b)[^\W_]|\s*(?i:owner review:|breaking:)\s*[\w.-]+/[\w.-]+#[0-9]+ at [0-9a-f]{7,40}\b', q)]
            if unparsed:
                return deny(f'"{unparsed[0][:120]}" will not be recorded as asked (one-way:, scope:, goal:, trust:, infra: '
                            'and plan: take any wording). Use the exact shape: "exception: '
                            'owner/repo#n at <sha7> [and #m at <sha7>]: <the gap as wuwei evidence prints it>. <question>" or '
                            '"owner review: owner/repo#n at <sha7>. <question>" or, before an announcement, "breaking: owner/repo#n at <sha7>: '
                            '<what changes>. Treat as breaking?", then "breaking: owner/repo#n at <sha7>: <what breaks>. Announced at <link>. Proceed?".')
            known = ws.answers(root)[0]
            shown = all(i.get('approved') for i in plan.items(root) if i.get('status', 'open') == 'open')  # else plan: is asked again
            if again := [known[k] for q in questions if (k := ' '.join(q.casefold().split())) in known and (shown or k[:5] != 'plan:')]:
                return deny('already answered: ' + '; '.join(f'on {ts:.10}, "{q:.200}" -> "{a:.300}"' for ts, q, a in again)
                            + '. Act on that; a new head, PR or plan item is a new question.')
            if not (unclassed := [q for q in questions if not q.strip().lower().startswith(OWNER_CLASSES)]):
                return GITHUB(root) and deny('owner questions go to GitHub (owner-on-github): wuwei ask <item> "<class: question>" --option <label> '
                                             '... --recommend <label> posts it and parks the item; start the next one.') or None
            named = '; '.join(f'"{q[:120]}"' for q in unclassed)
            rest = ' Decide those yourself and resend the classed questions on their own.' if len(unclassed) < len(questions) else ''
            return deny(f'{NOT_OWNERS}\nSent back: {named}.{rest}')
        except Exception:  # under owner-on-github a question the guard cannot read still never reaches the session
            if not GITHUB(root):
                raise
            return deny("owner questions go to GitHub (owner-on-github), and this one could not be read: send it with wuwei ask.")
    if tool.startswith('mcp__'):
        if found := leak(root, json.dumps(data)):
            return found
        if re.search(r'(?i)(^|[-_])github($|[-_])', tool.split('__')[1]) and re.search(
                r'^(add|create|update|edit|delete|push|merge|submit|reply|comment)_|_write$', tool.split('__')[-1]) and (found := credit_fields(data)):
            return found
        repo = f'{data.get("owner")}/{data.get("repo")}' if data.get('owner') and data.get('repo') else ''
        number = int(n) if (n := str(data.get('pullNumber', data.get('pull_number')))).isascii() and n.isdigit() else None
        if tool.endswith(DOORS['push']):
            branch = str(data.get('branch') or '').removeprefix('refs/heads/')
            return (deny(OWNER_ONLY.strip()) if seat and re.fullmatch('wuwei/state(-.+)?', branch) else deny(
                f'pushing to the default branch {branch or "(no branch named)"} ' + PUSHED) if (not branch or branch in _default(root, repo)) and not ((protected := _delegated(root, repo)) and branch in ('', protected)) else None)
        if tool.endswith(DOORS['merge']):
            return merge_door(root, repo, number, auto=tool.endswith('auto_merge'))
        if tool.endswith(DOORS['create']) and not (data.get('draft') is True and not data.get('reviewers')):
            return create_door(root, f'{data.get("owner")}/{data.get("repo")}', str(
                data.get('head', '')), str(data.get('base', '')), str(data.get('body', '')))  # a draft opens before its gates
        if tool.endswith(DOORS['ready']) and (data.get('draft', True) is not True or data.get('reviewers') or 'copilot' in tool):
            return ready_door(root, repo, number, body=data.get('body'))
    elif shell_tool(tool, data):
        if not isinstance(data, dict) or not isinstance(data.get('command'), str):
            return deny('Bash requires a string command.')
        session = ws.session_key(payload)
        return bash(root, data['command'], cwd, session, seat, bool(session and session.startswith('claude-') and payload.get('permission_mode') in ('default', 'acceptEdits', 'auto')))
