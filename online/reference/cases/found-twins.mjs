import assert from 'node:assert/strict'
import { expeditionMember, itemFixtures, tierOneRooms } from '../fixtures.mjs'

// A season has its own copy of every item. Whoever carries a potion of both kinds drinks one after the other, and each
// leaves the bag.
export default async function ({ db, users, call, now }) {
  const { a, b, c, d } = users
  const { currentZoneId: zoneId } = a
  const { id: ownId, ...potion } = await itemFixtures(db).findTemplate('Minor Stamina Potion')
  const { id: copyId } = await db.itemTemplate.create({ data: { ...potion, id: undefined } })
  const twins = [ownId, copyId]
  const pack = (who, quantity = 1) => db.item.createMany({ data:
    twins.map(templateId => ({ ownerId: users[who].id, templateId, quantity })) })
  const left = who => Promise.all(twins.map(async templateId =>
    (await db.item.findMany({ where: { ownerId: users[who].id, templateId } })).reduce((sum, item) => sum + item.quantity, 0)))
  const tire = who => db.player.update({ where: { id: users[who].id }, data: { currentStamina: 10 } })
  for (const { id: playerId } of [a, b, c, d]) {
    await db.combatTemplate.create({ data: { playerId, name: 'Thirsty', isActive: true, slots: { create:
      ['use_stamina_potion', 'use_stamina_potion', 'light_attack'].map((actionId, sortOrder) => ({ actionId, sortOrder })) } } })
  }

  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  await pack('a')
  await tire('a')
  const { combat } = await call('fight', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  assert.deepEqual(new Set(combat.potionsConsumed.map(p => p.templateId)), new Set(twins))
  assert.deepEqual(await left('a'), [0, 0])

  await pack('a', 2)
  for (let n = 1; n <= 3; n++) {
    await tire('a')
    await call('explore-' + n, 'a', 'POST /exploration/start', { zoneId, turns: 200 })
  }
  assert.deepEqual(await left('a'), [0, 0])

  await pack('c')
  await tire('c')
  const site = await db.encounterSite.findFirstOrThrow({ where: { playerId: c.id } })
  const room = 'POST /combat/sites/' + site.id
  await call('start-room', 'c', room + '/start-room')
  for (let n = 1; n <= 15; n++) {
    const reply = await call('round-' + n, 'c', room + '/round', { action: 'template', targetMobSlot: 0 })
    if (reply?.outcome !== 'ongoing') break
  }
  assert.deepEqual(await left('c'), [0, 0])

  await pack('b')
  await pack('d', 2)
  const { id: guildId } = await db.guild.create({ data: {
    name: 'Twin Hill', tag: 'TWIN', leaderId: b.id, members: { create: [{ playerId: b.id, role: 'leader' }, { playerId: d.id }] },
  } })
  const { id } = await db.guildExpedition.create({ data: {
    guildId, launchedBy: b.id, status: 'in_progress', nextRoundAt: now, ...await tierOneRooms(db),
    members: { create: [b, d].map(({ id }) => ({ ...expeditionMember(id), currentStamina: 10 })) },
  } })
  await call('expedition-room', 'b', 'POST /expedition/' + id + '/auto-resolve')
  assert.deepEqual(await left('b'), [0, 0])
  // Two are enough for the room. Both come from the first stack.
  assert.deepEqual((await left('d')).sort(), [0, 2])
}
