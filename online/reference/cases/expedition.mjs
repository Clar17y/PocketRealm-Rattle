export default async function ({ db, users, call, race, now, missing }) {
  const { a, b, c, d } = users;

  async function setTurns(player, currentTurns) {
    await db.turnBank.update({ where: { playerId: player.id }, data: { currentTurns } });
  }

  async function setLevel(player, characterLevel) {
    await db.player.update({ where: { id: player.id }, data: { characterLevel } });
  }

  async function setZone(player, zoneId) {
    await db.player.update({ where: { id: player.id }, data: { currentZoneId: zoneId } });
  }

  async function setRecovering(player, isRecovering) {
    await db.player.update({ where: { id: player.id }, data: { isRecovering } });
  }

  async function setTokens(player, expeditionTokens) {
    await db.player.update({ where: { id: player.id }, data: { expeditionTokens } });
  }

  async function setGuildTreasury(guildId, treasuryTurns) {
    await db.guild.update({ where: { id: guildId }, data: { treasuryTurns } });
  }

  // ── 1. No-guild baseline & Expedition shop ───────────────────────────────

  await call('expedition-cooldowns-no-guild', 'a', 'GET /expedition/cooldowns');
  await call('expedition-active-no-guild', 'a', 'GET /expedition/active');
  await call('expedition-history-no-guild', 'a', 'GET /expedition/history?page=1&pageSize=10');
  await call('expedition-launch-no-guild-refusal', 'a', 'POST /expedition/launch', { tier: 1 });
  await call('expedition-get-missing-refusal', 'a', `GET /expedition/${missing}`);

  await call('expedition-shop-list', 'a', 'GET /expedition/shop');
  await call('expedition-shop-invalid-item-refusal', 'a', 'POST /expedition/shop/purchase', {
    itemId: 'nonexistent_item',
  });
  await call('expedition-shop-insufficient-tokens-refusal', 'a', 'POST /expedition/shop/purchase', {
    itemId: 'vanguard_gloves',
  });

  await setTokens(a, 200);
  await call('expedition-shop-not-in-town-refusal', 'a', 'POST /expedition/shop/purchase', {
    itemId: 'vanguard_gloves',
  });

  await setZone(a, a.homeTownId);
  const weapon = await db.itemTemplate.findFirstOrThrow({ where: { itemType: 'weapon' } })
  const packed = await db.item.createManyAndReturn({
    data: Array.from({ length: 24 }, () => ({ ownerId: a.id,
      templateId: weapon.id })),
    select: { id: true },
  })
  await call('expedition-shop-full', 'a', 'POST /expedition/shop/purchase', { itemId: 'vanguard_gloves' })
  await db.item.deleteMany({ where: { id: { in: packed.map(x => x.id) } } })
  await call('expedition-shop-missing-template', 'a', 'POST /expedition/shop/purchase', {
    itemId: 'vanguard_gloves',
  });
  // 49b2bb4e advertises this item but its seed omits the corresponding template.
  await db.itemTemplate.create({ data: {
    name: 'Vanguard Gauntlets', itemType: 'armor', slot: 'gloves', setId: 'vanguard',
    baseStats: { defence: 8, maxHp: 20 },
  } });
  await call('expedition-shop-purchase-success', 'a', 'POST /expedition/shop/purchase', {
    itemId: 'vanguard_gloves',
  });
  await setZone(a, b.currentZoneId);

  // ── 2. Guild fixture, cooldowns & launch lifecycle ───────────────────────

  const guild = await db.guild.create({
    data: {
      name: 'Expedition Vanguard',
      tag: 'EXPV',
      leaderId: a.id,
      treasuryTurns: 0,
    },
  });
  await db.guildMember.createMany({
    data: [
      { guildId: guild.id, playerId: a.id, role: 'leader' },
      { guildId: guild.id, playerId: b.id, role: 'officer' },
      { guildId: guild.id, playerId: c.id, role: 'member' },
    ],
  });

  await call('expedition-cooldowns-empty', 'a', 'GET /expedition/cooldowns');
  await call('expedition-active-empty', 'a', 'GET /expedition/active');

  await call('expedition-launch-member-refusal', 'c', 'POST /expedition/launch', { tier: 1 });
  await call('expedition-launch-insufficient-treasury-refusal', 'a', 'POST /expedition/launch', { tier: 1 });

  await setGuildTreasury(guild.id, 200000);

  // Weekly cooldown refusal
  const weeklyCd = await db.expeditionCooldown.create({
    data: {
      playerId: a.id,
      tier: 1,
      expiresAt: new Date(now.getTime() + 24 * 60 * 60 * 1000),
    },
  });
  await call('expedition-launch-weekly-cooldown-refusal', 'a', 'POST /expedition/launch', { tier: 1 });
  await db.expeditionCooldown.delete({ where: { id: weeklyCd.id } });

  // Between-expedition cooldown refusal
  const recentCompleted = await db.guildExpedition.create({
    data: {
      guildId: guild.id,
      tier: 1,
      status: 'completed',
      currentRoom: 4,
      totalRooms: 5,
      roomDefinitions: [],
      launchedBy: a.id,
      completedAt: new Date(now.getTime() - 60_000),
    },
  });
  await call('expedition-launch-between-cooldown-refusal', 'a', 'POST /expedition/launch', { tier: 1 });
  await db.guildExpedition.delete({ where: { id: recentCompleted.id } });

  const launch1 = await call('expedition-launch-t1', 'a', 'POST /expedition/launch', { tier: 1 });
  const exp1Id = launch1?.expedition?.id;
  if (!exp1Id) {
    throw new Error(`Expected expedition.id from POST /expedition/launch, got: ${JSON.stringify(launch1)}`);
  }

  await call('expedition-launch-active-exists-refusal', 'b', 'POST /expedition/launch', { tier: 1 });
  await call('expedition-active-recruiting', 'a', 'GET /expedition/active');
  await call('expedition-cooldowns-has-active', 'a', 'GET /expedition/cooldowns');
  await call('expedition-get-recruiting', 'a', `GET /expedition/${exp1Id}`);
  await call('expedition-get-nonmember-refusal', 'd', `GET /expedition/${exp1Id}`);

  // ── 3. Recruiting phase: signup refusals, race, force-start ──────────────

  await call('expedition-force-start-no-participants-refusal', 'a', `POST /expedition/${exp1Id}/force-start`);
  await call('expedition-signup-missing-refusal', 'a', `POST /expedition/${missing}/signup`);
  await call('expedition-signup-wrong-guild-refusal', 'd', `POST /expedition/${exp1Id}/signup`);

  await setLevel(c, 5);
  await call('expedition-signup-level-too-low-refusal', 'c', `POST /expedition/${exp1Id}/signup`);
  await setLevel(c, 20);

  await setRecovering(c, true);
  await call('expedition-signup-recovering-refusal', 'c', `POST /expedition/${exp1Id}/signup`);
  await setRecovering(c, false);

  await setTurns(c, 0);
  await call('expedition-signup-insufficient-turns-refusal', 'c', `POST /expedition/${exp1Id}/signup`);
  await setTurns(c, 10000);

  // Concurrent signup race
  await race('expedition-signup-concurrent-ab', [
    ['a', `POST /expedition/${exp1Id}/signup`],
    ['b', `POST /expedition/${exp1Id}/signup`],
  ]);
  await call('expedition-signup-c', 'c', `POST /expedition/${exp1Id}/signup`);
  await call('expedition-signup-duplicate-refusal', 'a', `POST /expedition/${exp1Id}/signup`);

  // In-progress-only routes fail while recruiting
  await call('expedition-target-recruiting-refusal', 'a', `PATCH /expedition/${exp1Id}/target`, {
    targetMobId: null,
  });
  await call('expedition-heal-target-recruiting-refusal', 'a', `PATCH /expedition/${exp1Id}/heal-target`, {
    healTargetPlayerId: null,
  });
  await call('expedition-recover-recruiting-refusal', 'a', `POST /expedition/${exp1Id}/recover`);
  await call('expedition-force-round-recruiting-refusal', 'a', `POST /expedition/${exp1Id}/force-round`);
  await call('expedition-auto-resolve-recruiting-refusal', 'a', `POST /expedition/${exp1Id}/auto-resolve`);

  await call('expedition-force-start-member-refusal', 'c', `POST /expedition/${exp1Id}/force-start`);
  await call('expedition-force-start-nonmember-refusal', 'd', `POST /expedition/${exp1Id}/force-start`);
  await call('expedition-force-start-success', 'a', `POST /expedition/${exp1Id}/force-start`);

  await call('expedition-force-start-already-started-refusal', 'a', `POST /expedition/${exp1Id}/force-start`);
  await call('expedition-signup-in-progress-refusal', 'a', `POST /expedition/${exp1Id}/signup`);

  // ── 4. Combat phase: target, heal-target, recover, force-round, abandon ──

  const exp1Row = await db.guildExpedition.findUnique({
    where: { id: exp1Id },
    select: { roomDefinitions: true, currentRoom: true, nextRoundAt: true },
  });
  const rooms = Array.isArray(exp1Row?.roomDefinitions) ? exp1Row.roomDefinitions : [];
  const firstMobId = rooms[exp1Row?.currentRoom ?? 0]?.mobs?.[0]?.id;
  if (!firstMobId) {
    throw new Error('Expected at least one mob in room 0 of launched expedition');
  }

  await call('expedition-target-invalid-mob-refusal', 'a', `PATCH /expedition/${exp1Id}/target`, {
    targetMobId: 'nonexistent-mob-id',
  });
  await call('expedition-target-nonmember-refusal', 'd', `PATCH /expedition/${exp1Id}/target`, {
    targetMobId: firstMobId,
  });
  await call('expedition-target-set', 'a', `PATCH /expedition/${exp1Id}/target`, {
    targetMobId: firstMobId,
  });
  await call('expedition-target-clear', 'a', `PATCH /expedition/${exp1Id}/target`, {
    targetMobId: null,
  });

  await call('expedition-heal-target-outsider', 'd', `PATCH /expedition/${exp1Id}/heal-target`,
    { healTargetPlayerId: b.id })
  await call('expedition-recover-outsider', 'd', `POST /expedition/${exp1Id}/recover`)
  await call('expedition-target-unknown', 'a', `PATCH /expedition/${missing}/target`, { targetMobId: null })
  await call('expedition-heal-unknown', 'a', `PATCH /expedition/${missing}/heal-target`, { healTargetPlayerId: null })
  await call('expedition-heal-target-invalid-refusal', 'a', `PATCH /expedition/${exp1Id}/heal-target`, {
    healTargetPlayerId: d.id,
  });
  await call('expedition-heal-target-set', 'a', `PATCH /expedition/${exp1Id}/heal-target`, {
    healTargetPlayerId: b.id,
  });

  await call('expedition-recover-not-ko-refusal', 'a', `POST /expedition/${exp1Id}/recover`);

  // Simulate KO between rounds (roundNumber === 0)
  await db.guildExpeditionMember.update({
    where: { expeditionId_playerId: { expeditionId: exp1Id, playerId: c.id } },
    data: { isKnockedOut: true, currentHp: 0 },
  });
  await call('expedition-target-knocked-out-refusal', 'c', `PATCH /expedition/${exp1Id}/target`, {
    targetMobId: firstMobId,
  });
  await call('expedition-heal-target-ko-player-refusal', 'a', `PATCH /expedition/${exp1Id}/heal-target`, {
    healTargetPlayerId: c.id,
  });
  await call('expedition-heal-while-ko', 'c', `PATCH /expedition/${exp1Id}/heal-target`, { healTargetPlayerId: a.id })
  await setTurns(c, 0)
  await call('expedition-recover-no-turns', 'c', `POST /expedition/${exp1Id}/recover`)
  await setTurns(c, 10000)
  await call('expedition-recover-ko-success', 'c', `POST /expedition/${exp1Id}/recover`);

  // A stale room cursor should fail both paths before any combat is applied.
  await db.guildExpedition.update({ where: { id: exp1Id }, data: { currentRoom: rooms.length } })
  await call('expedition-no-room-target', 'a', `PATCH /expedition/${exp1Id}/target`, { targetMobId: firstMobId })
  await call('expedition-no-room-auto', 'a', `POST /expedition/${exp1Id}/auto-resolve`)
  await db.guildExpedition.update({ where: { id: exp1Id }, data: { currentRoom: exp1Row.currentRoom, nextRoundAt: exp1Row.nextRoundAt } })

  // Force round
  await call('expedition-force-round-member-refusal', 'c', `POST /expedition/${exp1Id}/force-round`);
  await call('expedition-force-round-nonmember-refusal', 'd', `POST /expedition/${exp1Id}/force-round`);
  await call('expedition-force-round-success', 'a', `POST /expedition/${exp1Id}/force-round`);

  // Auto-resolve blocked once roundNumber > 0; recover blocked mid-room
  await call('expedition-auto-resolve-round-in-progress-refusal', 'a', `POST /expedition/${exp1Id}/auto-resolve`);
  await db.guildExpeditionMember.update({
    where: { expeditionId_playerId: { expeditionId: exp1Id, playerId: c.id } },
    data: { isKnockedOut: true, currentHp: 0 },
  });
  await call('expedition-recover-room-in-progress-refusal', 'c', `POST /expedition/${exp1Id}/recover`);
  await db.guildExpeditionMember.update({
    where: { expeditionId_playerId: { expeditionId: exp1Id, playerId: c.id } },
    data: { isKnockedOut: false },
  });

  // Abandon
  await call('expedition-abandon-member-refusal', 'c', `POST /expedition/${exp1Id}/abandon`);
  await call('expedition-abandon-nonmember-refusal', 'd', `POST /expedition/${exp1Id}/abandon`);
  await call('expedition-abandon-success', 'a', `POST /expedition/${exp1Id}/abandon`);
  await call('expedition-abandon-not-active-refusal', 'a', `POST /expedition/${exp1Id}/abandon`);

  // ── 5. History, cooldowns & auto-resolve on second expedition ────────────

  await call('expedition-history-after-abandon', 'a', 'GET /expedition/history?page=1&pageSize=10');
  await call('expedition-cooldowns-after-abandon', 'a', 'GET /expedition/cooldowns');
  await call('expedition-get-failed', 'a', `GET /expedition/${exp1Id}`);

  // Age exp1 past between-cooldown and clear player cooldowns to launch exp2
  await db.guildExpedition.update({
    where: { id: exp1Id },
    data: { completedAt: new Date(now.getTime() - 24 * 60 * 60 * 1000) },
  });
  await db.expeditionCooldown.deleteMany({ where: { playerId: { in: [a.id, b.id, c.id] } } });

  const launch2 = await call('expedition-launch-t1-second', 'b', 'POST /expedition/launch', { tier: 1 });
  const exp2Id = launch2?.expedition?.id;
  if (!exp2Id) {
    throw new Error(`Expected expedition.id from second POST /expedition/launch, got: ${JSON.stringify(launch2)}`);
  }

  await call('expedition-signup-2-a', 'a', `POST /expedition/${exp2Id}/signup`);
  await call('expedition-signup-2-b', 'b', `POST /expedition/${exp2Id}/signup`);
  await call('expedition-signup-2-c', 'c', `POST /expedition/${exp2Id}/signup`);
  await call('expedition-force-start-2-officer', 'b', `POST /expedition/${exp2Id}/force-start`);

  await call('expedition-auto-resolve-member-refusal', 'c', `POST /expedition/${exp2Id}/auto-resolve`);
  await call('expedition-auto-resolve-nonmember-refusal', 'd', `POST /expedition/${exp2Id}/auto-resolve`);
  await call('expedition-auto-resolve-officer-success', 'b', `POST /expedition/${exp2Id}/auto-resolve`);
}
