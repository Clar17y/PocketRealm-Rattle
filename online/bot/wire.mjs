import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {readFileSync} from 'node:fs'
import {createServer} from 'node:https'
import {performance} from 'node:perf_hooks'
import {setTimeout as wait} from 'node:timers/promises'
import {env,id} from './fixtures.mjs'
import {redis} from './redis.mjs'
import {game,polls} from './game.mjs'
import {interaction,discord,rest} from './discord.mjs'
import {upgrade} from './gateway.mjs'

export async function http(lab,req,res) {
  lab.pending++
  let idle = false
  try {
    const chunks = []
    for await (const chunk of req) chunks.push(chunk)
    const url = new URL(req.url,'https://'+req.headers.host)
    const service = {'discord.com':'discord','game.example.invalid':'game'}[url.hostname]
    if (!service) throw Error('Unexpected HTTP host')
    if (service==='game' && req.headers.authorization!==undefined) throw Error('Unexpected Discord identity')
    if (service==='discord' && req.headers['x-pocketrealm-bot-key']!==undefined) throw Error('Unexpected game identity')
    const query = Object.fromEntries([...new Set(url.searchParams.keys())].map(k=>{
      const values = url.searchParams.getAll(k)
      return [k,values.length===1?values[0]:values]
    }))
    const r = {service,method:req.method,path:url.pathname.replaceAll('%40','@'),query}
    if (service==='discord' && !/^\/api\/v10\/(interactions|webhooks)\//.test(r.path) &&
        req.headers.authorization!=='Bot '+lab.env.DISCORD_BOT_TOKEN)
      throw Error('Discord REST requires Authorization with the correct Bot token')
    if (service==='discord' && !lab.setupFetch && !/^DiscordBot \(\S+, [^)\s]+\)/.test(req.headers['user-agent'] ?? ''))
      throw Error('Discord REST requires User-Agent DiscordBot (address, version)')
    if (chunks.length) {
      if (service==='discord' && req.headers['content-type']?.split(';',1)[0].trim().toLowerCase()!=='application/json')
        throw Error('Discord REST bodies require Content-Type application/json')
      try { r.body = JSON.parse(Buffer.concat(chunks)) }
      catch { throw Error(service+' request body is not valid JSON') }
    }
    if (req.headers['x-audit-log-reason']) r.reason = decodeURIComponent(req.headers['x-audit-log-reason'])
    if (service==='game' && req.headers['x-pocketrealm-bot-key']!==lab.env.DISCORD_INTERNAL_API_KEY)
      throw Error('Missing game identity')
    const reply = lab.hostRequest ? lab.hostRequest(r) : service==='game' ? lab.forward
      ? await lab.forward(lab,r,req,Buffer.concat(chunks)) : game(lab,r) : rest(lab,r)
    idle = reply.idle
    if (reply.status===429) lab.retry = {path:r.path,after:performance.now()+Number(reply.headers['retry-after'])*1000}
    else if (lab.retry?.path===r.path) {
      if (performance.now()<lab.retry.after-10) throw Error('Retried before Retry-After')
      lab.retry = null
    }
    if (reply.delay) {
      const route = r.path.slice('/api/v1/discord/'.length)
      lab.busy.add(route)
      await wait(reply.delay)
      lab.busy.delete(route)
    }
    if (reply.drop) return res.destroy()
    res.writeHead(reply.status??200,reply.status===204?{}:{'content-type':'application/json',...reply.headers})
    res.end(reply.raw??JSON.stringify(reply.body))
  } catch (e) {
    lab.error ??= e
    res.destroy()
  } finally {
    lab.pending--
    if (!idle) lab.touch()
  }
}

function launch(lab,register=false) {
  const command = process.env.BOT_PROGRAM
  const args = command ? (register?['register']:[]) :
    ['--import','./bot/time.mjs','apps/discord-bot/dist/'+(register?'commands/register':'index')+'.js']
  const child = spawn(command??process.execPath,args,{env:{...process.env,SSL_CERT_FILE:process.env.NODE_EXTRA_CA_CERTS,...lab.env,LOG_LEVEL:'warn'},
    stdio:['ignore','pipe','pipe']})
  child.stdout.on('data',chunk=>{
    for (const line of String(chunk).split('\n')) {
      try {
        const {msg,error} = JSON.parse(line)
        lab.notice = [msg,error?.name,error?.code,error?.stack?.split('\n')[1]]
      } catch {}
    }
  })
  child.stderr.on('data',data=>{
    // Keep exception types and stack locations only.
    lab.diagnostic = String(data).split('\n').filter(line=>/^\s+at /.test(line)).slice(0,3).join('\n')
  })
  child.on('error',e=>{lab.error=e})
  child.on('exit',(code,signal)=>{ lab.exit = {code,signal} })
  lab.child = child
}

