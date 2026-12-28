// The clock belongs to the account. Purchases and titles belong to individual characters.
import assert from 'node:assert/strict'
import { signed } from '../services.mjs'
import { create, event, retrieve, session, webhook } from './pay-checkout.mjs'

export default async function ({ call, db, users, now, missing, answer }) {
  const { a, d } = users
  // The lab actor "unavailable" already has this season ID in its sign-in.
  await db.season.create({ data: {
    id: missing, name: 'Closed', status: 'ended', startsAt: new Date('2026-03-01Z'), endsAt: new Date('2026-06-01Z'),
  } })
  for (const id of [a.id, d.id]) await db.player.update({ where: { id }, data: { seasonId: missing } })
  const sibling = await db.player.create({ data: { accountId: a.accountId, username: 'Permanent' } })
  const account = (isPremium, premiumExpiresAt) => db.account.update({
    where: { id: a.accountId }, data: { isPremium, premiumExpiresAt, activePlayerId: sibling.id },
  })
  const status = name => call(name, 'unavailable', 'GET /premium/status', undefined, { expected: '200' })
  const purchases = name => call(name, 'unavailable', 'GET /premium/purchases', undefined, { expected: '200' })
  const history = (name, id) => call(name, 'd', 'GET /admin/premium/purchases/' + id, undefined, { expected: '200' })
  const grant = (name, playerId) => call(name, 'd', 'POST /admin/premium/grant', { playerId, days: 1 }, { expected: '200' })
  const deliver = (name, data, expected = '200') =>
    call(name, null, webhook, undefined, { ...signed(event(name, data)), expected })
  const confirm = (name, body, expected = '200') => {
    answer('stripe', retrieve(body.id), { status: 200, body })
    return call(name, 'unavailable', 'POST /premium/confirm', { sessionId: body.id }, { expected })
  }
  const ended = session(a.id, 'cs_ended')
  const other = session(sibling.id, 'cs_permanent')
  await account(true, null)
  await status('flag-without-date')
  answer('stripe', create, { status: 200, body: ended })
  await call('checkout', 'unavailable', 'POST /premium/checkout', {}, { expected: '200' })
  await confirm('sibling-session', other, '409 PURCHASE_PLAYER_MISMATCH')
  await deliver('sibling-paid', other)
  await status('shared')
  await purchases('separate')
  await history('sibling-history', sibling.id)
  await deliver('sibling-intent', { ...ended, payment_intent: other.payment_intent }, '409 PURCHASE_PLAYER_MISMATCH')
  await account(true, new Date(now.getTime() - 1))
  await status('past')
  await confirm('past-confirm', ended)
  await db.playerAchievement.updateMany({ where: { playerId: a.id, achievementId: 'support_pocketrealm_title' },
    data: { rewardClaimed: true } })
  await account(true, now)
  await status('equal')
  await deliver('equal-webhook', session(a.id, 'cs_equal'))
  await account(false, new Date(now.getTime() + 1))
  await status('future-disabled')
  await grant('extend', a.id)
  await grant('sibling-grant', sibling.id)
  await status('combined')
  await db.premiumPurchase.updateMany({ where: { providerSessionId: ended.id }, data: { createdAt: new Date(now.getTime() - 1) } })
  const own = await purchases('purchases')
  assert.equal(own.purchases.at(-1).providerSessionId, ended.id)
  assert.deepEqual(await history('history', a.id), own)
  await history('permanent', sibling.id)

  await db.account.update({ where: { id: a.accountId }, data: { activePlayerId: a.id } })
  await db.player.delete({ where: { id: sibling.id } })
  await history('removed', sibling.id)
  await deliver('late', other, '404 NOT_FOUND')
  await status('survives-removal')
}
