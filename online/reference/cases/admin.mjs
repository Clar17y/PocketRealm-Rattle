export default async function ({ db, users, call, now, missing }) {
  const { a, d } = users;

  // ── 1. Admin authorization gate ─────────────────────────────────────────

  await call('admin-non-admin-forbidden', 'a', 'GET /admin/zones');

  // ── 2. Player admin routes & premium status ─────────────────────────────

  await call('admin-turns-grant', 'd', 'POST /admin/turns/grant', { amount: 500 });

  await call('premium-status-before', 'a', 'GET /premium/status');
  await call('admin-premium-grant-missing-player', 'd', 'POST /admin/premium/grant', {
    playerId: missing,
    days: 7,
  });
  await call('admin-premium-grant', 'd', 'POST /admin/premium/grant', {
    playerId: a.id,
    days: 30,
    reason: 'Parity test grant',
  });
  await call('admin-premium-grant-extend', 'd', 'POST /admin/premium/grant', {
    playerId: a.id,
    days: 15,
    reason: 'Extend existing premium',
  });
  await call('premium-status-after', 'a', 'GET /premium/status');

  await call('admin-player-level', 'd', 'POST /admin/player/level', { level: 25 });
  await call('admin-set-skill-level', 'd', 'POST /admin/set-skill-level', {
    skillType: 'mining',
    level: 25,
  });
  await call('admin-set-skill-levels', 'd', 'POST /admin/set-skill-levels', {
    skillTypes: ['melee', 'ranged', 'magic'],
    level: 25,
  });
  await call('admin-player-xp', 'd', 'POST /admin/player/xp', { amount: 5000 });
  const { stateUpdates } = await call('admin-player-attributes', 'd', 'POST /admin/player/attributes', {
    attributePoints: 10,
    attributes: { vitality: 20, strength: 18 },
  });
  await call('admin-tokens-grant', 'd', 'POST /admin/tokens/grant', { amount: 50 });

  // ── 3. Item admin routes ────────────────────────────────────────────────

  const allItems = await call('admin-items-templates-all', 'd', 'GET /admin/items/templates');
  const filtered = await call('admin-items-templates-filtered', 'd', 'GET /admin/items/templates?search=Potion&type=consumable');

  const stackableTemplate = filtered.templates.find(t => t.stackable) ?? await db.itemTemplate.findFirstOrThrow({ where: { stackable: true } });
  const gearTemplate = allItems?.templates?.find(
    (t) => !t.stackable && (t.itemType === 'weapon' || t.itemType === 'armor'),
  );
  if (!gearTemplate) {
    throw new Error('Expected a non-stackable weapon or armor template from GET /admin/items/templates');
  }

  await call('admin-items-grant-stackable', 'd', 'POST /admin/items/grant', {
    templateId: stackableTemplate.id,
    rarity: 'common',
    quantity: 5,
  });
  await call('admin-items-grant-gear', 'd', 'POST /admin/items/grant', {
    templateId: gearTemplate.id,
    rarity: 'rare',
    quantity: 2,
  });

  // ── 4. World admin routes ───────────────────────────────────────────────

  await call('admin-zones-list', 'd', 'GET /admin/zones');
  await call('admin-zones-discover-all', 'd', 'POST /admin/zones/discover-all');
  await call('admin-zones-teleport-town', 'd', 'POST /admin/zones/teleport', {
    zoneId: d.homeTownId,
  });
  await call('admin-zones-teleport-return', 'd', 'POST /admin/zones/teleport', {
    zoneId: d.currentZoneId,
  });

  await call('admin-mob-families-all', 'd', 'GET /admin/mob-families');
  const zoneFamiliesRes = await call(
    'admin-mob-families-zone',
    'd',
    `GET /admin/mob-families?zoneId=${d.currentZoneId}`,
  );
  const zoneFamily = zoneFamiliesRes?.families?.[0];
  if (!zoneFamily) {
    throw new Error('Expected at least one mob family in admin current zone');
  }

  // Synthetic families with no members or only a roaming mob.
  const emptyFamily = await db.mobFamily.create({
    data: {
      name: 'Parity Empty Family',
      siteNounSmall: 'Den',
      siteNounMedium: 'Lair',
      siteNounLarge: 'Citadel',
    },
  });
  await call('admin-encounter-spawn-no-members', 'd', 'POST /admin/encounter/spawn', {
    mobFamilyId: emptyFamily.id,
    zoneId: d.currentZoneId,
    size: 'small',
  });
  await db.mobFamily.delete({ where: { id: emptyFamily.id } });

  const nonEncounterMob = await db.mobTemplate.findFirst({
    where: { seasonId: null },
    select: { id: true },
  });
  if (!nonEncounterMob) {
    throw new Error('Expected a permanent-realm mobTemplate for non-encounter role check');
  }
  const nonEncounterFamily = await db.mobFamily.create({
    data: {
      name: 'Parity NonEncounter Family',
      siteNounSmall: 'Den',
      siteNounMedium: 'Lair',
      siteNounLarge: 'Citadel',
    },
  });
  await db.mobFamilyMember.create({
    data: {
      mobFamilyId: nonEncounterFamily.id,
      mobTemplateId: nonEncounterMob.id,
      role: 'roaming',
    },
  });
  await call('admin-encounter-spawn-no-encounter-members', 'd', 'POST /admin/encounter/spawn', {
    mobFamilyId: nonEncounterFamily.id,
    zoneId: d.currentZoneId,
    size: 'small',
  });
  await db.mobFamily.delete({ where: { id: nonEncounterFamily.id } });

  await call('admin-encounter-spawn-success', 'd', 'POST /admin/encounter/spawn', {
    mobFamilyId: zoneFamily.id,
    zoneId: d.currentZoneId,
    size: 'medium',
  });

  await call('admin-resource-nodes-all', 'd', 'GET /admin/resource-nodes');
  const zoneNodesRes = await call(
    'admin-resource-nodes-zone',
    'd',
    `GET /admin/resource-nodes?zoneId=${d.currentZoneId}`,
  );
  const zoneNode = zoneNodesRes?.nodes?.[0];
  if (!zoneNode) {
    throw new Error('Expected at least one resource node in admin current zone');
  }
  await call('admin-resource-nodes-spawn', 'd', 'POST /admin/resource-nodes/spawn', {
    resourceNodeId: zoneNode.id,
    capacity: 25,
  });

  // ── 5. Event & boss admin routes ────────────────────────────────────────

  await call('admin-events-templates', 'd', 'GET /admin/events/templates');
  await call('admin-events-active-initial', 'd', 'GET /admin/events/active');
  await call('admin-events-spawn-invalid-template', 'd', 'POST /admin/events/spawn', {
    templateIndex: 9999,
    zoneId: d.currentZoneId,
    durationHours: 2,
  });

  const spawnedEvent1 = await call('admin-events-spawn-1', 'd', 'POST /admin/events/spawn', {
    templateIndex: 0,
    zoneId: d.currentZoneId,
    durationHours: 2,
  });
  if (!spawnedEvent1?.event?.id) {
    throw new Error('Expected event id from POST /admin/events/spawn');
  }

  // Same effectType in same zone -> SLOT_CONFLICT
  await call('admin-events-spawn-duplicate-effect-conflict', 'd', 'POST /admin/events/spawn', {
    templateIndex: 0,
    zoneId: d.currentZoneId,
    durationHours: 2,
  });

  // Second distinct effectType in same zone (hits MAX_ZONE_EVENTS = 2)
  const spawnedEvent2 = await call('admin-events-spawn-2', 'd', 'POST /admin/events/spawn', {
    templateIndex: 2,
    zoneId: d.currentZoneId,
    durationHours: 2,
  });
  if (!spawnedEvent2?.event?.id) {
    throw new Error('Expected second event id from POST /admin/events/spawn');
  }

  // Third event in same zone -> SLOT_CONFLICT (zone cap)
  await call('admin-events-spawn-zone-cap-conflict', 'd', 'POST /admin/events/spawn', {
    templateIndex: 6,
    zoneId: d.currentZoneId,
    durationHours: 2,
  });

  await call('admin-events-active-listed', 'd', 'GET /admin/events/active');
  await call('admin-events-cancel-missing', 'd', `POST /admin/events/${missing}/cancel`);

  const mobsRes = await call('admin-mobs-list', 'd', 'GET /admin/mobs');
  const bossMob = mobsRes?.mobs?.find((m) => m.bossBaseHp !== null) ?? mobsRes?.mobs?.[0];
  if (!bossMob) {
    throw new Error('Expected at least one mob from GET /admin/mobs');
  }

  // Zone already has 2 active events -> boss spawn hits SLOT_CONFLICT
  await call('admin-boss-spawn-slot-conflict', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: bossMob.id,
    zoneId: d.currentZoneId,
  });

  await call('admin-events-cancel-1', 'd', `POST /admin/events/${spawnedEvent1.event.id}/cancel`);
  await call('admin-events-cancel-2', 'd', `POST /admin/events/${spawnedEvent2.event.id}/cancel`);

  const spawnedBoss = await call('admin-boss-spawn-success', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: bossMob.id,
    zoneId: d.currentZoneId,
  });
  if (!spawnedBoss?.event?.id) {
    throw new Error('Expected boss event id from POST /admin/boss/spawn');
  }

  // Cancel boss event also expires its BossEncounter
  await call('admin-events-cancel-boss', 'd', `POST /admin/events/${spawnedBoss.event.id}/cancel`);

  // ── 6. Guild treasury & expedition admin routes ─────────────────────────

  await call('admin-guild-treasury-no-guild', 'd', 'POST /admin/guild/treasury', { amount: 1000 });
  await call('admin-expedition-reset-no-guild', 'd', 'POST /admin/expedition/reset-cooldowns');
  await call('admin-expedition-fill-no-guild', 'd', 'POST /admin/expedition/fill');

  const guild = await db.guild.create({
    data: {
      name: 'Admin Parity Guild',
      tag: 'APG',
      leaderId: d.id,
      treasuryTurns: 1000,
    },
  });
  await db.guildMember.createMany({
    data: [
      { guildId: guild.id, playerId: d.id, role: 'leader' },
      { guildId: guild.id, playerId: a.id, role: 'member' },
    ],
  });

  await call('admin-guild-treasury-grant', 'd', 'POST /admin/guild/treasury', { amount: 5000 });
  await call('admin-expedition-fill-none', 'd', 'POST /admin/expedition/fill');

  // Abbreviated cooldown history without the completed rooms.
  await db.guildExpedition.create({
    data: {
      guildId: guild.id,
      launchedBy: d.id,
      tier: 1,
      status: 'completed',
      currentRoom: 5,
      totalRooms: 5,
      roomDefinitions: [],
      completedAt: new Date(now.getTime() - 60 * 60 * 1000),
    },
  });
  await call('admin-expedition-reset-cooldowns', 'd', 'POST /admin/expedition/reset-cooldowns');

  // Recruitment only tests filling the party. Leave the room list empty.
  const recruitingExpedition = await db.guildExpedition.create({
    data: {
      guildId: guild.id,
      launchedBy: d.id,
      tier: 1,
      status: 'recruiting',
      currentRoom: 1,
      totalRooms: 5,
      roomDefinitions: [],
    },
  });
  await db.guildExpeditionMember.create({
    data: {
      expeditionId: recruitingExpedition.id,
      // This actor has just raised vitality and all three combat skills.
      playerId: d.id,
      currentHp: stateUpdates.hp.maxHp, maxHp: stateUpdates.hp.maxHp,
      currentStamina: stateUpdates.resources.stamina.max, maxStamina: stateUpdates.resources.stamina.max,
      currentMana: stateUpdates.resources.mana.max, maxMana: stateUpdates.resources.mana.max,
    },
  });

  // Temporarily remove every stackable health potion from the bot supply pool.
  const potions = await db.itemTemplate.findMany({
    where: { itemType: 'consumable', name: { contains: 'Health Potion', mode: 'insensitive' }, stackable: true },
    select: { id: true },
  })
  const potionIds = { id: { in: potions.map(p => p.id) } }
  await db.itemTemplate.updateMany({ where: potionIds, data: { stackable: false } })
  await call('admin-expedition-invalid-bot-supplies', 'd', 'POST /admin/expedition/fill')
  await db.itemTemplate.updateMany({ where: potionIds, data: { stackable: true } })
  await call('admin-expedition-fill-bots', 'd', 'POST /admin/expedition/fill');
  await call('admin-expedition-fill-already-full', 'd', 'POST /admin/expedition/fill');

  // ── 7. Diagnostics & analytics admin routes ─────────────────────────────

  await call('admin-scheduler-status', 'd', 'GET /admin/scheduler-status');
  await call('admin-analytics-balance-default', 'd', 'GET /admin/analytics/balance');
  await call('admin-analytics-balance-24h', 'd', 'GET /admin/analytics/balance?period=24h');

  await db.apiLatencySnapshot.create({
    data: {
      bucketStart: new Date(now.getTime() - 5 * 60 * 1000),
      bucketSizeSeconds: 60,
      action: 'combat.start',
      method: 'POST',
      route: '/api/v1/combat/start',
      requestCount: 4,
      successCount: 4,
      clientErrorCount: 0,
      serverErrorCount: 0,
      avgMs: 22.5,
      minMs: 10,
      maxMs: 40,
      p50Ms: 20,
      p75Ms: 28,
      p90Ms: 35,
      p95Ms: 38,
      p99Ms: 40,
      durationHistogram: {
        upperBoundsMs: [25, 50, 100, 200, 400, 800, 1600, 3200, 6400, 12800, null],
        counts: [3, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0],
      },
      activeConnections: 2,
      connectedPlayers: 2,
      eventLoopLagMs: 1.2,
      memoryUsageMb: 128.5,
    },
  });

  await call('admin-analytics-latency-default', 'd', 'GET /admin/analytics/latency');
  await call(
    'admin-analytics-latency-filtered',
    'd',
    'GET /admin/analytics/latency?period=24h&action=combat.start',
  );
  await call('admin-analytics-latency-actions', 'd', 'GET /admin/analytics/latency/actions?period=24h');
}
