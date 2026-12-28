import assert from 'node:assert/strict'
import { draws, expeditionMember, stateFixtures, tierOneRooms } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, call, users, now, answer }) {
  const { a, b, d } = users
  const live = subscription('live')
  const old = subscription('old')
  const add = (name, device) => call(name, 'a', 'POST /notifications/subscribe', device, { expected: '200' })
  const count = () => db.pushSubscription.count({ where: { playerId: a.id } })
  // Require both sends at each site. Only the dead row disappears.
  async function deliver(name, who, route, body, options = {}) {
    await add('renew-' + name, old)
    answer('push', 'POST /201/live', { status: 201 })
    answer('push', 'POST /201/old', { status: 404 })
    const value = await call(name, who, route, body, { expected: '200', ...options })
    assert.equal(await count(), 1)
    return value
  }
  await add('live', live)
  const { setZone } = stateFixtures(db)
  await setZone(d, d.homeTownId)
  await db.player.update({ where: { id: d.id }, data: { currentHp: 1, lastHpRegenAt: now } })
  await deliver('attack', 'd', 'POST /pvp/challenge', { targetId: a.id })

  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const { encounter } = await deliver('admin', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: wolf.id, zoneId: a.currentZoneId,
  })
  const id = encounter.id
  for (const who of ['a', 'b'])
    await call('join-' + who, who, 'POST /boss/' + id + '/signup', {}, { expected: '200' })
  await db.bossEncounter.update({ where: { id }, data: { nextRoundAt: now, currentHp: 1, maxHp: 300 } })
  await deliver('defeat', 'c', 'GET /boss/active', undefined, draws('8ac1cfb76fb1'))

  const { id: guildId } = await db.guild.create({ data: {
    name: 'Expedition', tag: 'EXP', leaderId: a.id, treasuryTurns: 50000,
    members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: b.id }] },
  } })
  const { expedition } = await deliver('launch', 'a', 'POST /expedition/launch', { tier: 1 }, { expected: '201' })
  await db.guildExpedition.update({ where: { id: expedition.id }, data: {
    status: 'in_progress', wipeCount: 2, members: { create: { ...expeditionMember(a.id), currentHp: 0, isKnockedOut: true } },
  } })
  await deliver('failure', 'a', 'POST /expedition/' + expedition.id + '/force-round')

  const setup = await tierOneRooms(db)
  const currentRoom = setup.totalRooms - 1
  for (const mob of setup.roomDefinitions[currentRoom].mobs) mob.hp = 0
  await db.guildExpedition.create({ data: {
    guildId, launchedBy: a.id, status: 'in_progress', ...setup, currentRoom, nextRoundAt: now,
    members: { create: { ...expeditionMember(a.id), roomDamage: 100 } },
  } })
  await deliver('victory', 'a', 'GET /expedition/active')
}
