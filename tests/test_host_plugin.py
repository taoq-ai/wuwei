import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from test_seat import start as start
from wuwei import ws


@pytest.mark.skipif(sys.platform == 'win32', reason='OpenCode support is Linux only')
@pytest.mark.skipif(not shutil.which('node') or not shutil.which('sh'), reason='needs node and sh')
def test_opencode_forwarder(tmp_path):
    (tmp_path / 'workspace').mkdir()
    cli = tmp_path / 'stub'
    module = (ws.PLUGIN / 'hooks/wuwei.js').read_text(encoding='utf-8').replace('"WUWEI_BIN"', json.dumps(str(cli)))
    (tmp_path / 'plugin.mjs').write_text(module.replace('30000', '500'), encoding='utf-8')
    subprocess.run(['node', '--input-type=module'], cwd=tmp_path, check=True, timeout=15, encoding='utf-8', input=r"""
import plugin from './plugin.mjs'
import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {writeFileSync, readFileSync} from 'node:fs'
const directory = process.cwd() + '/workspace'
const hooks = {}, session = {id:'root',location:{directory}}
const lookup = {data:session}
const event = {sessionID:'root', id:'call', agent:'build', tool:'shell', codemode:false, input:{command:'pwd'}}
await plugin.setup({tool:{hook:(k,f)=>hooks[k]=f}, session:{get:async q=>{
  assert.deepEqual(q,{sessionID:'root'})
  return lookup
}}})
const before = () => hooks['execute.before'](event)
const after = () => hooks['execute.after']({...event,status:'completed',result:{}})
async function blocked() {
  await assert.rejects(before, /WUWEI doors are OFF/)
  await after()
}
await blocked()
const good = {kind:'before',ok:true,text:''}
function stub(body) {
  writeFileSync('stub', '#!/bin/sh\ntest "$*" = "hook OpenCode" || exit 1\ncat > request\n'+body,{mode:0o755,encoding:'utf-8'})
}
const answer = r => "echo '"+JSON.stringify(r)+"'"
for (const body of ['exit 1', 'exit 0', 'trap "" TERM\nexec sleep 60', 'sleep 1; '+answer(good), 'echo bad', 'echo "{\"ok\":"',
  answer(good)+'; exit 1', answer(good)+'; head -c 1048577 /dev/zero | tr "\\000" " "',
  ...[{kind:'after'},{ok:false},{ok:1},{text:0},{token:'bad'}].map(x=>answer({...good,...x}))]) {
  stub(body)
  await blocked()
}
stub(answer({...good,text:'refused'}))
await assert.rejects(before,/refused/)
stub(answer({...good,ok:false,text:'unsupported'}))
await assert.rejects(before,/unsupported/)
const warn = console.warn, warned = []
console.warn = text => warned.push(text)
stub(answer({kind:'after',ok:false,text:'unsupported'}))
await after()
stub(answer({kind:'after',ok:true,text:''}))
await after()
console.warn = () => { throw Error() }
stub('exit 1')
await after()  // a console that fails raises nothing either
console.warn = warn
assert.deepEqual(warned,['WUWEI audit unavailable'])
stub('echo diagnostic >&2\n'+answer(good))
await before()
assert.deepEqual(JSON.parse(readFileSync('workspace/request','utf-8')),{...event,kind:'before',directory,parentID:null})
await after()
assert.equal(JSON.parse(readFileSync('workspace/request','utf-8')).kind,'after')
// no workspace: a session or folder never judged passes, one judged before is refused, a second plugin instance included
const none = answer({...good,workspace:false})
stub(none)
await assert.rejects(before,/workspace is gone/)
const fresh = {sessionID:'fresh',directory:process.cwd()}
async function second(id, dir) {
  const again = {}
  const {default: copy} = await import('./plugin.mjs?again')
  await copy.setup({tool:{hook:(k,f)=>again[k]=f}, session:{get:async()=>({data:{id,location:{directory:dir}}})}})
  return again['execute.before']({...event,sessionID:id})
}
await second(fresh.sessionID,fresh.directory)
await second(fresh.sessionID,fresh.directory)
await assert.rejects(second('root',fresh.directory),/workspace is gone/)
await assert.rejects(second('later',directory),/workspace is gone/)
stub(answer(good))
await before()
const token = 'a'.repeat(32), command = 'wuwei doctor'
event.input.command = command
event.background = []
event.input.background = false
stub(answer({...good,token,text:'refused'}))
await assert.rejects(before)
assert.equal(event.input.command,command)
stub(answer({...good,token}))
await before()
assert.equal(event.input.command,'export WUWEI_CALL='+token+'; '+command)
for (const shell of ['bash','sh']) {
  const run = text => spawnSync(shell,['-c','wuwei() { echo "$1"; echo note >&2; return 7; }; '+text],{encoding:'utf-8'})
  for (const result of [run(command),run(event.input.command)])
    assert.deepEqual([result.status,result.stdout,result.stderr],[7,'doctor\n','note\n'])
}
stub(answer({kind:'after',ok:true,text:''}))
await after()
const read = () => JSON.parse(readFileSync('workspace/request','utf-8'))
assert.equal(read().input.command,command)
assert.equal(read().background,undefined)
assert.equal(read().input.background,false)
assert.equal(read().token,token)
assert.equal(event.input.command,command)
await after()
assert.equal(read().token,undefined)
stub(answer({kind:'after',ok:true,text:'',token}))
console.warn = text => warned.push(text)
warned.length=0
await after()
console.warn = warn
assert.deepEqual(warned,['WUWEI audit unavailable'])
event.input.command = command
stub(answer({...good,token}))
await before()
event.input.command = event.input.command.replace(token,'b'.repeat(32))
const prior = read()
await after()
assert.deepEqual(read(),prior)
for (const prefix of ['WUWEI_CALL='+token+' ', 'export WUWEI_CALL='+token+'; ']) {
  event.input.command=prefix+command
  await after()
  assert.equal(read().input.command,event.input.command)
  assert.equal(read().token,undefined)
}
event.input.command=command
stub(answer({...good,token}))
await before()
const last = read()
event.input.command+=' --help'
await after()
assert.deepEqual(read(),last)
for (const bad of [token+'0', 'a'.repeat(31), 'A'.repeat(32), [token]]) {
  stub(answer({...good,token:bad}))
  await assert.rejects(before)
}
event.tool='read'
stub(answer({...good,token}))
await assert.rejects(before)
event.tool='shell'
event.input.command='pwd'
session.id='other'
await blocked()
session.id='root'
delete session.location.directory
await blocked()
session.location.directory=directory
lookup.error='failed'
await blocked()
delete lookup.error
stub(answer(good))
await plugin.setup({tool:{hook:(k,f)=>hooks[k]=f}, session:{get:()=>new Promise(()=>{})}})
const timer=setTimeout(()=>process.exit(1),2000)
await blocked()
clearTimeout(timer)
assert.equal(event.input.command,'pwd')
""")


@pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('node'), reason='Linux and Node')
def test_planner_events(tmp_path):
    cli = tmp_path / 'stub'
    cli.write_text("""#!/bin/sh
cat >request
cat reply
""", encoding='utf-8')
    cli.chmod(0o700)
    module = (ws.PLUGIN / 'hooks/wuwei.js').read_text(encoding='utf-8').replace('"WUWEI_BIN"', json.dumps(str(cli)))
    (tmp_path / 'plugin.mjs').write_text(module, encoding='utf-8')
    subprocess.run(['node', '--input-type=module'], cwd=tmp_path, check=True, timeout=10, encoding='utf-8', input="""
import plugin from './plugin.mjs'
import assert from 'node:assert/strict'
import {writeFileSync,readFileSync} from 'node:fs'
const hooks = {}, sent = [], hook = (k,f)=>hooks[k]=f
const get = async()=>({id:'s',location:{directory:process.cwd()}})
await plugin.setup({tool:{hook},session:{hook,get,synthetic:e=>sent.push(e)}})
for (const kind of ['context','compact']) {
  writeFileSync('reply',JSON.stringify({kind,ok:true,text:'note'}))
  if (kind==='compact') await hooks.compaction({sessionID:'s'})
  const system=[]
  await hooks.context({sessionID:'s',system})
  assert.deepEqual(system,[{type:'text',text:'note'}])
}
writeFileSync('reply',JSON.stringify({kind:'context',ok:true,text:'',workspace:false}))
const system=[]
await hooks.context({sessionID:'s',system})
assert.deepEqual(system,[])
assert.equal(typeof hooks['experimental.idle'],'function')
""")


