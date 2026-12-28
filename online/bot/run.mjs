import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from 'node:fs'
import { createInterface } from 'node:readline'
import { isDeepStrictEqual } from 'node:util'
import { gzipSync, gunzipSync } from 'node:zlib'
import { difference, test } from './compare.mjs'
import { wire } from './wire.mjs'

const [action,...names] = process.argv.slice(2)
if (action==='test') {
  test()
  process.exit(0)
}
if (!['record','replay'].includes(action)) throw Error('Expected record, replay or test')
const dir = 'bot/recordings'
mkdirSync(dir,{recursive:true})
// Another program keeps its claims in memory, so nothing can fail there.
const own = name=>process.env.BOT_PROGRAM && name.startsWith('redis-')
if (!names.length) names.push(...readdirSync('bot/cases').filter(f=>f.endsWith('.mjs')).map(f=>f.slice(0,-4)).filter(n=>!own(n)))

async function pure(suite) {
  const steps = []
  async function call(path,name,...args) {
    const mod = await import('../apps/discord-bot/dist/'+path+'.js')
    const step = {path,name,args}
    steps.push(step)
    const fn = mod[name]
    if (fn === undefined) throw Error(path+'.'+name)
    try {
      const value = typeof fn === 'function' ? await fn(...args) : fn
      step.value = JSON.parse(JSON.stringify(value,(_,v)=>v instanceof Map ? [...v] : v))
    } catch (e) {
      step.error = {name:e.name, message:e.message}
    }
    return step
  }
  await suite(call)
  return steps
}

// Another program gets the recorded calls as lines {path, name, args} and answers each with {value} or {error: true}.
// Whether a call fails has to agree, the words of the error don't.
async function answers(name,steps) {
  const child = spawn(process.env.BOT_PROGRAM,['pure'],{env:{},stdio:['pipe','pipe','inherit']})
  child.stdin.on('error',()=>{})
  const ended = once(child,'exit')
  const lines = createInterface({input:child.stdout})[Symbol.asyncIterator]()
  let wrong = 0
  for (const {path,name:call,args,...expected} of steps) {
    child.stdin.write(JSON.stringify({path,name:call,args})+'\n')
    const {value,done} = await lines.next()
    if (done) throw Error(name+': the program ended at '+path+'.'+call)
    const answer = JSON.parse(value)
    if (expected.error ? answer.error : !answer.error && isDeepStrictEqual(answer.value,expected.value)) continue
    process.exitCode = 1
    if (++wrong <= 20) console.log(JSON.stringify({suite:name,call:path+'.'+call,args,
      expected:expected.error?{error:true}:expected.value,actual:answer}))
  }
  child.stdin.end()
  const [code] = await ended
  if (code !== 0) throw Error(name+': the program ended with '+code)
  console.log(name,steps.length,'calls',wrong,'different')
}

for (const name of names) {
  if (!/^[a-z-]+$/.test(name)) throw Error('Invalid suite name')
  if (own(name)) throw Error('Only the original has Redis: '+name)
  const file = dir+'/'+name+'.json.gz'
  if (process.env.BOT_PROGRAM && name.startsWith('pure-')) {
    if (action === 'record') throw Error('Only the original can be recorded')
    await answers(name,JSON.parse(gunzipSync(readFileSync(file))))
    continue
  }
  const suite = (await import('./cases/'+name+'.mjs')).default
  const steps = name.startsWith('pure-') ? await pure(suite) : await wire(suite,action)
  const json = JSON.stringify(steps)
  if (action === 'record') writeFileSync(file,gzipSync(json))
  else {
    const expected = JSON.parse(gunzipSync(readFileSync(file)))
    const last = process.env.BOT_PROGRAM && suite.find(s=>s.ends)
    if (last) {
      expected.length = expected.findIndex(step=>step.name===last.name)+1
      expected.at(-1).exit = last.ends
    }
    const diff = difference(expected,JSON.parse(json))
    if (diff) {
      console.error(name,diff)
      process.exitCode = 1
    }
  }
  console.log(name,steps.length,'steps', steps.filter(s=>s.error).length,'exceptions')
}
