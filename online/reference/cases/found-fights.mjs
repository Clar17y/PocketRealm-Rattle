import { draws, stateFixtures } from '../fixtures.mjs'

export default async function ({ db, users, call, now }) {
  const { a, b, c, d } = users
  const { id: playerId, currentZoneId: zoneId } = a
  // One skill each. The replies list all of them, and nobody asks for an order.
  await db.playerSkill.deleteMany({ where: { playerId: { in: [playerId, b.id] }, skillType: { not: 'melee' } } })
  // The first exploration starts an event, so the second one draws only its own ambushes.
  await call('explore', 'b', 'POST /exploration/start', { zoneId, turns: 100 }, draws('b026a1ae8463'))
  const spider = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Web Spinner' } })
  const { mobFamilyId } = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: spider.id } })
  await db.playerBestiary.create({ data: { playerId, mobTemplateId: spider.id, kills: 1 } })
  await db.playerEquipment.updateMany({ where: { playerId }, data: { itemId: null } })
  await db.player.update({ where: { id: playerId }, data: {
    currentHp: 47, currentStamina: 24, currentMana: 110,
    attributes: { evasion: 0, strength: 6, vitality: 0, dexterity: 5, intelligence: 4, luck: 0 },
  } })
  await db.skillPointAllocation.create({ data: { playerId, allocations: { melee_rending_slash: 5 } } })
  await db.combatTemplate.create({ data: {
    playerId, name: 'Webs', isActive: true, slots: { create: ['defend', 'rending_slash', 'heavy_attack']
      .map((actionId, sortOrder) => ({ actionId, sortOrder })) },
  } })
  // An elite one lies in wait. Its title says so, the log of the blows does not.
  await call('ambush', 'a', 'POST /exploration/start', { zoneId, trackingFamilyId: mobFamilyId, turns: 100 },
    draws('d31b6d4c6428'))

  // The original's spar takes the accounts of a friendship for players. Here they have the same IDs, but other owners.
  await db.account.createMany({ data: [c, d].map(({ id }, i) => ({
    id, email: i + '@spar.invalid', passwordHash: 'fixture',
  })) })
  const pair = await db.friendship.create({ data: {
    senderId: c.id, receiverId: d.id, status: 'accepted', acceptedAt: now,
  } })
  const { setTurns } = stateFixtures(db)
  const url = 'POST /friends/' + pair.id + '/spar'
  await setTurns(c, 0)
  await call('empty', 'c', url)
  await setTurns(c, 200)
  await call('spar', 'c', url)
}