@pytest.fixture
def idle(root, monkeypatch):
    if sys.platform != 'linux' or not shutil.which('node'):
        pytest.skip('Linux and Node')
    monkeypatch.delenv('WUWEI_DAY_END', raising=False)
    module = (ws.PLUGIN / 'hooks/wuwei.js').read_text().replace('"WUWEI_BIN"', json.dumps(str(ws.PLUGIN / 'bin/wuwei')))
    (root / 'plugin.mjs').write_text(module)
    (root / 'sub').mkdir()

    def run(script):
        out = subprocess.run(['node', '--input-type=module'], cwd=root, check=True, timeout=40, text=True,
                             capture_output=True, input="""
import plugin from './plugin.mjs'
import {renameSync} from 'node:fs'
import * as fs from 'node:fs'
const c = new AbortController()
const flag = async name => { while (!fs.existsSync(name)) await new Promise(resolve=>setTimeout(resolve,10)) }
const hooks = {}, sent = [], system = [], hook = (k,f)=>hooks[k]=f
const session = {id:'root',location:{directory:process.cwd()}}
const get = async ({sessionID})=>({...session,id:sessionID})
const api = {hook,get,synthetic:e=>sent.push(e)}
await plugin.setup({tool:{hook},session:api})
const idle = (change={})=>hooks['experimental.idle']({sessionID:session.id,interrupted:false,
  signal:new AbortController().signal,system,...change})
""" + script + """
console.log(JSON.stringify({sent,system}))
""")
        result = json.loads(out.stdout)
        assert not result['system']
        return result['sent']
    return run


def work(root, sid='root', text='finish this', planner=True):
    from test_hook import plan_one
    plan_one(root)
    with ws.calling(('opencode', sid)):
        if planner:
            ws.record(root, 'plan.pass', {})
        row = ws.record(root, 'item.added', {'id': 'I-1'})
        gap = dict(text=text, actionable=True)
        ws.cache_put(root, 'board', dict(signature=row['hash'], rows=[dict(item='I-1', pr=None, gaps=[gap])]))


@pytest.mark.parametrize('bad', [
    'delete api.synthetic; await idle()', 'await idle({signal:{aborted:null}})',
    'await idle({interrupted:true})', 'await idle({interrupted:null})', 'await idle({interrupted:undefined})',
    'await idle({interrupted:0})', 'await idle({signal:AbortSignal.abort()})',
    "session.parentID='parent'; await idle()", "session.location.directory+='/sub'; await idle()",
    """await hooks['execute.before']({sessionID:'root',id:'a',agent:'build',tool:'read',input:{path:'a'},codemode:false})
renameSync('.wuwei','gone')
await idle()
await idle()
renameSync('gone','.wuwei')""",
])
def test_idle_retry(root, idle, bad):
    work(root)
    assert idle(bad) == []
    assert not ws.rows(root, 'stop.reminded')
    assert len(idle('await idle()')) == 1


@pytest.mark.parametrize('sid', ['bad.id', 'x/y', 'é'])
def test_idle_session_shape(root, idle, sid):
    work(root, sid)
    assert idle(f'session.id={json.dumps(sid)}; await idle()') == []
    assert not ws.rows(root, 'stop.reminded')


def test_idle_no_own_work(root, idle):
    work(root, 'other')
    with ws.calling(('opencode', 'root')):
        ws.record(root, 'plan.session', {})
    assert idle('await idle()') == []
    work(root)
    assert len(idle('await idle()')) == 1


