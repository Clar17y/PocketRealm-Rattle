// Buying Champion days. A stand-in answers for the payment service.
import assert from 'node:assert/strict'
import { signed } from '../services.mjs'

export const create = 'POST /v1/checkout/sessions'
export const retrieve = id => 'GET /v1/checkout/sessions/' + encodeURIComponent(id)
export const webhook = 'POST /premium/webhook/stripe'
export const productType = 'support_pocketrealm'

export function session(playerId, id, change = {}) {
  return {
    id, object: 'checkout.session', url: 'https://checkout.stripe.com/c/pay/' + id, payment_status: 'paid',
    amount_total: 499, currency: 'gbp', payment_intent: 'pi_' + id,
    metadata: { playerId, productType }, ...change,
  }
}

export function event(id, object, type = 'checkout.session.completed') {
  return { id, object: 'event', type, data: { object } }
}

export const deliverer = call => (name, data, expected = '200') =>
  call(name, null, webhook, undefined, { ...signed(event(name, data)), expected })

export default async function ({ call, refuse, answer, users, now }) {
  const playerId = users.a.id
  const history = 'GET /admin/premium/purchases/' + playerId
  const confirm = (name, who, body, expected = '200') => {
    answer('stripe', retrieve(body.id), { status: 200, body })
    return call(name, who, 'POST /premium/confirm', { sessionId: body.id }, { expected })
  }
  const deliver = (name, data) => call(name, null, webhook, undefined, { ...signed(data), expected: '200' })
  const first = session(playerId, 'cs_1')
  const open = { ...first, payment_status: 'unpaid' }
  await call('before', 'a', 'GET /premium/status')
  await call('empty', 'd', history)
  answer('stripe', create, { status: 200, body: open })
  await call('checkout', 'a', 'POST /premium/checkout', {}, { expected: '200' })
  await confirm('unpaid', 'a', open, '409 STRIPE_SESSION_NOT_FULFILLABLE')
  const paid = await confirm('confirm', 'a', first)
  assert.deepEqual(await confirm('confirm-again', 'a', first), paid)
  await confirm('of-another-player', 'b', first, '409 PURCHASE_PLAYER_MISMATCH')
  await deliver('after-confirm', event('evt_first', first))

  const second = session(playerId, 'cs_2', { payment_intent: { id: 'pi_second' } })
  const completed = event('evt_1', second)
  await deliver('webhook', completed)
  await deliver('webhook-again', completed)
  await confirm('after-webhook', 'a', second)
  await refuse(400, 'STRIPE_SIGNATURE_MISSING', 'webhook-unsigned', null, webhook, completed)

  const third = session(playerId, 'cs_3', { payment_intent: null })
  await deliver('waiting', event('evt_2', { ...third, payment_status: 'unpaid' }))
  await deliver('settled', event('evt_3', third, 'checkout.session.async_payment_succeeded'))
  const grant = { playerId, days: 2, reason: '  Tournament  ' }
  await call('grant', 'd', 'POST /admin/premium/grant', grant, { expected: '200' })
  await call('grant-again', 'd', 'POST /admin/premium/grant', grant, { expected: '200' })
  const { premium } = await call('status', 'a', 'GET /premium/status')
  assert.equal(premium.premiumExpiresAt, new Date(now.getTime() + 94 * 86400000).toISOString())
  const own = await call('purchases', 'a', 'GET /premium/purchases')
  assert.equal(own.purchases.length, 5)
  assert.deepEqual(await call('admin-purchases', 'd', history), own)
  await call('other-purchases', 'b', 'GET /premium/purchases')
}
