// Delivery only needs a signature. Most unrelated or incomplete events still get a receipt.
import assert from 'node:assert/strict'
import { signed } from '../services.mjs'
import { event, productType, session, webhook } from './pay-checkout.mjs'

export default async function ({ call, missing, users }) {
  const playerId = users.a.id
  const paid = session(playerId, 'cs_paid')
  const deliver = async (name, data, expected = '200') => {
    const reply = await call(name, null, webhook, undefined, { ...signed(data), expected })
    if (expected === '200') assert.deepEqual(reply, { received: true })
  }
  for (const type of [
    'charge.refunded', 'charge.dispute.created', 'checkout.session.expired', 'checkout.session.async_payment_failed',
  ]) await deliver(type, event('evt_ignored', paid, type))
  for (const [name, object] of [
    ['missing-object', undefined], ['null-object', null], ['text-object', 'session'],
    ['missing-tag', { ...paid, object: undefined }], ['wrong-tag', { ...paid, object: 'payment_intent' }],
  ]) await deliver(name, event('evt_ignored', object))
  await deliver('missing-data', { type: 'other' }, '500 INTERNAL_ERROR')
  for (const [name, change] of [
    ['pending', { payment_status: 'unpaid' }], ['missing-status', { payment_status: undefined }],
    ['missing-metadata', { metadata: null }], ['missing-product', { metadata: { playerId } }],
    ['wrong-product', { metadata: { productType: 'other' } }],
    ['less', { amount_total: 498 }], ['more', { amount_total: 500 }], ['string-price', { amount_total: '499' }],
    ['missing-price', { amount_total: undefined }], ['other-currency', { currency: 'usd' }], ['no-currency', { currency: null }],
  ]) await deliver(name, event('evt_ignored', { ...paid, ...change }))
  await deliver('bad-currency', event('evt_bad', { ...paid, currency: 7 }), '500 INTERNAL_ERROR')
  for (const [name, metadata] of [['missing-player', { productType }], ['empty-player', { playerId: '', productType }]])
    await deliver(name, event('evt_bad', { ...paid, metadata }), '400 STRIPE_PLAYER_ID_MISSING')
  await deliver('gone', event('evt_gone', session(missing, 'cs_gone')), '404 NOT_FOUND')
  await call('still-empty', 'a', 'GET /premium/purchases')

  await deliver('old-event', { ...event('evt_old', { ...paid, currency: 'GbP', status: 'expired' }), created: 1, livemode: false })
  await deliver('refund', event('evt_refund', paid, 'charge.refunded'))
  await deliver('different-event', event('evt_retry', paid))
  await deliver('same-event-id', { ...event('evt_old', session(playerId, 'cs_new', { payment_intent: { id: 8 } })), livemode: true })
  await deliver('no-event-id', event(undefined, session(playerId, 'cs_late', { payment_intent: {} }),
    'checkout.session.async_payment_succeeded'))
  await call('history', 'a', 'GET /premium/purchases')
}
