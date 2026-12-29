import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {existsSync,mkdirSync,mkdtempSync,readFileSync,rmSync,writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {Readable} from 'node:stream'
import {test} from 'node:test'
import {pathToFileURL} from 'node:url'
import {gzipSync} from 'node:zlib'
import {discord} from './discord.mjs'
import {env,id} from './fixtures.mjs'
import {upgrade} from './gateway.mjs'
import {http} from './wire.mjs'
import {clean,handle,mapLine,state} from './host.mjs'
import {difference} from './compare.mjs'

function tools() {
  const step = {name:'host',lanes:{main:[]},ids:[],exit:{code:0,signal:null}}
  const lab = {step,log:r=>step.lanes.main.push(r)}
  discord(lab,100)
  const db = state()
  const request = (method,path,body)=>({service:'discord',path:'/api/v10/'+path,method,body,query:{}})
  const guild = 'guilds/'+id(2)
  const setup = r=>handle(lab,db,r,'setup',{})
  const room = setup(request('POST',guild+'/channels',{name:'duels',type:0})).body
  const path = 'channels/'+room.id
  setup(request('PATCH',path,{parent_id:id(88)}))
  assert.equal(setup(request('GET',guild+'/channels')).body[0].parent_id,id(88))
  setup(request('POST',path+'/messages',{content:'Hello'}))
  assert.equal(setup(request('GET',path+'/messages')).body[0].author.id,id(1))
  const fault = {fault:429}
  const post = request('POST','applications/'+id(1)+'/emojis',{name:'ko',image:'data:image/png;base64,AA=='})
  const send = ()=>handle(lab,db,post,'emojis',fault)
  assert.equal(send().status,429)
  assert.equal(db.items.length,0)
  const key = send().body.id
  const stdout = mapLine("  ko: '"+key+"',\n  hp_full: '"+id(33)+"',\n")
  assert.equal(stdout,'DISCORD_EMOJI_MAP=hp_full=<:hp_full:'+id(33)+'>,ko=<:ko:'+key+'>\n')
  lab.log({stdout,file:'$webhook/'+id(3)})
  for (const change of [s=>s.exit.code++,s=>s.lanes.main.reverse(),s=>s.lanes.main.at(-1).file=null,
    s=>s.lanes.main.at(-1).stdout='',s=>s.lanes.main.at(-2).body.image='different']) {
    const other = structuredClone(step)
    change(other)
    assert(difference([step],[other]))
  }
  for (const secret of [env.DISCORD_BOT_TOKEN,env.DISCORD_INTERNAL_API_KEY,'https://discord.com/api/webhooks/'])
    assert.throws(()=>clean(secret),/Secret/)
  assert.throws(()=>setup(request('DELETE',path)),/Unexpected/)
}

async function rest() {
  const key = {'x-pocketrealm-bot-key':env.DISCORD_INTERNAL_API_KEY}
  const authGame = async (headers,error)=>{
    let sent = false
    const lab = {env,pending:0,touch(){},forward(){sent=true; return {status:200}}}
    const req = Object.assign(Readable.from([]),{method:'GET',url:'/api/v1/discord/support/tickets/unposted',
      headers:{host:'game.example.invalid',...headers}})
    await http(lab,req,{writeHead(){},end(){},destroy(){}})
    assert.equal(sent,!error)
    if (error) assert.match(lab.error.message,error)
    else assert.ifError(lab.error)
  }
  const auth = {authorization:'Bot '+env.DISCORD_BOT_TOKEN}
  const json = {'content-type':'Application/JSON; charset=UTF-8'}
  async function check(method,path,headers,body,error) {
    const lab = {env,pending:0,current:{},faults:[],step:{ids:[]},log(){},touch(){}}
    discord(lab,100)
    lab.interactions.set('token',{id:id(3),channel_id:id(4)})
    const req = Object.assign(Readable.from(body?[Buffer.from(body)]:[]),{
      method,url:'/api/v10/'+path,headers:{host:'discord.com','user-agent':'DiscordBot (https://example.org, 1.0)',...headers}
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
  await authGame(key)
  await authGame({},/Missing game identity/)
  await authGame({...key,...auth},/Unexpected Discord identity/)
  await check('GET','gateway/bot',{...auth,...key},null,/Unexpected game identity/)
  await check('GET','gateway/bot',auth)
  for (const authorization of [undefined,'Bot wrong','Bearer '+env.DISCORD_BOT_TOKEN])
    await check('GET','gateway/bot',{authorization},null,/Authorization/)
  for (const agent of [undefined,'','node','DiscordBot','DiscordBot (https://example.org)'])
    await check('GET','gateway/bot',{...auth,'user-agent':agent},null,/User-Agent/)
  const callback = 'interactions/'+id(3)+'/token/callback'
  await check('POST',callback,{...json,...key},'{}',/Unexpected game identity/)
  await check('POST',callback,json,'{"type":5}')
  await check('POST','webhooks/'+id(1)+'/token',json,'{}')
  await check('POST',callback,{},'{}',/Content-Type/)
  await check('POST',callback,{'content-type':'application/jsonp'},'{}',/Content-Type/)
  await check('POST',callback,json,'bad',/valid JSON/)
  await check('POST',callback,{...json,'user-agent':'node'},'{}',/User-Agent/)
  console.log('Checked Discord REST authorization, program name, exceptions and JSON bodies')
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

function heartbeats() {
  function beats(seq,numbers,{resume=seq,noAck=false}={}) {
    const lab = {seq,sessions:0,env,log(){},guild(){return {}}}
    let acks = 0
    function write(frame) {
      if (typeof frame==='string') return
      const payload = JSON.parse(frame.subarray(frame[1]===126?4:2))
      if (payload.op===11) {
        assert.deepEqual(payload,{op:11,d:null})
        acks++
      }
    }
    let receive
    const req = {url:'/?encoding=json&v=10',headers:{host:'gateway.discord.gg','sec-websocket-key':'test'}}
    upgrade(lab,req,{write,setNoDelay(){},destroy(){},on(name,read){ if (name==='data') receive = read }})
    function send(message) {
      const body = Buffer.from(JSON.stringify(message))
      assert.ok(body.length<126)
      receive(Buffer.concat([Buffer.from([0x81,0x80|body.length,0,0,0,0]),body]))
    }
    send({op:1,d:null})
    assert.equal(acks,1)
    send({op:resume===null?2:6,d:{token:env.DISCORD_BOT_TOKEN,seq:resume}})
    if (lab.error) return lab.error.message
    lab.noAck = noAck
    for (const d of numbers) {
      send({op:1,d})
      if (lab.error) return lab.error.message
      lab.seq = seq+3
    }
    assert.equal(acks,noAck?1:numbers.length+1)
  }
  // An event can still be on its way at the next heartbeat, but not after the acknowledgement.
  assert.equal(beats(0,[null,1,3,3]),undefined)
  assert.equal(beats(0,[1,2,3]),undefined)
  assert.equal(beats(0,[null,2,3],{resume:null}),undefined)
  assert.equal(beats(42,[42,43,45]),undefined)
  assert.equal(beats(42,[43],{noAck:true}),undefined)
  for (const resume of [41,43,'42']) assert.match(beats(42,[],{resume}),/Resume/)
  for (const wrong of [1,41,null]) assert.match(beats(42,[wrong]),/wrong sequence/)
  for (const wrong of [[2],[null,null],[null,0],[null,4],[null,'3'],[null,1,2]])
    assert.match(beats(0,wrong),/wrong sequence/)
  console.log('Checked the sequence of heartbeats')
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
  const file = join(cwd,'pure')
  const good = readFileSync(file)
  env.BOT_PURE_TIMEOUT_MS = "500"
  for (const reply of ['', 'process.stdout.write("{")', 'console.log(\'{"value":1}\')']) {
    writeFileSync(file,"setInterval(()=>{},1000); process.stdin.on('data',()=>{"+reply+"})")
    assert.match(check(2,'replay','pure-match').stderr,/Timed out/)
  }
  writeFileSync(file,"process.stdin.on('data',()=>console.log('{\"value\":1}\\n{\"value\":1}'))")
  assert.match(check(2,'replay','pure-match').stderr,/Extra answer/)
  delete env.BOT_PURE_TIMEOUT_MS
  writeFileSync(file,good)
  const result = check(1,'replay','pure-diff','pure-match')
  assert.match(result.stdout,/pure-match 1 calls 0 different/)
  assert.deepEqual(JSON.parse(readFileSync(marker)),['pure-diff','pure-match'])
  console.log('Checked record names, crashes and complete replay differences')
}

if (import.meta.url===pathToFileURL(process.argv[1]).href) {
  test('host commands',tools)
  test('service credentials',rest)
  test('gateway',gateway)
  test('heartbeat',heartbeats)
  test('pure launcher',testExits)
}

function testExits() {
  const cwd = mkdtempSync(join(tmpdir(),'bot-test-'))
  try { exits(cwd) }
  finally { rmSync(cwd,{recursive:true,force:true}) }
}

export async function testLab() {
  tools()
  await rest()
  gateway()
  heartbeats()
  testExits()
}