def test_idle_write_failure(root, idle):
    work(root)
    event = dict(kind='idle', sessionID='root', directory=str(root), parentID=None, interrupted=False)
    with open('/dev/full', 'wb') as sink:
        assert subprocess.run([ws.PLUGIN / 'bin/wuwei', 'hook', 'OpenCode'], cwd=root, text=True,
                              input=json.dumps(event), stdout=sink).returncode
    assert not ws.rows(root, 'stop.reminded')
    assert len(idle('await idle()')) == 1


def test_idle_missing_parent(root, idle):
    work(root)
    event = dict(kind='idle', sessionID='root', directory=str(root), interrupted=False)
    out = subprocess.check_output([ws.PLUGIN / 'bin/wuwei', 'hook', 'OpenCode'], cwd=root, text=True, input=json.dumps(event))
    assert json.loads(out)['text'] == ''
    assert not ws.rows(root, 'stop.reminded')
    assert len(idle('await idle({signal:undefined})')) == 1


def wait_until(check):
    deadline = time.monotonic() + 10
    while not check():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def reading(path):
    for pid in os.listdir('/proc'):
        if pid.isdigit() and int(pid) != os.getpid():
            with contextlib.suppress(OSError):
                folder = f'/proc/{pid}/fd'
                if any(os.readlink(f'{folder}/{fd}') == str(path) for fd in os.listdir(folder)):
                    return True
    return False


@contextlib.contextmanager
def held(root, idle, script='await idle()', confirmation=False):
    """Stop the real CLI on its first plan read. It gets the original bytes after the change."""
    path = root / ws.DIR / 'plan.json'
    old = path.read_bytes()
    with ThreadPoolExecutor() as pool:
        if confirmation:
            future = pool.submit(idle, script)
            wait_until(lambda: future.done() or (root / 'sent').exists())
            assert not future.done()
        path.unlink()
        os.mkfifo(path)
        with os.fdopen(os.open(path, os.O_RDWR), 'wb') as pipe:
            if confirmation:
                (root / 'confirm').touch()
            else:
                future = pool.submit(idle, script)
            wait_until(lambda: future.done() or reading(path))
            assert not future.done()
            path.unlink()
            path.write_bytes(old)
            yield future
            pipe.write(old)


def unused(root):
    assert not ws.rows(root, 'stop.reminded') and not ws.rows(root, 'day.ended')
    assert not ws._cached(root, 'stop-opencode-root').exists()


CANCEL = """
const pending = idle({signal:c.signal})
await flag('abort')
c.abort()
fs.writeFileSync('cancelled','')
await pending
"""


def cancel(root):
    (root / 'abort').touch()
    wait_until((root / 'cancelled').exists)


def after_exit(root, idle):
    wrapper = root / 'wrapper'
    cli = ws.PLUGIN / 'bin/wuwei'
    wrapper.write_text(f'#!/bin/sh\n"{cli}" "$@"\ncode=$?\ntouch exited\nexit "$code"\n')
    wrapper.chmod(0o700)
    module = root / 'plugin.mjs'
    original = module.read_text()
    module.write_text(original.replace(json.dumps(str(cli)), json.dumps(str(wrapper))))
    try:
        return idle("""
const pending = idle({signal:c.signal})
await new Promise(setImmediate)
const until = Date.now()+15000
while (!fs.existsSync('exited')) {
  if (Date.now()>until) throw Error('CLI did not exit')
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,10)
}
c.abort()
await pending
""")
    finally:
        module.write_text(original)


@pytest.mark.parametrize('point', ['arrival', 'lookup', 'read', 'exit', 'accept'])
def test_cancel_before_send(root, idle, point):
    work(root)
    if point == 'read':
        with held(root, idle, CANCEL) as future:
            cancel(root)
        sent = future.result()
    elif point == 'exit':
        sent = after_exit(root, idle)
    else:
        trigger = {'arrival': 'c.abort()', 'lookup': 'api.get = q => { c.abort(); return get(q) }',
                   'accept': 'globalThis[Symbol.for("wuwei.judged")].add = () => c.abort()'}
        sent = idle(trigger[point] + '\nawait idle({signal:c.signal})')
    assert not sent
    unused(root)
    assert len(idle('await idle()')) == 1


