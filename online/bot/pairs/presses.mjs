import assert from 'node:assert/strict'
import { id } from '../fixtures.mjs'

export const callbackPath = n=>'/api/v10/interactions/'+id(n)+'/interaction-'+n+'/callback'

// Split only the two contested presses. Never sort the events within a press.
export function presses(lanes,tokens,requests) {
  assert.deepEqual(Object.keys(lanes),['main'])
  assert.equal(requests.length,2)
  assert.notEqual(requests[0],requests[1])
  const result = {}
  for (const [i,n] of tokens.entries()) {
    const token = 'interaction-'+n
    const callback = callbackPath(n)
    const webhook = '/api/v10/webhooks/'+id(1)+'/'+token
    const events = lanes.main.filter(r=>r.service==='game' ? r.requestId===requests[i] :
      r.path===callback || r.path===webhook || r.path===webhook+'/messages/@original')
    assert.equal(events.length,3)
    const [start,game,finish] = events
    assert.equal(start.path,callback)
    assert.equal(game.requestId,requests[i])
    assert(game.path.endsWith('/resolve'))
    const winner = game.answer.status===200
    if (!winner) {
      assert.equal(game.answer.status,409)
      assert.equal(game.answer.body.error.requestId,requests[i])
    }
    assert.equal(finish.path,winner ? webhook+'/messages/@original' : webhook)
    // Only after binding the entire press, give the winner the recorded first slot.
    const slot = winner ? 0 : 1
    const key = 'interaction-'+tokens[slot]
    assert(!result[key])
    const requestId = requests[slot]
    const answer = winner ? game.answer : { ...game.answer, body:{ ...game.answer.body,
      error:{...game.answer.body.error,requestId} } }
    result[key] = [
      {...start,path:callbackPath(tokens[slot])},
      {...game,requestId,answer},
      {...finish,path:finish.path.replace(token,key)}
    ]
  }
  assert.equal(lanes.main.length,6)
  return result
}

// Hold the first response until the bot has submitted both resolves. Forward
// in order so the recorded request ID still seeds the simulated fight.
export function contest(dispatch,timeout=5000) {
  let first, arrive
  return async forward=>{
    if (first) {
      arrive()
      await first
      return forward()
    }
    let timer
    const second = new Promise((resolve,reject)=>{
      arrive = resolve
      timer = setTimeout(()=>reject(Error('Second resolve did not overlap')),timeout)
    })
    try {
      first = forward()
      dispatch()
      const [reply] = await Promise.all([first,second])
      return reply
    } finally { clearTimeout(timer) }
  }
}

export async function testPresses() {
  const serial = contest(()=>{},10)
  await assert.rejects(serial(async()=>1),/did not overlap/)
  let next
  const together = contest(()=>{ next = together(async()=>2) })
  assert.equal(await together(async()=>1),1)
  assert.equal(await next,2)
  const callback = n=>({service:'discord',path:callbackPath(n)})
  const hook = n=>'/api/v10/webhooks/'+id(1)+'/interaction-'+n
  const a = callback(1017), b = callback(9000)
  const win = {service:'game',path:'/d/resolve',requestId:'a',answer:{status:200}}
  const loss = {service:'game',path:'/d/resolve',requestId:'b',answer:{status:409,body:{error:{requestId:'b'}}}}
  const edit = {service:'discord',path:hook(1017)+'/messages/@original'}
  const follow = {service:'discord',path:hook(9000)}
  const split = main=>presses({main},[1017,9000],['a','b'])
  const expected = {'interaction-1017':[a,win,edit],'interaction-9000':[b,loss,follow]}
  assert.deepEqual(split([a,b,loss,follow,win,edit]),expected)
  const reversed = [a,b,{...win,requestId:'b'},{...loss,requestId:'a',answer:{status:409,body:{error:{requestId:'a'}}}},
    {...edit,path:hook(9000)+'/messages/@original'},{...follow,path:hook(1017)}]
  assert.deepEqual(split(reversed),expected)
  assert.throws(()=>split([a,b,win,edit,{...loss,answer:{status:409,body:{error:{requestId:'a'}}}},follow]))
  assert.deepEqual(split([b,a,win,loss,edit,follow]),expected)
  assert.throws(()=>split([a,b,edit,win,loss,follow]))
  assert.throws(()=>split([a,b,win,edit,{...win,requestId:'b'},follow]))
  assert.throws(()=>split([a,b,win,edit,loss,{...follow,path:hook(1017)}]))
  assert.throws(()=>split([a,b,win,edit,loss,follow,follow]))
}
