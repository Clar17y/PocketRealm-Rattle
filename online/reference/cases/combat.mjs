export default async function ({ db, users, call, now, missing }) {
  const { a, b, c } = users

  const zoneId = a.currentZoneId
  const townId = a.homeTownId
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  const bossOrStrongMob = await db.mobTemplate.findFirstOrThrow({
    where: { zoneId: { not: zoneId }, level: { gte: 10 } },
    orderBy: { level: 'desc' },
  })
  const familyLink = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: mouse.id } })
  const nonStackItem = await db.itemTemplate.findFirstOrThrow({ where: { stackable: false } })

  const makeSite = (playerId, mobs, opts = {}) => db.encounterSite.create({
    data: {
      playerId,
      zoneId: opts.zoneId ?? zoneId,
      mobFamilyId: familyLink.mobFamilyId,
      name: opts.name ?? 'Mouse Burrow',
      size: opts.size ?? 'small',
      mobs: { mobs },
      discoveredAt: opts.discoveredAt ?? now,
      currentRoom: opts.currentRoom ?? 1,
      totalRooms: opts.totalRooms ?? 1,
    },
  })

  // ── Zone combat: POST /combat/start ────────────────────────────────────────
  await call('start-wrong-zone', 'a', 'POST /combat/start', { zoneId: townId, mobTemplateId: mouse.id })
  await call('start-invalid-mob', 'a', 'POST /combat/start', { zoneId, mobTemplateId: missing })
  await call('start-other-zone-mob', 'a', 'POST /combat/start', { zoneId, mobTemplateId: bossOrStrongMob.id })

  await db.player.update({ where: { id: a.id }, data: { currentZoneId: townId } })
  await call('start-no-mobs-in-town', 'a', 'POST /combat/start', { zoneId: townId })
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: zoneId } })

  await db.player.update({ where: { id: a.id }, data: { isRecovering: true, recoveryCost: 50, currentHp: 0, lastHpRegenAt: now } })
  await call('start-recovering', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })

  await db.player.update({ where: { id: a.id }, data: { isRecovering: false, recoveryCost: null, currentHp: 0, lastHpRegenAt: now } })
  await call('start-zero-hp', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  await db.player.update({ where: { id: a.id }, data: { currentHp: 200, lastHpRegenAt: now } })

  const clutter = await db.item.createMany({
    data: Array.from({ length: 25 }, () => ({ ownerId: a.id, templateId: nonStackItem.id, inStash: false })),
  })
  void clutter
  await call('start-over-encumbered', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  await db.item.deleteMany({ where: { ownerId: a.id, templateId: nonStackItem.id, inStash: false } })

  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 10, lastRegenAt: now } })
  await call('start-insufficient-turns', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 10000, lastRegenAt: now } })

  const lockSite = await makeSite(a.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
  ], { name: 'Lockout Den' })
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: lockSite.id } })
  await call('start-encounter-locked', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: null } })
  await db.encounterSite.delete({ where: { id: lockSite.id } })

  const guild = await db.guild.create({ data: { name: 'LockGuild', tag: 'LOCK', leaderId: b.id } })
  const expedition = await db.guildExpedition.create({
    data: { guildId: guild.id, tier: 1, status: 'in_progress', totalRooms: 1, roomDefinitions: [], launchedBy: b.id },
  })
  await db.guildExpeditionMember.create({
    data: { expeditionId: expedition.id, playerId: b.id, currentHp: 100, currentStamina: 100, currentMana: 50, maxHp: 100, maxStamina: 100, maxMana: 50 },
  })
  await call('start-expedition-locked', 'b', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  await db.guild.delete({ where: { id: guild.id } })

  await call('start-melee-victory', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id, attackSkill: 'melee' })
  await call('start-ranged-victory', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id, attackSkill: 'ranged' })
  await call('start-magic-victory', 'a', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id, attackSkill: 'magic' })
  await call('start-random-mob', 'a', 'POST /combat/start', { zoneId })

  // Defeat + persisted mob path on b
  await db.player.update({
    where: { id: b.id },
    data: { currentZoneId: bossOrStrongMob.zoneId, currentHp: 1, lastHpRegenAt: now },
  })
  await call('start-defeat', 'b', 'POST /combat/start', { zoneId: bossOrStrongMob.zoneId, mobTemplateId: bossOrStrongMob.id })
  await db.player.update({
    where: { id: b.id },
    data: { currentZoneId: zoneId, isRecovering: false, recoveryCost: null, currentHp: 200, lastHpRegenAt: now },
  })

  // ── Encounter sites: GET /combat/sites & abandon ───────────────────────────
  await call('sites-empty', 'a', 'GET /combat/sites')
  await call('sites-invalid-query', 'a', 'GET /combat/sites?sort=invalid')

  const decayedSite = await makeSite(a.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
  ], { name: 'Decayed Den', discoveredAt: new Date(now.getTime() - 10 * 3600 * 1000) })
  const siteA1 = await makeSite(a.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
    { slot: 2, mobTemplateId: mouse.id, role: 'elite', prefix: null, status: 'alive', room: 2 },
  ], { name: 'Multi Room Burrow', size: 'medium', totalRooms: 2 })
  const siteA2 = await makeSite(a.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
  ], { name: 'Extra Burrow' })

  await call('sites-list', 'a', 'GET /combat/sites')
  await call('sites-filtered', 'a', `GET /combat/sites?zoneId=${zoneId}&mobFamilyId=${familyLink.mobFamilyId}&sort=recent&page=1&pageSize=5`)

  await call('site-abandon-one', 'a', `POST /combat/sites/${siteA2.id}/abandon`)
  await call('site-abandon-missing', 'a', `POST /combat/sites/${missing}/abandon`)
  await call('sites-abandon-zone', 'a', 'POST /combat/sites/abandon', { zoneId })
  await call('sites-abandon-all', 'a', 'POST /combat/sites/abandon', {})
  void decayedSite
  void siteA1

  // ── Auto-resolve: POST /combat/sites/:id/auto-resolve ──────────────────────
  await call('auto-resolve-not-found', 'a', `POST /combat/sites/${missing}/auto-resolve`)

  const staleSite = await makeSite(a.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
  ], { name: 'Old Den', discoveredAt: new Date(now.getTime() - 10 * 3600 * 1000) })
  await call('auto-resolve-decayed', 'a', `POST /combat/sites/${staleSite.id}/auto-resolve`)

  const autoSite = await makeSite(a.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
    { slot: 2, mobTemplateId: mouse.id, role: 'elite', prefix: null, status: 'alive', room: 2 },
  ], { name: 'Auto Clear Burrow', size: 'medium', totalRooms: 2 })

  await db.player.update({ where: { id: a.id }, data: { currentZoneId: townId } })
  await call('auto-resolve-wrong-zone', 'a', `POST /combat/sites/${autoSite.id}/auto-resolve`)
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: zoneId } })

  await db.player.update({ where: { id: a.id }, data: { isRecovering: true, recoveryCost: 50, currentHp: 0, lastHpRegenAt: now } })
  await call('auto-resolve-recovering', 'a', `POST /combat/sites/${autoSite.id}/auto-resolve`)

  await db.player.update({ where: { id: a.id }, data: { isRecovering: false, recoveryCost: null, currentHp: 0, lastHpRegenAt: now } })
  await call('auto-resolve-zero-hp', 'a', `POST /combat/sites/${autoSite.id}/auto-resolve`)
  await db.player.update({ where: { id: a.id }, data: { currentHp: 200, lastHpRegenAt: now } })

  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 10, lastRegenAt: now } })
  await call('auto-resolve-insufficient-turns', 'a', `POST /combat/sites/${autoSite.id}/auto-resolve`)
  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 10000, lastRegenAt: now } })

  const excess = await db.item.createManyAndReturn({
    data: Array.from({ length: 25 }, () => ({ ownerId: a.id, templateId: nonStackItem.id })),
    select: { id: true },
  })
  await call('auto-resolve-overloaded', 'a', `POST /combat/sites/${autoSite.id}/auto-resolve`)
  await call('start-room-overloaded', 'a', `POST /combat/sites/${autoSite.id}/start-room`)
  await db.item.deleteMany({ where: { id: { in: excess.map(x => x.id) } } })
  await call('auto-resolve-room-1', 'a', `POST /combat/sites/${autoSite.id}/auto-resolve`)
  await call('auto-resolve-room-2-clear', 'a', `POST /combat/sites/${autoSite.id}/auto-resolve`)

  // ── Manual site combat: start-room & round ─────────────────────────────────
  await call('manual-start-not-found', 'c', `POST /combat/sites/${missing}/start-room`)
  await call('manual-round-no-session', 'c', `POST /combat/sites/${missing}/round`, { action: 'template' })

  const manualStale = await makeSite(c.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
  ], { name: 'Manual Old', discoveredAt: new Date(now.getTime() - 10 * 3600 * 1000) })
  await call('manual-start-decayed', 'c', `POST /combat/sites/${manualStale.id}/start-room`)

  const manualSite = await makeSite(c.id, [
    { slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
    { slot: 2, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 },
  ], { name: 'Manual Den', totalRooms: 1 })

  await db.player.update({ where: { id: c.id }, data: { currentZoneId: townId } })
  await call('manual-start-wrong-zone', 'c', `POST /combat/sites/${manualSite.id}/start-room`)
  await db.player.update({ where: { id: c.id }, data: { currentZoneId: zoneId } })

  await db.player.update({ where: { id: c.id }, data: { isRecovering: true, recoveryCost: 50, currentHp: 0, lastHpRegenAt: now } })
  await call('manual-start-recovering', 'c', `POST /combat/sites/${manualSite.id}/start-room`)

  await db.player.update({ where: { id: c.id }, data: { isRecovering: false, recoveryCost: null, currentHp: 0, lastHpRegenAt: now } })
  await call('manual-start-zero-hp', 'c', `POST /combat/sites/${manualSite.id}/start-room`)
  await db.player.update({ where: { id: c.id }, data: { currentHp: 200, lastHpRegenAt: now } })

  await call('manual-start-room', 'c', `POST /combat/sites/${manualSite.id}/start-room`)
  await call('manual-resume-room', 'c', `POST /combat/sites/${manualSite.id}/start-room`)

  for (let i = 1; i <= 15; i++) {
    const res = await call(`manual-round-${i}`, 'c', `POST /combat/sites/${manualSite.id}/round`, {
      action: 'template',
      targetMobSlot: 1,
    })
    if (res.outcome !== 'ongoing') break
  }

  // ── Combat logs: GET /combat/logs, /logs/:id/fights, /logs/:id ─────────────
  const logsAll = await call('logs-list', 'a', 'GET /combat/logs')
  await call('logs-filter-victory', 'a', 'GET /combat/logs?outcome=victory&source=zone_combat&sort=xp&search=Mouse')
  await call('logs-filter-site', 'a', 'GET /combat/logs?source=encounter_site')
  await call('logs-filter-defeat', 'b', 'GET /combat/logs?outcome=defeat')

  const zoneLog = logsAll.logs.find(l => l.source === 'zone_combat')
  const siteLog = logsAll.logs.find(l => l.source === 'encounter_site_room')
  if (!zoneLog || !siteLog) throw Error('expected both zone and room logs')

  await call('log-detail-zone', 'a', `GET /combat/logs/${zoneLog.logId}`)
  await call('log-detail-site', 'a', `GET /combat/logs/${siteLog.logId}`)
  await call('log-detail-missing', 'a', `GET /combat/logs/${missing}`)
  // Current rooms produce encounter_site_room. The legacy fights endpoint
  // explicitly accepts only encounter_site summaries plus linked fight rows.
  const common = { playerId: a.id, activityType: 'combat', turnsSpent: 50 }
  const summary = await db.activityLog.create({ data: {
    ...common, result: { source: 'encounter_site', zoneId, encounterSiteId: autoSite.id },
  } })
  await db.activityLog.create({ data: {
    ...common, result: { source: 'encounter_site_fight', summaryLogId: summary.id,
      mobTemplateId: mouse.id, mobName: mouse.name, room: 1, outcome: 'victory' },
  } })
  await call('log-fights-site', 'a', `GET /combat/logs/${summary.id}/fights`)
  await call('log-fights-invalid-source', 'a', `GET /combat/logs/${zoneLog.logId}/fights`)
  await call('log-fights-missing', 'a', `GET /combat/logs/${missing}/fights`)
}
