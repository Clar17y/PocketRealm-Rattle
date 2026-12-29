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
import { laneOf, pollQuery, polls, routeOf } from './game.mjs'
import { id } from './fixtures.mjs'
import { compare, test } from './pairs/compare.mjs'
import { run } from './runner.mjs'

const host = process.env.BOT_ADDRESS
const native = process.env.REFERENCE_NATIVE === '1'
const dir = 'bot/pairs/recordings'
const decode = {identity:b=>b,gzip:gunzipSync,br:brotliDecompressSync,deflate:inflateSync,zstd:zstdDecompressSync}

// Keep the original query, bytes and headers. The lab adds the request id and the address of the suite.
// One native server plays all suites, and it counts the requests of each address.
async function relay(req, bytes, added) {
  const headers = {...req.headers, ...added}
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

async function play(action,name,store,users,suite) {
  const clients = new Clients(original,users)
  deliverTo(clients)
  const base = await store.snapshot()
  const address = request(name,null,'GET /discord/link').headers['x-forwarded-for']
  const steps = await wire({
    host,env:{REDIS_URL:'redis://'+host+':6379',DISCORD_INTERNAL_API_KEY:process.env.DISCORD_INTERNAL_API_KEY,...suite.env},
    async play(lab,run) {
      let previous = base
      const records = []
      let number
      lab.forward = async (lab,r,req,bytes)=>{
        const route = routeOf(r.path)
        const poll = r.method==='GET' && Object.hasOwn(polls,route)
        const lane = laneOf(lab,route)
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
        const key = name+'/'+lab.step.name+'/'+index
        const requestId = request(key,null,'GET /discord/link').headers['x-request-id']
        const forward = ()=>relay(req,bytes,{'x-request-id':requestId,'x-forwarded-for':address})
        const reply = !poll && lab.current.onRequest ? await lab.current.onRequest(r,requestId,forward) : await forward()
        const encoding = reply.headers['content-encoding']??'identity'
        const text = decode[encoding](reply.raw).toString()
        let body
        try { body = parse(text) } catch { body = text }
        if (poll) {
          lab.initial.delete(route)
          if (!drop && reply.status===200 && !r.body && JSON.stringify(r.query)===JSON.stringify(pollQuery(route,id(2)))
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
    console.log(name,steps.length,'steps',differences.length,'differences')
    return differences.length>0
  }
}

await run(async (action,names)=>{
  if (action==='test') return test()
  assert(action!=='record' || (!native && !process.env.BOT_PROGRAM))
  assert(isLocalLab(process.env.DATABASE_URL) && process.env.REDIS_URL==='redis://127.0.0.1:6379/0'
    && host==='127.0.0.2' && process.env.REFERENCE_SERVICES==='1' && process.env.DISCORD_INTERNAL_API_KEY)
  mkdirSync(dir,{recursive:true})
  if (!names.length) names.push(...readdirSync('bot/pairs/cases').filter(f=>f.endsWith('.mjs')).map(f=>f.slice(0,-4)))
  const store = await database(process.env.DATABASE_URL)
  const redis = new Redis(process.env.REDIS_URL,{maxRetriesPerRequest:2})
  const stop = await startServices()
  let different = false
  try {
    for (const name of names) {
      assert(/^pair-[a-z]+$/.test(name))
      const suite = (await import('./pairs/cases/'+name+'.mjs')).default
      const users = await prepare(store,name)
      await redis.flushdb()
      const close = native ? null : await serve(name)
      try { if (await play(action,name,store,users,suite)) different = true }
      finally { await close?.() }
    }
  } finally {
    stop()
    redis.disconnect()
    await store.db.$disconnect()
  }
  return different
})
