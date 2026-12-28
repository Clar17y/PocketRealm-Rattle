import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'

export default async function ({ call, refuse, users, db }) {
  const add = 'POST /notifications/subscribe'
  const remove = 'DELETE /notifications/unsubscribe'
  const { endpoint } = subscription('limits')
  const key = 'a'.repeat(255)
  for (const [name, url] of [['insecure', 'http://push.example.invalid/device'], ['other-scheme', 'urn:test:device']]) {
    await call(name, 'a', add, { endpoint: url, keys: { p256dh: 'x', auth: ' ' } }, { expected: '200' })
    await call('remove-' + name, 'a', remove, { endpoint: url }, { expected: '200' })
  }
  const keys = { p256dh: key, auth: key }
  await call('maximum', 'a', add, { endpoint, keys }, { expected: '200' })
  for (const field of ['p256dh', 'auth']) {
    const tooLong = { ...keys, [field]: key + 'x' }
    await refuse(500, 'INTERNAL_ERROR', 'insert-' + field, 'b', add, { endpoint, keys: tooLong })
    await refuse(500, 'INTERNAL_ERROR', 'update-' + field, 'a', add, { endpoint, keys: tooLong })
  }
  await call('empty', 'b', 'GET /notifications/status')
  await call('preserved', 'a', 'GET /notifications/status')
  const endpointLong = endpoint + 'x'.repeat(256)
  await call('long-url', 'a', add, { endpoint: endpointLong, keys }, { expected: '200' })
  await db.player.delete({ where: { id: users.a.id } })
  assert.equal(await db.pushSubscription.count({ where: { playerId: users.a.id } }), 0)
  await call('cascade', 'a', 'GET /notifications/status', undefined, { expected: '200' })
}
