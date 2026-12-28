import assert from 'node:assert/strict'
import { request as send } from 'node:http'
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from 'node:fs'
import { gzipSync, gunzipSync, brotliDecompressSync, inflateSync, zstdDecompressSync } from 'node:zlib'
import Redis from 'ioredis'
import { prepare } from '../reference/fixtures.mjs'
import { database, delta, parse } from '../reference/storage.mjs'
import { Clients, original, request, serve } from '../reference/session.mjs'
import { arrange, deliverTo, startServices } from '../reference/services.mjs'
import { isLocalLab } from '../reference/target.mjs'
import { wire } from './wire.mjs'
import { polls } from './game.mjs'
import { id } from './fixtures.mjs'
import { compare, test } from './pairs/compare.mjs'

const [action,...names] = process.argv.slice(2)
const host = process.env.BOT_ADDRESS
const native = process.env.REFERENCE_NATIVE === '1'
const dir = 'bot/pairs/recordings'

// Keep the original query, bytes and headers. Only the request id comes from the lab.
async function relay(req, bytes, key) {
  const headers = {...req.headers, 'x-request-id':request(key,null,'GET /discord/link').headers['x-request-id']}
  return new Promise((resolve,reject)=>{
    const call = send(original,{path:req.url,method:req.method,headers,signal:AbortSignal.timeout(15000)},res=>{
      const chunks = []
      res.on('data',chunk=>chunks.push(chunk)).on('error',reject).on('end',()=>{
        resolve({status:res.statusCode,headers:res.headers,raw:Buffer.concat(chunks)})
      })
    })
    call.on('error',reject)
    call.end(bytes)
  })
}

async function play(name,store,users,suite) {
  const clients = new Clients(original,users)
  deliverTo(clients)
  const base = await store.snapshot()
  const steps = await wire({
    host,env:{REDIS_URL:'redis://'+host+':6379',DISCORD_INTERNAL_API_KEY:process.env.DISCORD_INTERNAL_API_KEY,...suite.env},
    async play(lab,run) {
      let previous = base
      const records = []
      let number
      lab.forward = async (lab,r,req,bytes)=>{
        const route = r.path.replace(/^\/api\/v1\/discord\//,'')
        if (route===r.path) throw Error('Unexpected game route')
        const poll = r.method==='GET' && Object.hasOwn(polls,route)
        const lane = lab.current.jobs ? route.split('/')[0] : 'main'
        const cut = lab.current.cut
        const drop = cut?.route.test(route) && !cut.used
        if (drop) {
          cut.used = true
          r.drop = cut.when
        }
        if (drop && cut.when==='before') {
          lab.log(r,lane)
          return {drop:true}
        }
        // Empty timer reads must not move the next foreground draw.
        const index = poll ? route+'/'+(++number[route]) : ++number.main
        const reply = await relay(req,bytes,name+'/'+lab.step.name+'/'+index)
        const encoding = reply.headers['content-encoding']??'identity'
        const decode = {identity:b=>b,gzip:gunzipSync,br:brotliDecompressSync,deflate:inflateSync,zstd:zstdDecompressSync}
        const text = decode[encoding](reply.raw).toString()
        let body
        try { body = parse(text) } catch { body = text }
        if (poll) {
          lab.initial.delete(route)
          const query = {'links/unsynced':{guildId:id(2)},'support/tickets/unposted':{},'notifications/pending':{limit:'50'}}
          if (!drop && reply.status===200 && !r.body && JSON.stringify(r.query)===JSON.stringify(query[route])
              && JSON.stringify(body)===JSON.stringify(polls[route])) return {...reply,idle:true}
        }
        r.answer = {status:reply.status,body}
        lab.log(r,lane)
        return drop ? {drop:true} : reply
      }
      async function step(title,options={}) {
        assert(!records.some(s=>s.name===title),'Repeated step '+title)
        number = {main:0,...Object.fromEntries(Object.keys(polls).map(k=>[k,0]))}
        await run({name:title,quiet:130,...options})
        if (options.cut && !options.cut.used) throw Error('Connection did not break')
        const {lanes,ids,exit,web} = lab.step
        const after = await store.snapshot()
        const rows = delta(previous,after)
        previous = after
        const messages = arrange(clients.messages)
        clients.messages = {}
        if (messages['outside:error']) throw Error('Outside service failed')
        const record = {name:title,lanes,ids,web,exit,rows,messages}
        records.push(record)
        return record
      }
      const web = (title,who,route,body,opts={})=>step(title,{...opts,async act(lab,until){
        const req = request(name+'/'+title+'/0',who,route,body)
        const {status,json,text} = await clients.play(req)
        lab.step.web = {who,route,body,status,json,text}
        if (opts.signal) await until(()=>opts.cut.used)
        lab.touch()
      }})
      await step('ready',{start:true})
      await suite({step,web,lab,db:store.db,users})
      assert.equal(delta(previous,await store.snapshot()).length,0,'Late row')
      assert.deepEqual(clients.messages,{},'Late outside request')
      return records
    }
  },action)
  const file = dir+'/'+name+'.json.gz'
  const data = JSON.stringify(steps)
  if (action==='record') {
    writeFileSync(file,gzipSync(data))
    for (const s of steps) console.log(name,s.name,s.web?.status??'',
      Object.values(s.lanes).flat().filter(r=>r.service==='game').map(r=>r.answer?.status??'drop').join(','),
      s.rows.length,'rows',Object.keys(s.messages).length,'outside')
  } else {
    const differences = await compare(base,store.tables,parse(gunzipSync(readFileSync(file)).toString()),parse(data))
    for (const path of differences.slice(0,20)) console.error(name,path)
    if (differences.length) process.exitCode = 1
    console.log(name,steps.length,'steps',differences.length,'differences')
  }
}

async function main() {
  if (action==='test') return test()
  assert(['record','replay'].includes(action))
  assert(action!=='record' || (!native && !process.env.BOT_PROGRAM))
  assert(isLocalLab(process.env.DATABASE_URL) && process.env.REDIS_URL==='redis://127.0.0.1:6379/0'
    && host==='127.0.0.2' && process.env.REFERENCE_SERVICES==='1' && process.env.DISCORD_INTERNAL_API_KEY)
  mkdirSync(dir,{recursive:true})
  if (!names.length) names.push(...readdirSync('bot/pairs/cases').filter(f=>f.endsWith('.mjs')).map(f=>f.slice(0,-4)))
  const store = await database(process.env.DATABASE_URL)
  const redis = new Redis(process.env.REDIS_URL,{maxRetriesPerRequest:2})
  const stop = await startServices()
  try {
    for (const name of names) {
      assert(/^pair-[a-z]+$/.test(name))
      const suite = (await import('./pairs/cases/'+name+'.mjs')).default
      const users = await prepare(store,name)
      await redis.flushdb()
      const close = native ? null : await serve(name)
      try { await play(name,store,users,suite) }
      finally { await close?.() }
    }
  } finally {
    stop()
    redis.disconnect()
    await store.db.$disconnect()
  }
}

main().catch(error=>{
  console.error(error)
  process.exitCode = 2
})