@pytest.mark.parametrize('point', ['send', 'confirmation'])
def test_cancel_after_send(root, idle, point):
    work(root)
    if point == 'send':
        sent = idle('api.synthetic = e => { sent.push(e); c.abort() }; await idle({signal:c.signal})')
    else:
        script = """
api.synthetic = async e => {
  sent.push(e)
  fs.writeFileSync('sent','')
  await flag('confirm')
}
""" + CANCEL
        with held(root, idle, script, confirmation=True) as future:
            unused(root)
            cancel(root)
        sent = future.result()
    assert len(sent) == len(ws.rows(root, 'stop.reminded')) == 1
    assert not idle('await idle()')


RELOAD = """
const copy = await import('./plugin.mjs?again')
await copy.default.setup({tool:{hook},session:api})
await idle()
"""


@pytest.mark.parametrize('count', [3, 12])
def test_idle_once(root, idle, count):
    work(root)
    for caller in [('opencode', 'other'), ('codex', 'root')]:
        with ws.calling(caller):
            ws.record(root, 'stop.reminded', {})
            ws.cache_put(root, 'stop-' + ws.session_key(), dict(lines=['I-1: finish this'], ts=''))
    message, = idle("""
api.synthetic = async e => {
  sent.push(e)
  if (sent.length === 1) await idle()
}
await Promise.all(Array.from({length:""" + str(count) + """}, () => idle()))
""" + RELOAD)
    assert message['sessionID'] == 'root' and 'I-1: finish this' in message['text']
    _, _, row = ws.rows(root, 'stop.reminded')
    assert ws.identity(row) == ('opencode', 'root')
    assert not idle('await idle()')


@pytest.mark.parametrize('cache', [True, False])
def test_failed_record(root, idle, cache):
    work(root)
    folders = [root / ws.DIR / 'ledger']
    if not cache:
        folders.append(root / ws.DIR / 'cache')
    try:
        for folder in folders:
            for path in folder.iterdir():
                path.chmod(0o444)
            folder.chmod(0o555)
        sent = idle("""
for (let i=0; i<4; i++) await idle()
""" + RELOAD + """
if (sent.length !== 1) throw Error('repeat')
Date.prototype.toDateString = () => 'tomorrow'
await idle()
await idle()
""")
    finally:
        for folder in folders:
            folder.chmod(0o755)
            for path in folder.iterdir():
                path.chmod(0o644)
    assert len(sent) == (1 if cache else 2)
    assert not ws.rows(root, 'stop.reminded')
    assert ws._cached(root, 'stop-opencode-root').exists() == cache


def test_send_throws(root, idle):
    work(root)
    tries = idle("""
api.synthetic = e => { sent.push(e); throw Error('failed') }
for (let i=0; i<3; i++) await idle()
""")
    assert len(tries) == 1
    unused(root)
    assert len(idle('await idle()')) == 1


def test_changed_work(root, idle):
    work(root)
    assert len(idle('await idle()')) == 1
    sent = idle("""
const path='.wuwei/cache/board.json'
const board=JSON.parse(fs.readFileSync(path))
const gaps=board.rows[0].gaps
gaps.push({text:'second',actionable:true})
for (const text of ['A','B','A']) {
  gaps[1].text=text
  fs.writeFileSync(path,JSON.stringify(board))
  await idle()
  await idle()
}
""")
    assert [m['text'].splitlines()[1] for m in sent] == ['- I-1: A', '- I-1: B', '- I-1: A']
    assert all('finish this' not in m['text'] for m in sent)
    assert len(ws.rows(root, 'stop.reminded')) == 4


def test_long_work(root, idle):
    work(root, text='é' * 200000)
    message, = idle('await idle(); await idle()')
    assert len(message['text']) == 10000
    assert len(ws.rows(root, 'stop.reminded')) == 1
    assert not idle('await idle()')


