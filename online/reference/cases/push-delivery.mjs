import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'
import { stateFixtures } from '../fixtures.mjs'

export default async function ({ users, db, call, answer }) {
  const { a, b, c } = users
  await stateFixtures(db).setZone(a, a.homeTownId)
  const add = (name, device, who = 'b') => call(name, who, 'POST /notifications/subscribe', device, { expected: '200' })
  const scout = (name, player) => call(name, 'a', 'POST /pvp/scout', { targetId: player.id }, { expected: '200' })
  const count = player => db.pushSubscription.count({ where: { playerId: player.id } })

  // Only 404 and 410 remove devices. Each result is independent of the others.
  const statuses = [200, 201, 204, 299, 300, 302, 400, 401, 403, 404, 410, 413, 429, 500, 503]
  for (const status of statuses) await add('device-' + status, subscription('device-' + status, status))
  const shared = subscription('device-404', 404)
  await add('other-player', shared, 'c')
  await add('disconnect', subscription('disconnect'))
  const query = subscription('query')
  // The browser name is the second path component. Preserve both path and query.
  query.endpoint += '/send?item=one%20two&part=2'
  await add('query', query)
  answer('push', 'POST /201/disconnect', {})
  answer('push', 'POST /200/device-200', { status: 200, text: 'not JSON' })
  answer('push', 'POST /201/device-201', { status: 201, body: {} })
  answer('push', 'POST /201/query/send?item=one%20two&part=2', { status: 202, text: 'accepted' })
  await scout('mixed', b)
  assert.equal(await count(b), statuses.length)
  assert.equal(await count(c), 1)
  await scout('survivors', b)
  assert.equal(await count(b), statuses.length)
  await call('other-still-subscribed', 'c', 'GET /notifications/status')
  await scout('last-dead', c)
  assert.equal(await count(c), 0)
  await call('other-empty', 'c', 'GET /notifications/status')
  await scout('no-device', c)
}
