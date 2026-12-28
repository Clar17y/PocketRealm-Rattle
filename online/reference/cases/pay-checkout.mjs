// Buying Champion days. A stand-in answers for the payment service.
import { signed } from '../services.mjs'

export default async function ({ call, refuse, answer, users }) {
  const session = (id, change = {}) => ({
    id, object: 'checkout.session', url: 'https://checkout.stripe.com/c/pay/' + id, payment_status: 'paid',
    amount_total: 499, currency: 'gbp', payment_intent: 'pi_' + id,
    metadata: { playerId: users.a.id, productType: 'support_pocketrealm' }, ...change,
  })
  const confirm = (name, who, id, change, expected = '200') => {
    answer('stripe', 'GET /v1/checkout/sessions/' + id, { status: 200, body: session(id, change) })
    return call(name, who, 'POST /premium/confirm', { sessionId: id }, { expected })
  }
  answer('stripe', 'POST /v1/checkout/sessions', { status: 200, body: session('cs_1', { payment_status: 'unpaid' }) })
  await call('checkout', 'a', 'POST /premium/checkout', undefined, { expected: '200' })
  await confirm('unpaid', 'a', 'cs_1', { payment_status: 'unpaid' }, '409 STRIPE_SESSION_NOT_FULFILLABLE')
  await confirm('confirm', 'a', 'cs_1')
  await confirm('confirm-again', 'a', 'cs_1')
  await confirm('of-another-player', 'b', 'cs_1', {}, '409 PURCHASE_PLAYER_MISMATCH')
  const event = { id: 'evt_1', object: 'event', type: 'checkout.session.completed', data: { object: session('cs_2') } }
  await call('webhook', null, 'POST /premium/webhook/stripe', undefined, { ...signed(event), expected: '200' })
  await refuse(400, 'STRIPE_SIGNATURE_MISSING', 'webhook-unsigned', null, 'POST /premium/webhook/stripe', event)
  await call('purchases', 'a', 'GET /premium/purchases')
}
