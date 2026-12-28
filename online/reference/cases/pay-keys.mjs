// The intent wins over the session. Both keys belong to characters.
import assert from 'node:assert/strict'
import { signed } from '../services.mjs'
import { event, retrieve, session, webhook } from './pay-checkout.mjs'

export default async function ({ db, users, call, answer, now }) {
  const { a, b } = users
  const mismatch = '409 PURCHASE_PLAYER_MISMATCH'
  const deliver = (name, data, expected = '200') =>
    call(name, null, webhook, undefined, { ...signed(event(name, data)), expected })
  const confirm = (name, who, data, expected = '200') => {
    answer('stripe', retrieve(name), { status: 200, body: data })
    return call(name, who, 'POST /premium/confirm', { sessionId: name }, { expected })
  }
  const first = session(a.id, 'cs_a')
  const second = session(b.id, 'cs_b')
  await deliver('first', first)
  await confirm('second', 'b', second)
  await confirm('same-intent', 'a', { ...first, id: 'cs_retry' })
  await deliver('same-session', { ...first, payment_intent: 'pi_retry' })
  await deliver('intent-owner', { ...first, id: second.id })
  await confirm('session-owner', 'a', { ...first, payment_intent: second.payment_intent }, mismatch)
  await deliver('other-intent', { ...second, id: 'cs_other', payment_intent: first.payment_intent }, mismatch)
  await confirm('other-session', 'b', { ...second, id: first.id, payment_intent: null }, mismatch)
  const absent = session(a.id, 'cs_null', { payment_intent: null })
  await deliver('session-alone', absent)
  await confirm('later-intent', 'a', { ...absent, payment_intent: 'pi_later' })
  await deliver('intent-still-free', session(a.id, 'cs_later', { payment_intent: 'pi_later' }))
  await deliver('session-still-free', session(a.id, 'cs_retry', { payment_intent: 'pi_retry' }))
  const before = await call('before-expiry', 'a', 'GET /premium/purchases')
  assert.equal(before.purchases.length, 4)

  await db.account.update({ where: { id: a.accountId },
    data: { isPremium: false, premiumExpiresAt: new Date(now.getTime() - 1) } })
  await db.playerAchievement.deleteMany({ where: { playerId: a.id, achievementId: 'support_pocketrealm_title' } })
  await confirm('expired-retry', 'a', first)
  await deliver('expired-redelivery', absent)
  assert.deepEqual(await call('unchanged', 'a', 'GET /premium/purchases'), before)

  const noKeys = { ...absent, id: undefined }
  await deliver('no-keys', noKeys)
  await deliver('no-keys-again', noKeys)
  await deliver('empty-keys', { ...absent, id: '', payment_intent: '' })
  await deliver('empty-keys-again', { ...absent, id: '', payment_intent: '' }, '500 INTERNAL_ERROR')
  const { purchases } = await call('all', 'a', 'GET /premium/purchases')
  assert.equal(purchases.length, 7)
  await call('admin-all', 'd', 'GET /admin/premium/purchases/' + a.id)
  await call('other', 'b', 'GET /premium/purchases')
}
