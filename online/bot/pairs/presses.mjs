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
    assert.equal(game.answer.status,i===0 ? 200 : 409)
    if (i===1) assert.equal(game.answer.body.error.requestId,requests[i])
    assert.equal(finish.path,i===0 ? webhook+'/messages/@original' : webhook)
    result[token] = events
  }
  assert.equal(lanes.main.length,6)
  return result
}

export function testPresses() {
  const callback = n=>({service:'discord',path:callbackPath(n)})
  const hook = n=>'/api/v10/webhooks/'+id(1)+'/interaction-'+n
  const a = callback(1017), b = callback(9000)
  const win = {service:'game',path:'/d/resolve',requestId:'a',answer:{status:200}}
  const loss = {service:'game',path:'/d/resolve',requestId:'b',answer:{status:409,body:{error:{requestId:'b'}}}}
  const edit = {service:'discord',path:hook(1017)+'/messages/@original'}
  const follow = {service:'discord',path:hook(9000)}
  const split = main=>presses({main},[1017,9000],['a','b'])
  const expected = split([a,b,loss,follow,win,edit])
  assert.deepEqual(split([b,a,win,loss,edit,follow]),expected)
  assert.throws(()=>split([a,b,edit,win,loss,follow]))
  assert.throws(()=>split([a,b,win,edit,{...win,requestId:'b'},follow]))
  assert.throws(()=>split([a,b,win,edit,loss,{...follow,path:hook(1017)}]))
  assert.throws(()=>split([a,b,win,edit,loss,follow,follow]))
}