def test_idle_confirmation(root, idle):
    work(root)
    event = dict(kind='idle', sessionID='root', directory=str(root), parentID=None, interrupted=False)
    def cli(data):
        out = subprocess.check_output([ws.PLUGIN / 'bin/wuwei', 'hook', 'OpenCode'], cwd=root, text=True, input=json.dumps(data))
        return json.loads(out)['text']
    with ThreadPoolExecutor() as pool:
        a, b = pool.map(cli, [event, event])
    assert a and a == b
    unused(root)
    for value in (None, 0, [a], 'other text'):
        cli(dict(event, said=value))
        unused(root)
    confirm = dict(event, said=a)
    for change in (dict(parentID='child'), dict(interrupted=True), dict(directory=str(root / 'sub')), dict(sessionID='bad.id'), {}):
        data = dict(confirm, **change)
        if not change:
            del data['parentID']
        assert not cli(data)
        unused(root)
    cli(confirm)
    assert ws.cache_get(root, 'stop-opencode-root', 60)['lines'] == ['I-1: finish this']
    assert not cli(confirm)
    assert len(ws.rows(root, 'stop.reminded')) == 1


@pytest.mark.parametrize('change', ['transfer', 'dependency', 'closed', 'removed', 'running', 'done', 'gone'])
def test_change_during_read(root, idle, change, monkeypatch):
    from wuwei import plan
    work(root)
    config = root / ws.DIR / 'config.toml'
    if change in ('dependency', 'done'):
        (root / 'gh').write_text("#!/bin/sh\necho '[]'\n")
        (root / 'gh').chmod(0o700)
        monkeypatch.setenv('PATH', str(root) + ':' + os.environ['PATH'])
        ws._cached(root, 'board').unlink()
        idle("await hooks.context({sessionID:'root',system:[]})")
    with held(root, idle) as future, ws.calling(('opencode', 'other' if change == 'transfer' else 'root')):
        if change == 'transfer':
            ws.record(root, 'plan.pass', {})
            ws.record(root, 'item.updated', {'id': 'I-1'})
        elif change == 'dependency':
            item, = plan.items(root)
            plan.save(root, [dict(item, after=['I-2']), dict(item, id='I-2', title='first')])
            ws.record(root, 'item.added', {'id': 'I-2'})
            ws.record(root, 'item.updated', {'id': 'I-1'})
        elif change == 'closed':
            ws.record(root, 'day.closed', {})
        elif change == 'removed':
            (root / ws.DIR / 'plan.json').unlink()
        elif change == 'running':
            ws.record(root, 'seat.started', dict(agent='a', role='builder', item='I-1'))
        elif change == 'done':
            plan.mark(root, 'I-1', 'done', 'merged')
        else:
            config.rename(root / 'saved')
    if change == 'dependency':
        message, = future.result()
        assert 'I-2: no pull request yet' in message['text'] and 'I-1:' not in message['text']
    else:
        assert not future.result()
        unused(root)
    if change == 'gone':
        (root / 'saved').rename(config)
        assert len(idle('await idle()')) == 1


@pytest.mark.parametrize('change', ['ended', 'retro'])
def test_day_change(root, monkeypatch, change):
    from wuwei import hook
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    work(root)
    original, reads = hook.stop, []
    def stop(*args):
        reply = original(*args)
        if not reads:
            with ws.calling(('opencode', 'other')):
                if change == 'ended':
                    ws.record(root, 'day.ended', {'date': ws.local_day()})
                else:
                    (root / ws.DIR / 'retro').mkdir()
                    (root / ws.DIR / 'retro' / f'{ws.local_day()}.md').touch()
        reads.append(bool(reply))
        return reply
    monkeypatch.setattr(hook, 'stop', stop)
    event = dict(kind='idle', sessionID='root', directory=str(root), parentID=None, interrupted=False)
    assert not hook.handle(root, 'OpenCode', event)['text']
    assert reads == [True, False, False, False]