async function until(lab,done,timeout=12000,allowExit=false) {
  const start = performance.now()
  for (;;) {
    if (lab.error) throw lab.error
    if (lab.exit && !allowExit) throw Error('Unexpected exit '+JSON.stringify(lab.exit)+' '+lab.diagnostic)
    if (done()) return
    if (performance.now()-start>timeout) throw Error('Timeout '+JSON.stringify({
      sessions:lab.sessions,initial:[...lab.initial],pending:lab.pending,diagnostic:lab.diagnostic}))
    await wait(10)
  }
}

// Where the original goes on for nothing, another program ends itself.
const ends = s=>process.env.BOT_PROGRAM && s.ends

async function run(lab,s) {
  lab.current = s
  lab.step = {name:s.name,lanes:{},ids:[],redis:[],idle:[]}
  lab.steps.push(lab.step)
  lab.answers = new Map(Object.entries(s.game??{}).map(([key,value])=>[key,[value].flat()]))
  lab.faults = (s.faults??[]).map(([match,...values])=>({match,values}))
  lab.touch()
  if (s.start || s.register) {
    lab.exit = null
    if (s.start) lab.initial = new Set(s.initial??Object.keys(polls))
    launch(lab,s.register)
    if (s.register) await until(lab,()=>lab.exit,12000,true)
    else if (!s.failStart && !s.signal) await until(lab,()=>lab.sessions && !lab.initial.size)
  }
  if (s.act) await s.act(lab,(fn,ms,exit)=>until(lab,fn,ms,exit),wait)
  if (s.command || s.button || s.modal) interaction(lab,s)
  if (s.pause && !ends(s)) await wait(s.pause)
  if (s.signal) {
    if (s.inFlight) await until(lab,()=>lab.pending && !lab.answers.get(s.inFlight)?.length)
    lab.child.kill(s.signal)
  }
  if (s.signal || s.failStart || s.register || ends(s)) {
    await until(lab,()=>lab.exit,12000,true)
    lab.step.exit = lab.exit
    await until(lab,()=>!lab.pending,12000,true)
  } else {
    await until(lab,()=>!lab.pending && performance.now()-lab.last>=(s.quiet??85) &&
      (!s.jobs || [...lab.answers.values()].every(values=>!values.length)) &&
      (!s.done || s.done(lab)),s.timeout,s.stopped)
  }
  for (const [key,values] of lab.answers) if (values.length) throw Error('Missing game request '+key)
  for (const fault of lab.faults) if (fault.values.length) throw Error('Unused fault '+fault.match)
  if (lab.retry) throw Error('Missing rate limit retry')
}

export async function wire(suite,action) {
  const sockets = new Set()
  const lab = {
    steps:[],seq:0,sessions:0,pending:0,initial:new Set(),busy:new Set(),heartbeat:suite.heartbeat,
    env:{...env,DISCORD_WELCOME_CHANNEL_ID:id(10),DISCORD_SUPPORT_STAFF_ROLE_IDS:id(11),
      DISCORD_LEVEL_ROLE_MAP:'2:'+id(17)+',5:'+id(18),...suite.env},
    track(socket) {
      sockets.add(socket)
      socket.on('error',()=>{})
      socket.on('close',()=>sockets.delete(socket))
    },
    touch(){this.last = performance.now()},
    log(request,lane='main') {
      ;(this.step.lanes[lane]??=[]).push(request)
      this.touch()
    }
  }
  // Do not let a replay pass by copying IDs from the reference.
  discord(lab,action==='record' ? 10000 : 20000)
  suite.prepare?.(lab)
  const https = createServer({key:readFileSync('/tmp/service.key'),cert:readFileSync('/tmp/service.pem')},
    (req,res)=>http(lab,req,res))
  https.on('connection',socket=>lab.track(socket))
  https.on('upgrade',(req,socket)=>{
    try {upgrade(lab,req,socket)} catch(e) {lab.error??=e;socket.destroy()}
  })
  const cache = redis(lab)
  try {
    const host = suite.host??'127.0.0.1'
    await Promise.all([once(https.listen(443,host),'listening'),once(cache.listen(6379,host),'listening')])
    if (suite.play) return await suite.play(lab,s=>run(lab,s))
    const cases = [...suite]
    if (!cases[0]?.start && !cases[0]?.register) cases.unshift({start:true,name:'ready'})
    for (const s of cases) {
      await run(lab,s)
      if (ends(s)) break
    }
    return lab.steps
  } catch (error) {
    console.error(lab.step?.name, Object.values(lab.step?.lanes??{}).flat().map(r=>r.path??r.op??r.close),
      lab.step?.redis.map(args=>args[0]),lab.diagnostic,lab.notice)
    throw error
  } finally {
    // A failed spawn has no PID and never emits exit.
    if (lab.child?.pid && !lab.exit) {
      lab.child.kill('SIGKILL')
      await once(lab.child,'exit')
    }
    for (const s of sockets) s.destroy()
    https.close()
    cache.close()
  }
}
