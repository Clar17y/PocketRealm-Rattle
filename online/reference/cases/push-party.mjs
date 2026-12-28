import assert from 'node:assert/strict'
import { expeditionMember, tierOneRooms } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call, now }) {
  const { a, b, c, d } = users
  const bot = await db.player.findFirstOrThrow({ where: { isBot: true }, orderBy: { id: 'asc' } })
  const { id: guildId } = await db.guild.create({ data: {
    name: 'Valley', tag: 'VALE', leaderId: a.id, members: { create: { playerId: a.id, role: 'leader' } },
  } })
  await call('browser', 'a', 'POST /notifications/subscribe', subscription('a'))
  const { endpoint, keys } = subscription('bot')
  await db.pushSubscription.create({ data: { playerId: bot.id, endpoint, ...keys } })
  // Five signups start combat. Neither the start nor a retry is a new launch.
  const { id } = await db.guildExpedition.create({ data: {
    guildId, launchedBy: a.id, status: 'recruiting', ...await tierOneRooms(db), nextRoundAt: now,
    members: { create: [a, b, c, d, bot].map(player => expeditionMember(player.id)) },
  } })
  const start = await call('start', 'a', 'GET /expedition/active')
  assert.equal(start.expedition.status, 'in_progress')
  await db.guildExpeditionMember.updateMany({ where: { expeditionId: id }, data: { currentHp: 0, isKnockedOut: true } })
  await db.guildExpedition.update({ where: { id }, data: { wipeCount: 2 } })
  await call('wipe', 'a', 'POST /expedition/' + id + '/force-round', undefined, { expected: '200' })
  assert.equal(await db.player.count({ where: { id: bot.id } }), 0)
  await call('after', 'a', 'GET /expedition/active')
}
