import assert from 'node:assert/strict'

export default async function ({ db, users, call, now }) {
  const { a, b } = users
  const zoneId = a.currentZoneId
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  const { mobFamilyId } = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: mouse.id } })
  const mobs = ['mini_boss', 'elite', 'trash', 'trash'].map((role, slot) => ({
    role, slot, room: 1, mobTemplateId: mouse.id, prefix: slot === 3 ? 'tough' : null, status: 'alive',
  }))
  const site = await db.encounterSite.create({ data: {
    playerId: a.id, zoneId, mobFamilyId, name: 'Mouse Court', size: 'small', mobs: { mobs }, discoveredAt: now,
    currentRoom: 1, totalRooms: 1,
  } })
  const path = 'POST /combat/sites/' + site.id
  const start = await call('start', 'a', path + '/start-room')
  assert.deepEqual(start.mobs.map(m => m.mobId), [2, 3, 1, 0].map(slot => 'encounter-mob-' + slot))
  const round = await call('miss', 'a', path + '/round', { action: 'template', targetMobSlot: 2 },
    { headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-000000003004' } })
  const attack = round.roundLog.phases.playerAttacks[0]
  assert.equal(attack.targetMobId, 'encounter-mob-2')
  assert.ok(attack.hitRollValue > attack.hitChance)
  assert.equal(attack.splashCascade[0].targetMobName, 'Tough Field Mouse')
  const auto = await call('auto', 'a', path + '/auto-resolve', {},
    { headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-000000003003' } })
  assert.deepEqual(auto.initialMobs.map(m => m.slot), [2, 3, 1, 0])

  // A frail Dryad was hurt at 36 maximum HP. On returning without a prefix
  // she can heal the last point, even though a fresh Dryad would have 45 HP.
  const dryad = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Dryad', seasonId: null } })
  await db.mobTemplate.update({ where: { id: dryad.id }, data: { evasion: 1000 } })
  await db.player.update({ where: { id: b.id }, data: { currentZoneId: dryad.zoneId } })
  const target = { zoneId: dryad.zoneId, mobTemplateId: dryad.id }
  await db.persistedMob.create({ data: { ...target, playerId: b.id, currentHp: 35, maxHp: 36, damagedAt: now } })
  const { combat } = await call('returning', 'b', 'POST /combat/start', target,
    { headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-000000002106' } })
  assert.equal(combat.mobPrefix, null)
  assert.equal(combat.mobMaxHp, 36)
  assert.equal(combat.log[0].combatantBHpAfter, 35)
  assert.equal(Math.max(...combat.log.map(entry => entry.combatantBHpAfter)), 36)
}
