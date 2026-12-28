import assert from 'node:assert/strict'
import { Comparator } from '../../reference/compare.mjs'
import { parse } from '../../reference/storage.mjs'

// Name snowflakes at allocation. The same name must reach the game and the database.
// Keep each raw code as a response too so the server comparator binds its stored hash.
function normalize(steps) {
  const names = new Map()
  const codes = new Map()
  const replace = value=>value.replace(/\d{17,20}/g,k=>names.get(k)??k)
    .replace(/\b[A-Z0-9]{8}\b/g,k=>codes.get(k)??k)
  return steps.map(({name,lanes,ids,web,exit,rows,messages},i)=>{
    const allocated = ids.map(({value,kind},j)=>{
      assert(!names.has(value) && /^\d{17,20}$/.test(value))
      const label = '$'+i+'.'+j
      names.set(value,label)
      return replace(kind)
    })
    const links = []
    for (const r of Object.values(lanes).flat()) {
      const body = r.answer?.body
      if (r.path==='/api/v1/discord/link-codes' && body?.expiresAt && /^[A-Z0-9]{8}$/.test(body.code)) {
        assert(!codes.has(body.code))
        codes.set(body.code,'$code'+codes.size)
        links.push({json:body})
      }
    }
    const result = parse(JSON.stringify({responses:[{name,lanes,allocated,web,exit}],rows,messages},
      (_,v)=>typeof v==='string' ? replace(v) : v))
    result.responses.push(...links)
    return result
  })
}

export async function compare(base,tables,expected,actual) {
  const comparator = new Comparator(base,tables)
  const left = normalize(expected), right = normalize(actual)
  const paths = []
  if (left.length!==right.length) paths.push('/steps/length')
  for (let i=0;i<Math.min(left.length,right.length);i++) {
    const step = {...left[i],name:expected[i].name,requests:[]}
    for (const diff of await comparator.compare(step,right[i])) paths.push(diff.path)
  }
  return paths
}

export async function test() {
  const tables = [{name:'links',keys:['id']}]
  const sample = [{name:'example',ids:[],lanes:{
    discord:[{body:{content:'hello'}}],game:[{answer:{status:201,body:{ok:true}}}]
  },rows:[{table:'links',before:null,after:{id:1,active:true}}],messages:{}}]
  const check = actual=>compare({},tables,sample,actual)
  assert.deepEqual(await check(sample),[])
  for (const key of ['discord','game','rows']) {
    for (const change of ['missing','doubled','changed']) {
      const actual = structuredClone(sample)
      const list = actual[0].lanes[key]??actual[0].rows
      if (change==='missing') list.pop()
      else if (change==='doubled') list.push(structuredClone(list[0]))
      else if (key==='discord') list[0].body.content = 'bye'
      else if (key==='game') list[0].answer.body.ok = false
      else list[0].after.active = false
      assert((await check(actual)).length)
      console.log('Detected',change,key)
    }
  }
}
