import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {existsSync,mkdirSync,mkdtempSync,readFileSync,rmSync,writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {Readable} from 'node:stream'
import {gzipSync} from 'node:zlib'
import {discord} from './discord.mjs'
import {env,id} from './fixtures.mjs'
import {upgrade} from './gateway.mjs'
import {http} from './wire.mjs'

async function rest() {
  const auth = {authorization:'Bot '+env.DISCORD_BOT_TOKEN}
  const json = {'content-type':'Application/JSON; charset=UTF-8'}
  async function check(method,path,headers,body,error) {
    const lab = {env,pending:0,current:{},faults:[],step:{ids:[]},log(){},touch(){}}
    discord(lab,100)
    lab.interactions.set('token',{id:id(3),channel_id:id(4)})
    const req = Object.assign(Readable.from(body?[Buffer.from(body)]:[]),{
      method,url:'/api/v10/'+path,headers:{host:'discord.com',...headers}
    })
    let status
    await http(lab,req,{writeHead(code){status=code},end(){},destroy(){status='refused'}})
    if (error) {
      assert.equal(status,'refused')
      assert.match(lab.error.message,error)
    } else {
      assert.ifError(lab.error)
      assert.ok(status>=200 && status<300)
    }
  }
  await check('GET','gateway/bot',auth)
  for (const authorization of [undefined,'Bot wrong','Bearer '+env.DISCORD_BOT_TOKEN])
    await check('GET','gateway/bot',{authorization},null,/Authorization/)
  const callback = 'interactions/'+id(3)+'/token/callback'
  await check('POST',callback,json,'{"type":5}')
  await check('POST','webhooks/'+id(1)+'/token',json,'{}')
  await check('POST',callback,{},'{}',/Content-Type/)
  await check('POST',callback,{'content-type':'application/jsonp'},'{}',/Content-Type/)
  await check('POST',callback,json,'bad',/valid JSON/)
  console.log('Checked Discord REST authorization, exceptions and JSON bodies')
}

function gateway() {
  function connect(query) {
    const req = {url:'/?'+query,headers:{host:'gateway.discord.gg','sec-websocket-key':'test'}}
    const lab = {}
    upgrade(lab,req,{write(){},setNoDelay(){},on(){}})
    assert.ok(lab.send)
  }
  connect('encoding=json&v=10')
  for (const query of ['encoding=json','v=9&encoding=json','v=10','v=10&encoding=etf'])
    assert.throws(()=>connect(query),/v=10 and encoding=json/)
  console.log('Checked gateway version and encoding')
}

function exits(cwd) {
  const marker = join(cwd,'completed')
  // An offline replacement answers one call per suite.
  writeFileSync(join(cwd,'pure'),"process.stdin.on('data',()=>console.log(JSON.stringify({value:1})))")
  mkdirSync(join(cwd,'bot/recordings'),{recursive:true})
  for (const [name,value] of [['pure-match',1],['pure-diff',2]])
    writeFileSync(join(cwd,'bot/recordings',name+'.json.gz'),gzipSync(JSON.stringify([{path:'a',name:'b',args:[],value}])))
  const env = {BOT_PROGRAM:join(cwd,'missing-program'),BOT_REPLAY_MARKER:marker}
  function check(status,...args) {
    const result = spawnSync(process.execPath,[join(import.meta.dirname,'run.mjs'),...args],{
      cwd,encoding:'utf8',timeout:10000,env
    })
    assert.equal(result.status,status,result.stderr)
    assert.equal(existsSync(marker),status===1)
    return result
  }
  assert.match(check(2,'record').stderr,/record requires at least one suite name/)
  assert.match(check(2,'replay','pure-match').stderr,/ENOENT/)
  env.BOT_PROGRAM = process.execPath
  check(0,'replay','pure-match')
  check(2,'replay','pure-missing')
  check(2,'replay','pure-diff','pure-missing')
  const result = check(1,'replay','pure-diff','pure-match')
  assert.match(result.stdout,/pure-match 1 calls 0 different/)
  assert.deepEqual(JSON.parse(readFileSync(marker)),['pure-diff','pure-match'])
  console.log('Checked record names, crashes and complete replay differences')
}

export async function testLab() {
  await rest()
  gateway()
  const cwd = mkdtempSync(join(tmpdir(),'bot-test-'))
  try { exits(cwd) }
  finally { rmSync(cwd,{recursive:true,force:true}) }
}
