// The two short-lived commands share the wire lab's HTTPS listener, clock, ID bindings and retry checks.
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync} from 'node:fs'
import {env, id} from './fixtures.mjs'

const hook = 'fixture-hook-private-1234'
const token = 'fixture-setup-token'
const endpoint = 'https://discord.com/api/webhooks/'
const settings = '/game/apps/api/.discord-setup.env'
const generated = '/game/apps/discord-bot/dist/discord/duelCustomEmoji.ts'
const assets = '/tmp/duel-assets'
const app = 'applications/'+id(1)+'/emojis'
const guild = 'guilds/'+id(2)
const native = process.env.BOT_PROGRAM

export function clean(value) {
  if ([hook, token, endpoint, env.DISCORD_BOT_TOKEN, env.DISCORD_INTERNAL_API_KEY].some(secret=>value.includes(secret)))
    throw Error('Secret in host command output or request')
  return value
}

function saved() {
  if (!existsSync(settings)) return null
  if (native && (statSync(settings).mode & 0o777)!==0o600) throw Error('Setup file is not private')
  const text = readFileSync(settings,'utf8').replaceAll(token,'$token')
  return clean(text.replace(/https:\/\/discord\.com\/api\/webhooks\/(\d+)\/([^\s]+)/g,(_,key,value)=>{
    if (value!==hook) throw Error('Wrong webhook secret')
    return '$webhook/'+key
  }))
}

export function mapLine(source) {
  const rows = [...source.matchAll(/^  (\w+): '(\d+)',$/gm)].map(([,name,key])=>[name,key])
  if (!rows.length) throw Error('Missing generated emoji map')
  rows.sort(([a],[b])=>a<b?-1:a>b?1:0)
  return 'DISCORD_EMOJI_MAP='+rows.map(([name,key])=>name+'=<:'+name+':'+key+'>').join(',')+'\n'
}

export function state(seed={}) {
  return {roles:[], channels:[], messages:[], hooks:[], rules:[], items:[], ...structuredClone(seed)}
}

function failure(fault) {
  if (fault==='disconnect') return {drop:true}
  if (fault==='broken') return {raw:'{'}
  if (fault===429) return {status:429, headers:{'retry-after':'0.25','x-ratelimit-scope':'shared'},
    body:{message:'Wait', retry_after:0.25, global:false}}
  return {status:fault,body:{message:'Rejected',code:50013}}
}

export function handle(lab, db, r, command, step) {
  if (r.service!=='discord' || !r.path.startsWith('/api/v10/')) throw Error('Unexpected host command destination')
  clean(JSON.stringify(r))
  lab.log(r)
  if (step.offline) return {drop:true}
  const {method,body} = r
  const path = r.path.slice(9)
  const route = method+' '+path
  const create = (rows,kind,extra={})=>{
    const row = {id:lab.issue(kind),...body,...extra}
    rows.push(row)
    return {body:row}
  }
  const patch = rows=>{
    const row = rows.find(x=>x.id===path.split('/').at(-1))
    if (!row) throw Error('Unknown update target')
    Object.assign(row,body)
    return {body:row}
  }
  if (step.fault && !step.used && (command==='setup' ? body?.name==='duels' : body?.name==='ko')) {
    step.used = true
    return failure(step.fault)
  }
  if (command==='emojis') {
    if (route==='GET '+app) return {body:{items:db.items}}
    if (route==='POST '+app) return create(db.items,'emoji',{name:body.name})
    throw Error('Unexpected emoji route')
  }
  if (route==='GET users/@me') return {body:{id:id(1)}}
  for (const [suffix,kind,rows] of [['roles','role',db.roles],['channels','channel',db.channels],
    ['auto-moderation/rules','rule',db.rules]]) {
    if (route==='GET '+guild+'/'+suffix) return {body:rows}
    if (route==='POST '+guild+'/'+suffix) return create(rows,kind)
  }
  if (method==='PUT' && db.roles.some(role=>path===guild+'/members/'+id(1)+'/roles/'+role.id)) return {status:204}
  if (method==='PATCH' && path.startsWith(guild+'/auto-moderation/rules/')) return patch(db.rules)
  const room = db.channels.find(c=>path==='channels/'+c.id || path.startsWith('channels/'+c.id+'/'))
  if (room) {
    const prefix = 'channels/'+room.id
    const here = row=>row.channel_id===room.id
    if (route==='PATCH '+prefix) return patch(db.channels)
    if (route==='GET '+prefix+'/messages') return {body:db.messages.filter(here).slice(-50)}
    if (route==='POST '+prefix+'/messages') return create(db.messages,'message',{author:{id:id(1)},channel_id:room.id})
    if (route==='GET '+prefix+'/webhooks') return {body:db.hooks.filter(here).map(row=>
      row.direct ? {id:row.id,name:row.name,url:endpoint+row.id+'/'+hook} : row)}
    if (route==='POST '+prefix+'/webhooks') return create(db.hooks,'hook',{channel_id:room.id,token:hook})
  }
  throw Error('Unexpected setup route')
}

