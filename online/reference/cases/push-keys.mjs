import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'
import { stateFixtures } from '../fixtures.mjs'

export default async function ({ users, db, call, answer }) {
  const { a, b } = users
  await stateFixtures(db).setZone(a, a.homeTownId)
  const scout = name => call(name, 'a', 'POST /pvp/scout', { targetId: b.id }, { expected: '200' })
  const add = (name, device) => call(name, 'b', 'POST /notifications/subscribe', device, { expected: '200' })
  const bad = {
    short: { p256dh: 'x' }, long: { p256dh: 'a'.repeat(88) }, point: { p256dh: 'A'.repeat(87) },
    auth: { auth: 'x' }, fifteen: { auth: 'A'.repeat(20) },
  }
  for (const [name, fields] of Object.entries(bad)) {
    const device = subscription(name)
    await add(name, { ...device, keys: { ...device.keys, ...fields } })
  }
  await scout('invalid-only')
  const count = () => db.pushSubscription.count({ where: { playerId: b.id } })
  assert.equal(await count(), 5)
  const valid = subscription('valid')
  await add('valid', valid)
  answer('push', 'POST /201/valid', { status: 201 })
  await scout('one-good')
  assert.equal(await count(), 6)
  await add('replace', subscription('short'))
  answer('push', 'POST /201/short', { status: 410 })
  await scout('fixed-then-gone')
  assert.equal(await count(), 5)
  await scout('still-valid')
  // The wire library accepts padded subscription keys. Fragments stay local.
  const padded = subscription('padded')
  await add('padded', {
    endpoint: padded.endpoint.replace('.invalid/', '.invalid:443/') + '#link',
    keys: { p256dh: padded.keys.p256dh + '=', auth: padded.keys.auth + '==' },
  })
  answer('push', 'POST /201/padded', { status: 201 })
  await scout('padded-send')
}