@pytest.mark.parametrize('cancelled', [False, True])
def test_day_end(root, idle, monkeypatch, cancelled):
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    for sid in ('root', 'B', 'C'):
        work(root, sid)
    if cancelled:
        assert not after_exit(root, idle)
        unused(root)
        assert len(idle("await idle({sessionID:'B'})")) == 1
    else:
        sent = idle("""
api.synthetic = async e => {
  sent.push(e)
  if (e.sessionID==='root') await idle({sessionID:'B'})
}
await idle()
await idle({sessionID:'B'})
await idle()
""")
        assert [m['sessionID'] for m in sent] == ['root', 'B']
    assert len(ws.rows(root, 'day.ended')) == 1
    assert not idle("await idle({sessionID:'C'})")


@pytest.mark.parametrize('command', [
    'cat old.log', "printf 'plan pass recorded yesterday'", "echo 'plan pass recorded; the day is open'",
    'wuwei plan pass --help', 'wuwei plan pass -h', 'wuwei plan pass --reason',
    'wuwei plan pass --reason ready', 'wuwei plan pass --reason ready > /dev/null',
])
def test_planner_evidence(root, idle, monkeypatch, command):
    monkeypatch.setenv('OPENCODE_SESSION_ID', 'root')
    monkeypatch.setenv('PATH', str(ws.PLUGIN / 'bin') + ':' + os.environ['PATH'])
    (root / 'old.log').write_text('Handover: waiting\nplan pass recorded; the day is open\n')
    idle("""
import {spawnSync} from 'node:child_process'
const input={command:""" + json.dumps(command) + """}
const e={sessionID:'root',id:'pass',agent:'build',tool:'shell',codemode:false,input}
await hooks['execute.before'](e)
const {status:exit,stdout:output}=spawnSync('sh',['-c',input.command],{encoding:'utf8'})
await hooks['execute.after']({...e,status:'completed',result:{output:{output,exitCode:exit},metadata:{exit}}})
""")
    success = 'ready' in command
    assert not ws.rows(root, 'plan.session')
    assert bool(ws.rows(root, 'plan.pass')) == success
    work(root, planner=False)
    assert len(idle('await idle()')) == int(success)
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    assert len(idle('await idle()')) == len(ws.rows(root, 'day.ended')) == int(success)


def test_no_planner_id(root, idle, monkeypatch):
    monkeypatch.setenv('OPENCODE', '1')
    subprocess.run([ws.PLUGIN / 'bin/wuwei', 'plan', 'pass', '--reason', 'ready'], cwd=root, check=True)
    with ws.calling(('claude', 'root')):
        ws.record(root, 'plan.session', {})
    work(root, planner=False)
    assert not idle('await idle()')
    with ws.calling(('opencode', 'root')):
        ws.record(root, 'plan.session', {})
    assert not idle('await idle()')


def test_idle_report_paths(root, idle, start, monkeypatch):
    from test_hybrid_gates import stage_report
    from test_seat import candidate
    monkeypatch.setenv('PATH', str(ws.PLUGIN / 'bin') + ':' + os.environ['PATH'])
    reports = {}
    for role, size in [('builder', 600000), ('sentinel-quality', 180000)]:
        text = candidate() + 'report-data-' + 'é' * size
        job, _ = stage_report(root, start, role, text)
        reports[job] = text
    sent = idle("""
import {execSync} from 'node:child_process'
import {writeFileSync} from 'node:fs'
session.id='ses_root'
for (const id of """ + json.dumps(list(reports)) + """) {
  const input={command:'wuwei seat join '+id}
  const e={sessionID:session.id,id,agent:'build',tool:'shell',codemode:false,input}
  await hooks['execute.before'](e)
  const output=execSync(input.command,{encoding:'utf8'})
  writeFileSync(id,output)
  await hooks['execute.after']({...e,status:'completed',result:{output:{output,exitCode:0},metadata:{exit:0}}})
}
await hooks.context({sessionID:session.id,system})
if (!system.length || JSON.stringify(system).includes('report-data-')) throw Error()
system.length=0
await idle()
""")
    assert 'report-data-' not in str(sent)
    for job, text in reports.items():
        path = (root / job).read_text().split()[-1]
        assert (root / path).read_bytes() == text.encode()
    assert not list((root / ws.DIR / 'reports/pending').glob('*'))
