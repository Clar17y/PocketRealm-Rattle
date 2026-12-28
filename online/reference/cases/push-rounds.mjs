import assert from 'node:assert/strict'
import { expeditionMember, tierOneRooms } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call, refuse, now }) {
  const { a, b } = users
  const { id: guildId } = await db.guild.create({ data: {
    name: 'Hill', tag: 'HILL', leaderId: a.id, members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: b.id }] },
  } })
  for (const who of ['a', 'b', 'c'])
    await call('add-' + who, who, 'POST /notifications/subscribe', subscription(who))
  const setup = await tierOneRooms(db)
  const active = 'GET /expedition/active'
  const create = data => db.guildExpedition.create({ data: {
    guildId, launchedBy: a.id, status: 'in_progress', ...setup, nextRoundAt: now, ...data,
  } })
  const check = async (id, status) => assert.equal((await db.guildExpedition.findUniqueOrThrow({ where: { id } })).status, status)
  const down = { ...expeditionMember(a.id), currentHp: 0, isKnockedOut: true }
  const retry = await create({ wipeCount: 1, members: { create: down } })
  await call('outside', 'c', active)
  await check(retry.id, 'in_progress')
  await call('second-wipe', 'b', active)
  await check(retry.id, 'recruiting')
  await db.guildExpedition.update({ where: { id: retry.id }, data: { nextRoundAt: now } })
  await call('too-few', 'a', active)
  await check(retry.id, 'failed')
  const third = await create({ wipeCount: 2, members: { create: down } })
  await refuse(400, 'VALIDATION_ERROR', 'invalid', 'c', 'GET /expedition/bad')
  await check(third.id, 'in_progress')
  await refuse(404, 'NOT_FOUND', 'other-guild', 'c', 'GET /expedition/' + third.id)
  await check(third.id, 'failed')
  const fourth = await create({ wipeCount: 3, members: { create: down }, nextRoundAt: new Date(now.getTime() + 1) })
  await call('future', 'a', active)
  await check(fourth.id, 'in_progress')
  await call('fourth-wipe', 'a', 'POST /expedition/' + fourth.id + '/force-round')
  await check(fourth.id, 'failed')
  for (const room of setup.roomDefinitions) for (const mob of room.mobs) mob.hp = 0
  const party = { create: { ...expeditionMember(a.id), roomDamage: 100 } }
  const run = await create({ members: party })
  await call('first-room', 'b', active)
  await check(run.id, 'in_progress')
  await db.guildExpedition.update({ where: { id: run.id }, data: { currentRoom: setup.totalRooms - 1, nextRoundAt: now } })
  await call('last-room', 'b', active)
  await check(run.id, 'completed')
  await call('complete', 'a', 'GET /expedition/' + run.id)
  const auto = await create({ members: party, currentRoom: setup.totalRooms - 1 })
  await call('auto', 'a', 'POST /expedition/' + auto.id + '/auto-resolve', undefined, { expected: '200' })
  await check(auto.id, 'completed')
}
