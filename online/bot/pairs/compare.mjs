import assert from 'node:assert/strict'
import { Comparator } from '../../reference/compare.mjs'
import { parse } from '../../reference/storage.mjs'
import { isDeepStrictEqual } from 'node:util'
import { id } from '../fixtures.mjs'
import { testPresses } from './presses.mjs'

// Name snowflakes at allocation. The same name must reach the game and the database.
// Keep each raw code as a response too so the server comparator binds its stored hash.
function normalize(steps) {
  const names = new Map()
  const codes = new Map()
  const replace = value=>value.replace(/\d{17,20}/g,k=>names.get(k)??k)
    .replace(/\b[A-Z0-9]{8}\b/g,k=>codes.get(k)??k)
  return steps.map(({name,lanes,ids,web,exit,rows,messages},i)=>{
    const counts = new Map()
    const allocated = ids.map(({value,kind})=>{
      assert(!names.has(value) && /^\d{17,20}$/.test(value))
      const key = replace(kind)
      counts.set(key,(counts.get(key)??0)+1)
      const label = '$'+i+'.'+key+'#'+counts.get(key)
      names.set(value,label)
      return label
    }).sort()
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

// Only the native recovery expectation ends with two reads of the unposted
// ticket. Ignore more copies of that exact read during the final inspection.
function repeatedPolls(expected,actual) {
  const retry = expected.at(-2), inspect = expected.at(-1)
  const reads = retry?.lanes.support
  if (retry?.name!=='another poll' || inspect.name!=='inspect triage' || reads?.length!==2 ||
      !isDeepStrictEqual(reads[0],reads[1])) return actual
  const result = actual.slice()
  for (const [index,lane,keep] of [[expected.length-2,'support',2],[expected.length-1,'main',0]]) {
    const step = actual[index]
    const events = step?.lanes[lane]
    if (!events) continue
    const poll = index===expected.length-2 ? events[0] : actual[index-1]?.lanes.support?.[0]
    if (poll?.service!=='game' || poll.method!=='GET' || poll.path!=='/api/v1/discord/support/tickets/unposted'
        || poll.answer?.status!==200 || poll.answer.body?.tickets?.length!==1) continue
    const filtered = events.filter((event,i)=>i<keep || !isDeepStrictEqual(event,poll))
    result[index] = {...step,lanes:{...step.lanes,[lane]:filtered}}
  }
  return result
}

export async function compare(base,tables,expected,actual) {
  actual = repeatedPolls(expected,actual)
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
  await testPresses()
  const tables = [{name:'links',keys:['id']}]
  const sample = [{name:'example',ids:[],lanes:{
    discord:[{body:{content:'hello'}}],game:[{answer:{status:201,body:{ok:true}}}]
  },rows:[{table:'links',before:null,after:{id:1,active:true}}],messages:{}}]
  const check = actual=>compare({},tables,sample,actual)
  assert.deepEqual(await check(sample),[])
  const poll = {service:'game',method:'GET',path:'/api/v1/discord/support/tickets/unposted',
    answer:{status:200,body:{tickets:[{publicId:'SUP-ABCD1234'}]}}}
  const pending = [{name:'another poll',ids:[],lanes:{support:[poll,poll]},rows:[],messages:{}},
    {name:'inspect triage',ids:[],lanes:{main:[]},rows:[],messages:{}}]
  const recovery = actual=>compare({},tables,pending,actual)
  assert.deepEqual(await recovery(pending),[])
  const extra = structuredClone(pending)
  extra[0].lanes.support.push(poll)
  extra[1].lanes.main.push(poll)
  assert.deepEqual(await recovery(extra),[])
  extra[1].lanes.main.push({...poll,answer:{status:503}})
  assert.deepEqual(await recovery(extra),['/inspect triage/responses/0/lanes/main/0'])
  const duplicate = structuredClone(pending)
  duplicate[0].lanes.support.push({service:'discord',method:'POST',path:'/api/v10/channels/'+id(5)+'/messages'})
  assert.deepEqual(await recovery(duplicate),['/another poll/responses/0/lanes/support/2'])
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
  for (const edit of [
    s=>{ delete s.lanes.game[0].answer },
    s=>{ s.lanes.game[0].answer.status = 409 },
    s=>{ s.web = {status:200} },
    s=>{ s.messages['outside:discord'] = [['POST /hook',{}]] }
  ]) {
    const actual = structuredClone(sample)
    edit(actual[0])
    assert((await check(actual)).length)
  }
  console.log('Detected missing answer, changed status, extra website answer and outside delivery')

  const linked = (id,message,code)=>[{
    name:'issue',ids:[{kind:'reply',value:message}],
    lanes:{main:[{path:'/api/v1/discord/link-codes',answer:{status:201,body:{code,expiresAt:'soon'}}},
      {path:'/messages/'+message,body:{content:'Code '+code}}]},
    rows:[{table:'links',before:null,after:{id,message}}],messages:{}
  },{
    name:'claim',ids:[],lanes:{main:[{path:'/links/'+id}]},rows:[],messages:{},web:{body:{code}}
  }]
  const left = linked('aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa','1500000000000010000','AAA11111')
  const right = linked('bbbbbbbb-bbbb-4bbb-bbbb-bbbbbbbbbbbb','1500000000000020000','BBB22222')
  assert.deepEqual(await compare({},tables,left,right),[])
  for (const edit of [
    s=>{ s[0].rows[0].after.message = '1500000000000020001' },
    s=>{ s[0].lanes.main[1].body.content = 'Code AAA11111' },
    s=>{ s[1].web.body.code = 'CCC33333' },
    s=>{ s[1].lanes.main[0].path = '/links/cccccccc-cccc-4ccc-accc-cccccccccccc' }
  ]) {
    const actual = structuredClone(right)
    edit(actual)
    assert((await compare({},tables,left,actual)).length)
  }
  console.log('Checked identifiers and codes across replies, requests and rows')
}
