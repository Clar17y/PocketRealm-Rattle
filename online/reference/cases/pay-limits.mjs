// The webhook counter belongs to one address. Ordinary reads have their own counter.
import assert from 'node:assert/strict'
import { signed } from '../services.mjs'
import { event, session, webhook } from './pay-checkout.mjs'
import { batch } from './pay-races.mjs'

export default async function ({ call, refuse, users, race }) {
  const ip = '192.0.2.73'
  const status = name => call(name, 'a', 'GET /premium/status', undefined, { ip, expected: '200' })
  const data = signed(event('evt_limit', session(users.a.id, 'cs_limit')))
  await status('before')
  // Stagger each pair so the two remaining counts appear in order.
  const attempt = delay => [null, webhook, {}, delay, { headers: { 'x-forwarded-for': ip } }]
  for (let i = 1; i < 59; i += 2) {
    const replies = await race('attempts-' + i + '-' + (i + 1), batch(attempt(0), attempt(200)))
    for (const reply of replies) assert.equal(reply.error.code, 'STRIPE_SIGNATURE_MISSING')
  }
  await refuse(400, 'STRIPE_SIGNATURE_MISSING', 'attempt-59', null, webhook, {}, { ip })
  await call('last', null, webhook, undefined, { ...data, ip, expected: '200' })
  const limited = await call('over', null, webhook, undefined, { ...data, ip, expected: '429' })
  assert.equal(limited.code, 'RATE_LIMITED')
  await call('before-signature', null, webhook, {}, { ip, expected: '429' })
  await call('other-address', null, webhook, undefined, { ...data, ip: '192.0.2.74', expected: '200' })
  await status('after')
}
