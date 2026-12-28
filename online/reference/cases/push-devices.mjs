import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'

export default async function ({ call, db, users }) {
  const phone = subscription('phone')
  const tablet = subscription('tablet')
  const status = async (name, who, expected) => {
    const result = await call(name, who, 'GET /notifications/status')
    assert.equal(result.subscribed, expected)
    assert.equal(result.vapidPublicKey, process.env.VAPID_PUBLIC_KEY)
  }
  const add = (name, who, body) => call(name, who, 'POST /notifications/subscribe', body, { expected: '200' })
  const remove = (name, who, { endpoint }) =>
    call(name, who, 'DELETE /notifications/unsubscribe', { endpoint, playerId: users.a.id }, { expected: '200' })
  const readPhone = () => db.pushSubscription.findFirstOrThrow({ where: { playerId: users.a.id, endpoint: phone.endpoint } })

  await status('empty', 'a', false)
  await add('phone', 'a', { ...phone, playerId: users.b.id, keys: { ...phone.keys, other: true } })
  const first = await readPhone()
  await status('one', 'a', true)
  await status('other-empty', 'b', false)
  await add('repeat', 'a', phone)
  await add('rotate', 'a', { ...phone, keys: tablet.keys })
  assert.deepEqual(await readPhone(), { ...first, ...tablet.keys })
  await add('tablet', 'a', tablet)
  await remove('other-delete', 'b', phone)
  await add('share', 'b', phone)
  await remove('own-delete', 'a', phone)
  await remove('absent', 'a', phone)
  await status('still-tablet', 'a', true)
  await remove('last-delete', 'a', tablet)
  await status('none-left', 'a', false)
  await status('still-shared', 'b', true)
  await remove('unshare', 'b', phone)
  await status('empty-again', 'b', false)
}
