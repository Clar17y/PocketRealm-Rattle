import { readFileSync, writeFileSync, mkdirSync, readdirSync } from 'node:fs'
import { gzipSync, gunzipSync } from 'node:zlib'
import { isDeepStrictEqual } from 'node:util'

const [action,...names] = process.argv.slice(2)
const dir = 'bot/recordings'
mkdirSync(dir,{recursive:true})
if (!names.length) names.push(...readdirSync('bot/cases').filter(f=>f.endsWith('.mjs')).map(f=>f.slice(0,-4)))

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

for (const name of names) {
  if (!/^[a-z-]+$/.test(name)) throw Error('Invalid suite name')
  const file = dir+'/'+name+'.json.gz'
  const suite = (await import('./cases/'+name+'.mjs')).default
  const steps = await pure(suite)
  const json = JSON.stringify(steps)
  if (action === 'record') writeFileSync(file,gzipSync(json))
  else if (!isDeepStrictEqual(JSON.parse(json),JSON.parse(gunzipSync(readFileSync(file))))) {
    console.error(name,'differs')
    process.exitCode = 1
  }
  console.log(name,steps.length,'steps', steps.filter(s=>s.error).length,'exceptions')
}
