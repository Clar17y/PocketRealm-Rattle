// Two deliveries can meet at the same account. Keep both replies and the combined writes.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { signed } from '../services.mjs'
import { create, event, retrieve, session, webhook } from './pay-checkout.mjs'

// race maps tuples to requests. Apply the same raw body and header options as call before the batch starts.
export function batch(...tuples) {
  return {
    map(build) {
      return tuples.map((tuple, i) => {
        const req = build(tuple, i)
        const { headers, raw } = tuple[4] ?? {}
        if (headers) Object.assign(req.headers, headers)
        if (raw !== undefined) req.raw = raw
        return req
      })
    },
  }
}

export default async function ({ call, race, db, users, answer, now }) {
  const { a, b, c } = users
  const checkout = ['a', 'POST /premium/checkout', {}]
  const status = ['a', 'GET /premium/status']
  const list = ['a', 'GET /premium/purchases']
  const history = ['d', 'GET /admin/premium/purchases/' + a.id]
  const confirm = (who, data, delay) => {
    answer('stripe', retrieve(data.id), { status: 200, body: data })
    return [who, 'POST /premium/confirm', { sessionId: data.id }, delay]
  }
  const send = (data, delay) => [null, webhook, undefined, delay, signed(event('evt_' + data.id, data))]
  const grant = (id, delay) => ['d', 'POST /admin/premium/grant', { playerId: id, days: 1 }, delay]
  const twice = async (name, requests) => {
    const [left, right] = await race(name, requests)
    assert.ok(left && !left.error)
    assert.deepEqual(left, right)
  }
  const first = session(a.id, 'cs_first')
  const second = session(a.id, 'cs_second')
  for (let i = 0; i < 2; i++) answer('stripe', create, { status: 200, body: first })
  await twice('checkouts', [checkout, checkout])
  await twice('confirmations', [confirm('a', first), confirm('a', first)])
  await twice('webhooks', batch(send(second), send(second)))
  await race('redeliveries', batch(confirm('a', second), send(second)))
  await twice('statuses', [status, status])
  await twice('purchases', [list, list])
  await twice('histories', [history, history])
  await twice('views', [list, history])
  await race('independent-grants', [grant(b.id), grant(c.id)])
  await race('existing-owner', batch(send(first), send({ ...first, metadata: { ...first.metadata, playerId: b.id } })),
    '409 PURCHASE_PLAYER_MISMATCH')

  // Stagger deliveries when the order decides the retained metadata or the interval in the answer.
  const third = session(a.id, 'cs_third')
  const fourth = session(a.id, 'cs_fourth')
  await race('webhook-first', batch(send(third), confirm('a', third, 300)))
  await race('confirm-first', batch(confirm('a', fourth), send(fourth, 300)))
  await race('same-grant', [grant(a.id), grant(a.id, 300)])
  await race('paid-and-admin', batch(send(session(a.id, 'cs_fifth')), grant(a.id, 300)))
  const sibling = await db.player.create({ data: { accountId: a.accountId, username: 'Sibling' } })
  await race('shared-clock', batch(send(session(sibling.id, 'cs_sibling')), send(session(a.id, 'cs_sixth'), 300)))
  const rival = session(b.id, 'cs_rival', { payment_intent: 'pi_cs_sixth' })
  await race('other-account', batch(confirm('b', rival), send(session(a.id, 'cs_sixth'))), '409 PURCHASE_PLAYER_MISMATCH')
  const { premium } = await call('combined', ...status)
  assert.equal(premium.premiumExpiresAt, new Date(now.getTime() + 213 * 86400000).toISOString())
  assert.equal((await call('own', ...list)).purchases.length, 9)
  await call('sibling', 'd', 'GET /admin/premium/purchases/' + sibling.id)
  await call('other', 'b', 'GET /premium/purchases')

  // Start both calls together. The first retrieval needs a retry while the webhook records the intent.
  const fresh = session(b.id, 'cs_fresh')
  const competing = session(a.id, 'cs_competing', { payment_intent: fresh.payment_intent })
  answer('stripe', retrieve(competing.id), { status: 409, body: { error: { type: 'api_error', message: 'Busy' } } })
  await race('new-owner', batch(confirm('a', competing), send(fresh)), '409 PURCHASE_PLAYER_MISMATCH')
  await call('winner', 'b', 'GET /premium/purchases')
  await call('loser', ...status)

  // A failed audit rolls back only its own grant, regardless of which writer takes the account lock first.
  await race('one-audit-fails', [grant(b.id), ['retired', 'POST /admin/premium/grant', { playerId: b.id, days: 2 }]],
    '500 INTERNAL_ERROR')
  await call('after-rollback', 'b', 'GET /premium/status')

  // A verification trial has no purchase row. Both extensions use the account expiry.
  const token = 'offline-trial'
  await db.account.update({ where: { id: c.accountId }, data: { emailVerified: false } })
  await db.emailVerificationToken.create({ data: {
    accountId: c.accountId, tokenHash: createHash('sha256').update(token).digest('hex'), expiresAt: now,
  } })
  await race('trial-and-paid', batch([null, 'POST /auth/verify-email', { token }], send(session(c.id, 'cs_trial'), 300)))
  const trial = await call('trial-status', 'c', 'GET /premium/status')
  assert.equal(trial.premium.premiumExpiresAt, new Date(now.getTime() + 34 * 86400000).toISOString())
  await call('trial-history', 'c', 'GET /premium/purchases')
}
