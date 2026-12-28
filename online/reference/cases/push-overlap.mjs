import assert from 'node:assert/strict'
import { expeditionMember, tierOneRooms, stateFixtures } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call, refuse, race, missing }) {
  const { a, b, c, d } = users
  const { setZone } = stateFixtures(db)
  await setZone(a, a.homeTownId)
  await call('device', 'b', 'POST /notifications/subscribe', subscription('b'))
  await db.pvpRating.createMany({ data: [a, b].map(user => ({ playerId: user.id })) })
  await refuse(409, 'OUT_OF_BRACKET', 'opponent-moved', 'a', 'POST /pvp/challenge', { targetId: b.id }, {
    interleave: { kind: 'bracket', lock: a.id, defender: b.id },
  })
  const { id: guildId } = await db.guild.create({ data: {
    leaderId: a.id, name: 'Vale', tag: 'VALE', treasuryTurns: 50000,
    members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: b.id }] },
  } })
  const { id } = await db.guildExpedition.create({ data: {
    status: 'in_progress', guildId, launchedBy: a.id, ...await tierOneRooms(db),
    members: { create: expeditionMember(b.id) },
  } })
  const url = '/expedition/' + id
  await refuse(409, 'CONCURRENT_MODIFICATION', 'round-advanced', 'a', 'POST ' + url + '/auto-resolve', {}, {
    interleave: { kind: 'expedition', lock: id },
  })
  const twice = (name, who, route, body) => race(name, [[who, route, body], [who, route, body]])
  await twice('active', 'b', 'GET /expedition/active')
  await twice('detail', 'a', 'GET ' + url)
  await twice('launch', 'a', 'POST /expedition/launch', { tier: 1 })
  await twice('auto', 'a', 'POST ' + url + '/auto-resolve')
  await twice('force', 'c', 'POST ' + url + '/force-round')

  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const body = { mobTemplateId: wolf.id, zoneId: c.currentZoneId }
  const { encounter } = await call('boss', 'd', 'POST /admin/boss/spawn', body, { expected: '200' })
  await twice('duplicate-spawns', 'd', 'POST /admin/boss/spawn', body)
  await twice('events', 'c', 'GET /events')
  await twice('boss-active', 'b', 'GET /boss/active')
  await twice('boss-detail', 'b', 'GET /boss/' + encounter.id)
  const signup = 'POST /boss/' + encounter.id + '/signup'
  const joined = await race('join', [['c', signup, {}], ['d', signup, {}]])
  assert.deepEqual(joined.map(r => r.participant.playerId), [c.id, d.id])
  await twice('challenge', 'a', 'POST /pvp/challenge', { targetId: missing })
}
