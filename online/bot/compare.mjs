import {isDeepStrictEqual} from 'node:util'
import assert from 'node:assert/strict'

// Keep order within a lane. Bind returned IDs by kind and occurrence,
// even if the two servers happened to allocate them in a different order.
function canonical(steps) {
  const names = new Map()
  const counts = new Map()
  const replace = text=>text.replace(/\d{17,20}/g,key=>names.get(key)??key)
  return steps.map(step=>{
    if (!step.lanes) return step
    const ids = step.ids.map(({kind,value})=>{
      const key = replace(kind)
      counts.set(key,(counts.get(key)??0)+1)
      assert(!names.has(value),'Reused ID')
      const label = '$'+key+'#'+counts.get(key)
      names.set(value,label)
      return label
    })
    // Idle reads are recorded for timing diagnostics. Explicit poll steps
    // and all writes, including replies to those reads, remain ordered.
    const lanes = JSON.parse(JSON.stringify(step.lanes,(_,v)=>typeof v==='string'?replace(v):v))
    return {name:step.name,exit:step.exit,lanes,ids:ids.sort()}
  })
}

export function difference(expected,actual) {
  const left = canonical(expected)
  const right = canonical(actual)
  for (let i=0;i<Math.max(left.length,right.length);i++) {
    if (isDeepStrictEqual(left[i],right[i])) continue
    return 'step '+(i+1)+' '+(left[i]?.name??right[i].name)+' differs at '+location(left[i],right[i])
  }
  return null
}

function location(a,b) {
  if (a && b && typeof a==='object' && typeof b==='object') {
    for (const key of new Set([...Object.keys(a),...Object.keys(b)])) {
      if (!isDeepStrictEqual(a[key],b[key])) return key+'.'+location(a[key],b[key])
    }
  }
  return 'value'
}

export function test() {
  const expected = [{name:'reply',ids:[],lanes:{main:[
    {method:'POST',path:'/callback',body:{type:5}},
    {method:'PATCH',path:'/message',body:{content:'answer'}}
  ]}}]
  for (const [name,edit] of Object.entries({
    missing:a=>a.pop(),doubled:a=>a.push(a[1]),changed:a=>{a[1].body.content='different'},reordered:a=>a.reverse()
  })) {
    const actual = structuredClone(expected)
    edit(actual[0].lanes.main)
    assert(difference(expected,actual))
    console.log('Detected',name,'request')
  }
  const jobs = (a,b)=>[{name:'jobs',ids:[{kind:'a',value:a},{kind:'b',value:b}],
    lanes:{links:[{body:{id:a}}],support:[{path:'/messages/'+b}]}}]
  const x = '1500000000000000001', y = '1500000000000000002'
  const reversed = jobs(y,x)
  reversed[0].ids.reverse()
  reversed[0].lanes = Object.fromEntries(Object.entries(reversed[0].lanes).reverse())
  assert.equal(difference(jobs(x,y),reversed),null)
  reversed[0].lanes.links[0].body.id = x
  assert(difference(jobs(x,y),reversed))
  console.log('Checked parallel jobs and ID binding')
}
