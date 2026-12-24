import json
import shutil
import subprocess
import sys

import pytest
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
  writeFileSync('stub', '#!/bin/sh\ntest "$*" = "hook OpenCode" || exit 1\ncat > request\n'+body,{mode:0o755})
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
assert.deepEqual(JSON.parse(readFileSync('workspace/request')),{...event,kind:'before',directory,parentID:null})
await after()
assert.equal(JSON.parse(readFileSync('workspace/request')).kind,'after')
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
stub(answer({...good,token,text:'refused'}))
await assert.rejects(before)
assert.equal(event.input.command,command)
stub(answer({...good,token}))
await before()
assert.equal(event.input.command,'WUWEI_CALL='+token+' '+command)
stub(answer({kind:'after',ok:true,text:''}))
await after()
const read = () => JSON.parse(readFileSync('workspace/request','utf8'))
assert.equal(read().input.command,command)
assert.equal(read().token,token)
event.input.command = command
stub(answer({...good,token}))
await before()
event.input.command = event.input.command.replace(token,'b'.repeat(32))
const prior = read()
await after()
assert.deepEqual(read(),prior)
await after() // a repeated after has no saved prefix
assert.deepEqual(read(),prior)
event.input.command=command
stub(answer({...good,token}))
await before()
event.input.command+=' --help'
await after()
assert.deepEqual(read(),prior)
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
