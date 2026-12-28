// The six signed-in routes share the ordinary IP limit. The webhook uses its own even when the first is full.
import assert from 'node:assert/strict'
import { signed } from '../services.mjs'
import { event, session, webhook } from './pay-checkout.mjs'
import { batch } from './pay-races.mjs'

export default async function ({ call, refuse, race, users }) {
  const ip = '192.0.2.75'
  const checkout = 'POST /premium/checkout'
  const confirm = 'POST /premium/confirm'
  const status = 'GET /premium/status'
  const purchases = 'GET /premium/purchases'
  const grant = 'POST /admin/premium/grant'
  const list = 'GET /admin/premium/purchases/' + users.a.id
  const routes = [checkout, confirm, status, purchases, grant, list]
  const unsigned = (n, delay) => [null, routes[n % routes.length], undefined, delay, { headers: { 'x-forwarded-for': ip } }]
  // Keep the four remaining counts in order within each batch.
  for (let i = 0; i < 116; i += 4) {
    const replies = await race('calls-' + (i + 1) + '-' + (i + 4),
      batch(...[0, 1, 2, 3].map(offset => unsigned(i + offset, offset * 200))))
    for (const reply of replies) assert.equal(reply.error.code, 'UNAUTHORIZED')
  }
  await call('read', 'a', status, undefined, { ip, expected: '200' })
  await refuse(400, 'VALIDATION_ERROR', 'body-limit', 'a', confirm, {}, { ip, raw: '{}'.padEnd(102400) })
  await refuse(500, 'INTERNAL_ERROR', 'too-large', null, checkout, {}, { ip, raw: '{}'.padEnd(102401) })
  await call('last', 'd', list, undefined, { ip, expected: '200' })
  await call('over', 'a', purchases, undefined, { ip, expected: '429' })
  await call('before-json', null, grant, {}, { ip, raw: '{', expected: '429' })
  await call('webhook', null, webhook, undefined, {
    ...signed(event('evt_global', session(users.a.id, 'cs_global'))), ip, expected: '200',
  })
  await call('other-address', 'a', status, undefined, { ip: '192.0.2.76', expected: '200' })
}
