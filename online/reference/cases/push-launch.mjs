import { subscription } from '../services.mjs'
import { stateFixtures } from '../fixtures.mjs'

export default async function ({ db, users, call, refuse, now, missing }) {
  const { a, b, c } = users
  const launch = 'POST /expedition/launch'
  const tier = { tier: 1 }
  const { setGuildTreasury } = stateFixtures(db)
  await call('browser', 'a', 'POST /notifications/subscribe', subscription('a'))
  for (const [name, body] of [['missing', {}], ['type', { tier: '1' }], ['below', { tier: 0 }],
    ['fraction', { tier: 1.5 }], ['above', { tier: 4 }]])
    await refuse(400, 'VALIDATION_ERROR', name, 'a', launch, body)
  await refuse(400, 'NOT_IN_GUILD', 'no-guild', 'a', launch, tier)
  const { id: guildId } = await db.guild.create({ data: {
    leaderId: a.id, name: 'Ridge', tag: 'RDGE', treasuryTurns: 49999,
    members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: b.id, role: 'officer' }, { playerId: c.id }] },
  } })
  await refuse(403, 'INSUFFICIENT_ROLE', 'member', 'c', launch, tier)
  await refuse(400, 'INSUFFICIENT_TREASURY', 'short', 'a', launch, tier)
  await setGuildTreasury(guildId, 250000)
  for (const number of [2, 3])
    await refuse(500, 'NO_THEMES', 'tier-' + number, 'a', launch, { tier: number })
  const { id: cooldown } = await db.expeditionCooldown.create({ data: {
    playerId: a.id, tier: 1, expiresAt: new Date(now.getTime() + 1),
  } })
  await refuse(400, 'WEEKLY_COOLDOWN', 'weekly', 'a', launch, tier)
  await db.expeditionCooldown.delete({ where: { id: cooldown } })
  const { id: prior } = await db.guildExpedition.create({ data: {
    guildId, launchedBy: a.id, tier: 1, status: 'failed', currentRoom: 0, totalRooms: 5,
    roomDefinitions: [], completedAt: new Date(now.getTime() - 18 * 3600000 + 1),
  } })
  await refuse(400, 'BETWEEN_COOLDOWN', 'between', 'a', launch, tier)
  await db.guildExpedition.delete({ where: { id: prior } })
  const { expedition: { id } } = await call('launch', 'a', launch, tier, { expected: '201' })
  await refuse(400, 'ACTIVE_EXPEDITION_EXISTS', 'repeat', 'b', launch, tier)
  await refuse(400, 'VALIDATION_ERROR', 'detail-bad', 'a', 'GET /expedition/bad')
  await refuse(404, 'NOT_FOUND', 'detail-missing', 'a', 'GET /expedition/' + missing)
  await refuse(404, 'NOT_FOUND', 'detail-outside', 'd', 'GET /expedition/' + id)
  for (const action of ['force-round', 'auto-resolve']) {
    const path = value => 'POST /expedition/' + value + '/' + action
    await refuse(400, 'VALIDATION_ERROR', action + '-bad', 'a', path('bad'))
    await refuse(404, 'NOT_FOUND', action + '-missing', 'a', path(missing))
    await refuse(403, 'NOT_IN_GUILD', action + '-outside', 'd', path(id))
    await refuse(403, 'INSUFFICIENT_ROLE', action + '-member', 'c', path(id))
    await refuse(400, 'NOT_ACTIVE', action + '-recruiting', 'b', path(id))
  }
  const auto = 'POST /expedition/' + id + '/auto-resolve'
  await db.guildExpedition.update({ where: { id }, data: { status: 'in_progress', roundNumber: 1 } })
  await refuse(400, 'ACTIVE_EXPEDITION_EXISTS', 'running', 'b', launch, tier)
  await refuse(400, 'ROUND_IN_PROGRESS', 'midway', 'b', auto)
  await db.guildExpedition.update({ where: { id }, data: { roundNumber: 0, currentRoom: 5 } })
  await refuse(400, 'NO_ROOM', 'no-room', 'b', auto)
  await call('force-missing-room', 'a', 'POST /expedition/' + id + '/force-round', undefined, { expected: '200' })
  await db.guildExpedition.update({ where: { id }, data: { currentRoom: 0, themeId: 'retired' } })
  await refuse(500, 'NO_THEMES', 'retired', 'a', auto)
  await call('abandon', 'b', 'POST /expedition/' + id + '/abandon', undefined, { expected: '200' })
}