async function compileSetup() {
  const {default:ts} = await import('typescript')
  for (const name of ['scripts/setup-discord-server','src/services/discordServerSetup']) {
    const file = '/game/apps/api/'+name
    writeFileSync(file+'.js',ts.transpile(readFileSync(file+'.ts','utf8'),
      {module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}))
  }
}

async function execute(lab, command, step) {
  const setup = command==='setup'
  const cwd = '/game/apps/'+(setup?'api':'discord-bot')
  const args = native ? [command] : [setup?'scripts/setup-discord-server.js':'dist/scripts/uploadDuelEmojis.js']
  if (!setup && !step.fromEnv) args.push(step.empty?'/tmp/no-png':assets)
  const vars = {...env, ...step.env, SSL_CERT_FILE:process.env.NODE_EXTRA_CA_CERTS,
    NODE_EXTRA_CA_CERTS:process.env.NODE_EXTRA_CA_CERTS, TZ:'UTC', LOG_LEVEL:step.log??'silent',
    REFERENCE_SECONDS:process.env.REFERENCE_SECONDS, LD_PRELOAD:process.env.LD_PRELOAD}
  if (step.fromEnv) vars.DUEL_EMOJI_ASSET_DIR = assets
  if (step.local) {
    writeFileSync(settings,"# keep\r\n DISCORD_BOT_TOKEN = '"+token+"'\r\nDISCORD_GUILD_ID="+id(2)+
      '\r\nDISCORD_AUTOMOD_EXTRA_KEYWORDS= gold spam, ,token leak\r\nDISCORD_SUPPORT_TRIAGE_WEBHOOK_URL=old\r\n\r\n',{mode:0o600})
  }
  lab.env = {...vars, DISCORD_BOT_TOKEN:existsSync(settings) && setup && readFileSync(settings,'utf8').includes(token)
    ? token : vars.DISCORD_BOT_TOKEN}
  if (!setup && !native) rmSync(generated,{force:true})
  // The old script relies on umask. Test the native file mode with a permissive mask.
  const mask = process.umask(native?0o022:0o077)
  try {
    lab.child = spawn(native??process.execPath,args,{cwd,env:vars,stdio:['ignore','pipe','pipe'],
      timeout:30000,killSignal:'SIGKILL'})
  } finally { process.umask(mask) }
  const child = lab.child
  let out = '', err = ''
  child.stdout.setEncoding('utf8').on('data',s=>{out+=s})
  child.stderr.setEncoding('utf8').on('data',s=>{err+=s})
  const [code,signal] = await once(child,'close')
  lab.exit = lab.step.exit = {code,signal}
  if (lab.error) throw lab.error
  if (signal || ![0,1].includes(code)) throw Error('Host command did not finish')
  clean(out+err)
  if (step.fault && !step.used) throw Error('Unused host command fault')
  if (step.offline && !lab.step.lanes.main?.length) throw Error('No connection attempt')
  // A transport fault can be retried. Record the library's actual choice, including the exit.
  if (!native && !step.fault && code!==Number(!!step.reject)) throw Error('Unexpected original exit for '+step.name)
  if (!native && !setup) {
    if (out && code===0) throw Error('Unexpected uploader output at silent log level')
    if (code===0) out = mapLine(readFileSync(generated,'utf8'))
    else if (existsSync(generated)) throw Error('Failed upload wrote a map')
    else out = '' // The uploader reports errors through the logger.
  }
  lab.log({stdout:out,file:setup?saved():null})
}

export function host(command, cases) {
  return Object.assign(cases,{async play(lab) {
    const setup = command==='setup'
    lab.setupFetch = setup && !native
    if (setup && !native) await compileSetup()
    if (!setup) {
      mkdirSync(assets+'/icons',{recursive:true})
      for (const [name,data] of [['hp_full.png',[0,255]],['bar_empty.png',[1]],['icons/ko.PNG',[2,3,4]],
        ['icons/ward.png',[5,6,7,8]],['ignored.txt',[9]]]) writeFileSync(assets+'/'+name,Buffer.from(data))
    }
    let db
    for (const spec of cases) {
      const step = {...spec}
      if (!step.resume) {
        db = state(step.seed)
        if (setup) rmSync(settings,{force:true})
      }
      lab.retry = null
      lab.step = {name:step.name,lanes:{},ids:[],redis:[]}
      lab.steps.push(lab.step)
      lab.hostRequest = r=>handle(lab,db,r,command,step)
      await execute(lab,command,step)
    }
    return lab.steps
  }})
}
