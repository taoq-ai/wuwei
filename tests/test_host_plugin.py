import json
import os
import shutil
import subprocess
import sys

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
const hooks = {}, sent = [], system = [], hook = (k,f)=>hooks[k]=f
const session = {id:'root',location:{directory:process.cwd()}}
const get = async()=>session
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
            ws.record(root, 'plan.session', {})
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


def test_idle_once(root, idle):
    work(root)
    with ws.calling(('opencode', 'other')):
        ws.record(root, 'stop.reminded', {})
    with ws.calling(('codex', 'root')):
        ws.record(root, 'stop.reminded', {})
    sent = idle('await Promise.all([idle(), idle()]); await idle()')
    message, = sent
    assert message['sessionID'] == 'root' and 'I-1: finish this' in message['text']
    work(root, text='next task')
    assert idle('await idle()') == []
    _, _, row = ws.rows(root, 'stop.reminded')
    assert ws.identity(row) == ('opencode', 'root')


def test_idle_no_own_work(root, idle):
    work(root, 'other')
    with ws.calling(('opencode', 'root')):
        ws.record(root, 'plan.session', {})
    assert idle('await idle()') == []
    work(root)
    assert len(idle('await idle()')) == 1


def test_idle_planner(root, idle, monkeypatch):
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    work(root, planner=False)
    assert idle('await idle()') == []
    work(root)
    with ws.calling(('opencode', 'root')):
        ws.record(root, 'seat.started', dict(agent='a', role='builder', item='I-1'))
        assert idle('await idle()') == []
        ws.record(root, 'seat.stopped', dict(agent='a'))
    message, = idle('await idle(); await idle()')
    assert 'WUWEI_DAY_END' in message['text']
    assert len(ws.rows(root, 'day.ended')) == 1
    monkeypatch.delenv('WUWEI_DAY_END')
    work(root)
    assert idle('await idle()') == []


def test_idle_encoded_limit(root, idle):
    work(root, 'probe', text='x')
    probe, = idle("session.id='probe'; await idle()")
    size = len(json.dumps(dict(kind='idle', ok=True, text=probe['text'])))
    extra = (1 << 20) - size
    work(root, text='x' + 'é' * (extra // 6) + 'x' * (extra % 6))  # exactly 1 MiB before newline
    message, = idle('await idle()')
    assert 'wuwei status' in message['text']
    assert len(ws.rows(root, 'stop.reminded')) == 2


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


def test_idle_final_signal(root, idle):
    work(root)
    assert idle("""
const controller = new AbortController()
const judged = globalThis[Symbol.for("wuwei.judged")]
judged.add = () => controller.abort()  // abort as the forwarder accepts the CLI reply
await idle({signal:controller.signal})
""") == []


@pytest.mark.parametrize('args', ['--help', '-h', '--reason', '--reason ready'])
def test_idle_pass(root, idle, monkeypatch, args):
    monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    monkeypatch.setenv('OPENCODE_SESSION_ID', 'root')
    monkeypatch.setenv('PATH', str(ws.PLUGIN / 'bin') + ':' + os.environ['PATH'])
    sent = idle("""
import {spawnSync} from 'node:child_process'
const input={command:'wuwei plan pass """ + args + """'}
const e={sessionID:'root',id:'pass',agent:'build',tool:'shell',codemode:false,input}
await hooks['execute.before'](e)
const {status:exit,stdout:output}=spawnSync('sh',['-c',input.command],{encoding:'utf8'})
await hooks['execute.after']({...e,status:'completed',result:{output:{output,exitCode:exit},metadata:{exit}}})
await idle()
""")
    assert len(ws.rows(root, 'plan.session')) == len(sent) == len(ws.rows(root, 'day.ended')) == int(args == '--reason ready')


def wait_until(check):
    import time
    deadline = time.monotonic() + 10
    while not check():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def lock_entry(root, waiting):
    with open('/proc/locks') as locks:
        inode = (root / ws.DIR / 'cache/plan.lock').stat().st_ino
        return any(('->' in line) == waiting and f':{inode} ' in line for line in locks)


@pytest.mark.parametrize('change', ['running', 'gone', 'reminded', 'transfer', 'closed', 'removed', 'done',
                                    'ended', 'retro', 'abort', 'abort-held'])
def test_idle_during_plan_change(root, idle, change, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from wuwei import plan
    work(root)
    if change in ('ended', 'retro'):
        monkeypatch.setenv('WUWEI_DAY_END', '00:00')
    abort = change.startswith('abort')
    script = """
import {existsSync,writeFileSync} from 'node:fs'
const controller = new AbortController()
const pending = idle({signal:controller.signal})
while (!existsSync('abort')) await new Promise(resolve=>setTimeout(resolve,10))
controller.abort()
writeFileSync('cancelled','')
await pending
""" if abort else 'await idle()'
    def cancel():
        (root / 'abort').touch()
        wait_until((root / 'cancelled').exists)
    path = root / ws.DIR / 'plan.json'
    with ThreadPoolExecutor() as pool:
        with plan.lock(root) as items:
            future = pool.submit(idle, script)
            wait_until(lambda: future.done() or lock_entry(root, True))
            assert not future.done()
            with ws.calling(('opencode', 'other' if change in ('transfer', 'ended') else 'root')):
                if change == 'gone':
                    (root / ws.DIR / 'config.toml').unlink()
                elif change == 'running':
                    ws.record(root, 'seat.started', dict(agent='a', role='builder', item='I-1'))
                elif change == 'reminded':
                    ws.record(root, 'stop.reminded', {})
                elif change == 'transfer':
                    ws.record(root, 'plan.session', {})
                    ws.record(root, 'item.updated', {'id': 'I-1'})
                elif change == 'closed':
                    ws.record(root, 'day.closed', {})
                elif change == 'removed':
                    path.unlink()
                elif change == 'done':
                    plan.save(root, [dict(items[0], status='done')])
                elif change == 'ended':
                    ws.record(root, 'day.ended', {'date': ws.local_day()})
                elif change == 'retro':
                    (root / ws.DIR / 'retro').mkdir()
                    (root / ws.DIR / 'retro' / f'{ws.local_day()}.md').touch()
                elif change == 'abort':
                    cancel()
                else:
                    path.rename(root / 'saved')
                    os.mkfifo(path)  # hold the CLI on the locked plan read
                    pipe = os.open(path, os.O_RDWR)
        if change == 'abort-held':
            wait_until(lambda: lock_entry(root, False))
            cancel()
            path.unlink()
            (root / 'saved').rename(path)
            os.write(pipe, path.read_bytes())
            os.close(pipe)
        assert future.result() == []
    assert len(ws.rows(root, 'stop.reminded')) == int(change == 'reminded')
    assert len(ws.rows(root, 'day.ended')) == int(change == 'ended')
    if abort:
        assert len(idle('await idle()')) == 1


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
