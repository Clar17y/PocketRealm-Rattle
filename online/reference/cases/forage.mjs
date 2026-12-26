export default async function ({ db, users, call, now, missing }) {
  const { a, b, c } = users
  const zoneId = a.currentZoneId
  const townId = a.homeTownId

  const copperTemplate = await db.resourceNode.findFirstOrThrow({
    where: { zoneId, resourceType: 'Copper Ore' },
  })
  const deepForestNode = await db.resourceNode.findFirstOrThrow({
    where: { zoneId: { not: zoneId }, levelRequired: { lte: 20 } },
  })
  const highLevelNode = await db.resourceNode.findFirstOrThrow({
    where: { levelRequired: { gt: 20 } },
  })
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  const familyLink = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: mouse.id } })
  const nonStackItem = await db.itemTemplate.findFirstOrThrow({ where: { stackable: false } })

  const makeNode = (playerId, resourceNodeId, remainingCapacity, discoveredAt = now) =>
    db.playerResourceNode.create({
      data: { playerId, resourceNodeId, remainingCapacity, discoveredAt },
    })

  // ── Gathering: GET /gathering/nodes & POST /gathering/mine ─────────────────
  await call('nodes-empty', 'a', 'GET /gathering/nodes')

  const weatheredNode = await makeNode(a.id, copperTemplate.id, 30, new Date(now.getTime() - 10 * 3600 * 1000))
  const activeNode = await makeNode(a.id, copperTemplate.id, 20)
  const depletedNode = await makeNode(a.id, copperTemplate.id, 2, new Date(now.getTime() - 10 * 3600 * 1000))
  const wrongZoneNode = await makeNode(a.id, deepForestNode.id, 20)
  const highNode = await makeNode(a.id, highLevelNode.id, 20)

  await call('nodes-list', 'a', 'GET /gathering/nodes')
  await call('nodes-filtered', 'a', `GET /gathering/nodes?zoneId=${zoneId}&resourceType=ore&skillRequired=mining&page=1&pageSize=5`)

  await call('mine-not-found', 'a', 'POST /gathering/mine', { playerNodeId: missing, turns: 30 })
  await call('mine-decayed-during-list', 'a', 'POST /gathering/mine', { playerNodeId: depletedNode.id, turns: 30 })
  await call('mine-insufficient-level', 'a', 'POST /gathering/mine', { playerNodeId: highNode.id, turns: 30 })
  await call('mine-invalid-turns', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 1 })
  await call('mine-wrong-zone', 'a', 'POST /gathering/mine', { playerNodeId: wrongZoneNode.id, turns: 30 })

  await db.player.update({ where: { id: a.id }, data: { isRecovering: true, recoveryCost: 50, currentHp: 0, lastHpRegenAt: now } })
  await call('mine-recovering', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 30 })
  await db.player.update({ where: { id: a.id }, data: { isRecovering: false, recoveryCost: null, currentHp: 200, lastHpRegenAt: now } })

  await db.item.createMany({
    data: Array.from({ length: 24 }, () => ({ ownerId: a.id, templateId: nonStackItem.id, inStash: false })),
  })
  await call('mine-backpack-full', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 30 })
  await db.item.create({ data: { ownerId: a.id, templateId: nonStackItem.id, inStash: false } })
  await call('mine-over-encumbered', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 30 })
  await db.item.deleteMany({ where: { ownerId: a.id, templateId: nonStackItem.id, inStash: false } })

  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 10, lastRegenAt: now } })
  await call('mine-insufficient-turns', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 30 })
  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 10000, lastRegenAt: now } })

  const lockSite = await db.encounterSite.create({
    data: {
      playerId: a.id,
      zoneId,
      mobFamilyId: familyLink.mobFamilyId,
      name: 'Forage Lockout',
      size: 'small',
      mobs: { mobs: [{ slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 }] },
      discoveredAt: now,
    },
  })
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: lockSite.id } })
  await call('mine-encounter-locked', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 30 })
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: null } })

  const guild = await db.guild.create({ data: { name: 'ForageGuild', tag: 'FORG', leaderId: b.id } })
  const expedition = await db.guildExpedition.create({
    data: { guildId: guild.id, tier: 1, status: 'in_progress', totalRooms: 1, roomDefinitions: [], launchedBy: b.id },
  })
  await db.guildExpeditionMember.create({
    data: { expeditionId: expedition.id, playerId: b.id, currentHp: 100, currentStamina: 100, currentMana: 50, maxHp: 100, maxStamina: 100, maxMana: 50 },
  })
  const bNode = await makeNode(b.id, copperTemplate.id, 20)
  await call('mine-expedition-locked', 'b', 'POST /gathering/mine', { playerNodeId: bNode.id, turns: 30 })

  await call('mine-partial', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 60 })
  await call('mine-deplete', 'a', 'POST /gathering/mine', { playerNodeId: activeNode.id, turns: 300 })
  void weatheredNode

  // ── HP: GET /hp, /hp/rest/estimate, POST /hp/rest, /hp/recover ────────────
  await call('hp-healthy', 'c', 'GET /hp')
  await call('hp-estimate-healthy', 'c', 'GET /hp/rest/estimate?turns=100')
  await db.player.update({ where: { id: c.id }, data: {
    currentHp: 1000, currentStamina: 1000, currentMana: 1000,
  } })
  await call('hp-rest-fully-rested', 'c', 'POST /hp/rest', { turns: 10 })
  await call('hp-recover-not-recovering', 'c', 'POST /hp/recover', {})

  await db.player.update({ where: { id: c.id }, data: { currentHp: 10, lastHpRegenAt: now } })
  await call('hp-estimate-damaged', 'c', 'GET /hp/rest/estimate?turns=10')

  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 0, lastRegenAt: now } })
  await call('hp-rest-insufficient-turns', 'c', 'POST /hp/rest', { turns: 10 })
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 10000, lastRegenAt: now } })

  await call('hp-rest-success', 'c', 'POST /hp/rest', { turns: 10 })

  await db.player.update({ where: { id: c.id }, data: { isRecovering: true, recoveryCost: 50, currentHp: 0, lastHpRegenAt: now } })
  await call('hp-recovering-state', 'c', 'GET /hp')
  await call('hp-estimate-recovering', 'c', 'GET /hp/rest/estimate?turns=100')
  await call('hp-rest-while-recovering', 'c', 'POST /hp/rest', { turns: 10 })

  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 10, lastRegenAt: now } })
  await call('hp-recover-insufficient-turns', 'c', 'POST /hp/recover', {})
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 10000, lastRegenAt: now } })

  await call('hp-recover-success', 'c', 'POST /hp/recover', {})

  // ── Resources: GET /resources, /estimate, POST /resources/rest ─────────────
  await call('resources-get', 'c', 'GET /resources')
  await call('resources-estimate-stamina', 'c', 'GET /resources/estimate?type=stamina&turns=50')
  await call('resources-estimate-mana', 'c', 'GET /resources/estimate?type=mana&turns=50')
  await call('resources-rest-stamina-full', 'c', 'POST /resources/rest', { type: 'stamina', turns: 10 })
  await call('resources-rest-mana-full', 'c', 'POST /resources/rest', { type: 'mana', turns: 10 })

  await db.player.update({
    where: { id: c.id },
    data: { currentStamina: 0, lastStaminaRegenAt: now, currentMana: 0, lastManaRegenAt: now },
  })
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 0, lastRegenAt: now } })
  await call('resources-rest-insufficient-turns', 'c', 'POST /resources/rest', { type: 'stamina', turns: 10 })
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 10000, lastRegenAt: now } })

  await call('resources-rest-stamina', 'c', 'POST /resources/rest', { type: 'stamina', turns: 10 })
  await call('resources-rest-mana', 'c', 'POST /resources/rest', { type: 'mana', turns: 10 })

  // ── Training: GET /training/cooldown & POST /training/fight ────────────────
  await call('training-cooldown-ready', 'a', 'GET /training/cooldown')
  await call('training-not-in-town', 'a', 'POST /training/fight', { mobTemplateId: mouse.id })
  await call('training-expedition-locked', 'b', 'POST /training/fight', { mobTemplateId: mouse.id })
  await db.guild.delete({ where: { id: guild.id } })

  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: lockSite.id } })
  await call('training-encounter-locked', 'a', 'POST /training/fight', { mobTemplateId: mouse.id })
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: null } })
  await db.encounterSite.delete({ where: { id: lockSite.id } })

  await db.player.update({ where: { id: a.id }, data: { currentZoneId: townId } })
  await call('training-mob-not-in-bestiary', 'a', 'POST /training/fight', { mobTemplateId: missing })

  await db.playerBestiary.create({ data: { playerId: a.id, mobTemplateId: mouse.id, kills: 1 } })
  await call('training-prefix-not-in-bestiary', 'a', 'POST /training/fight', { mobTemplateId: mouse.id, prefix: 'Savage' })
  await call('training-fight-success', 'a', 'POST /training/fight', { mobTemplateId: mouse.id })
  await call('training-cooldown-active', 'a', 'GET /training/cooldown')
  await call('training-fight-cooldown', 'a', 'POST /training/fight', { mobTemplateId: mouse.id })
}
