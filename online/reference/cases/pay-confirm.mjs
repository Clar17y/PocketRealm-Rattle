// Check the owner before the product. A successful retrieval supplies the actual purchase keys.
import { create, retrieve, session } from './pay-checkout.mjs'

export default async function ({ call, refuse, users, db, answer, missing }) {
  const { a, b } = users
  const route = 'POST /premium/confirm'
  for (const [name, body] of [
    ['list', []], ['missing', {}], ['number', { sessionId: 7 }], ['empty', { sessionId: '' }], ['null', { sessionId: null }],
  ]) await refuse(400, 'VALIDATION_ERROR', name, 'a', route, body)

  const get = (name, change, expected = '409 STRIPE_SESSION_NOT_FULFILLABLE', who = 'a', sessionId = name) => {
    answer('stripe', retrieve(sessionId), { status: 200, body: session(a.id, sessionId, change) })
    return call(name, who, route, { sessionId, playerId: b.id }, { expected })
  }
  await get('no-metadata', { metadata: null }, '400 STRIPE_PLAYER_ID_MISSING')
  await get('empty-player', { metadata: { playerId: '' }, payment_status: 'unpaid' }, '400 STRIPE_PLAYER_ID_MISSING')
  await get('other-unpaid', { payment_status: 'unpaid' }, '409 PURCHASE_PLAYER_MISMATCH', 'b')
  await get('gone', { metadata: session(missing, 'gone').metadata }, '404 NOT_FOUND', 'gone')
  await get('unpaid', { payment_status: 'unpaid' })
  await get('no-payment-status', { payment_status: undefined })
  await get('no-product', { metadata: { playerId: a.id } })
  await get('other-product', { metadata: { playerId: a.id, productType: 'other' } })
  await get('less', { amount_total: 498 })
  await get('more', { amount_total: 500 })
  await get('string-price', { amount_total: '499' })
  await get('no-price', { amount_total: null })
  await get('other-currency', { currency: 'usd' })
  await get('no-currency', { currency: undefined })
  await get('bad-currency', { currency: 7 }, '500 INTERNAL_ERROR')
  await get('one-letter', { currency: 'GBP', payment_intent: { id: 'pi_expanded' } }, '200', 'a', 'x')
  await get('space', { id: 'cs_space', payment_intent: null }, '200', 'a', ' ')
  await get('escaped', { id: 'cs_returned', object: 'other', payment_intent: { id: 3 } }, '200', 'a', 'a/b ?#%+')
  await get('no-intent', { payment_intent: undefined }, '200')
  await get('no-id', { id: undefined }, '200')
  await call('history', 'a', 'GET /premium/purchases')

  const checkout = 'POST /premium/checkout'
  await db.account.update({ where: { id: b.accountId }, data: { email: '' } })
  for (const [name, body, expected] of [
    ['without-email', session(b.id, 'cs_no_email'), '200'],
    ['no-url', { id: 'cs_no_url' }, '502 STRIPE_CHECKOUT_URL_MISSING'],
    ['empty-url', { url: '' }, '502 STRIPE_CHECKOUT_URL_MISSING'],
    ['no-checkout-id', { url: 'https://checkout.example.invalid/' }, '200'],
  ]) {
    answer('stripe', create, { status: 200, body })
    await call(name, 'b', checkout, { playerId: a.id, amount: 1, email: 'other@example.invalid' }, { expected })
  }
}
