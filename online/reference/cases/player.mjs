export default async function ({ db, users, call, now, missing }) {
  const { a, b, c } = users

  // --- Profile, Title, Premium Entitlement, Stale Encounter Lockout ---
  await call('profile-initial', 'a', 'GET /player')

  await db.account.update({
    where: { id: a.accountId },
    data: { isPremium: true, premiumExpiresAt: new Date(now.getTime() + 30 * 86400_000) },
  })
  await db.player.update({
    where: { id: a.id },
    data: { activeTitle: 'combat_kills_500' },
  })
  await call('profile-entitled-title', 'a', 'GET /player')

  const otherZone = await db.zone.findFirstOrThrow({
    where: { id: { not: b.currentZoneId } },
    select: { id: true },
  })
  const mobFamily = await db.mobFamily.findFirstOrThrow({ select: { id: true } })
  const staleSite = await db.encounterSite.create({
    data: {
      playerId: b.id,
      zoneId: otherZone.id,
      mobFamilyId: mobFamily.id,
      name: 'Stale Site',
      size: 'small',
      mobs: [],
    },
    select: { id: true },
  })
  await db.player.update({
    where: { id: b.id },
    data: { activeEncounterSiteId: staleSite.id },
  })
  await call('profile-clears-stale-site', 'b', 'GET /player')

  // --- Skills ---
  await call('skills-initial', 'a', 'GET /player/skills')
  await db.playerSkill.updateMany({
    where: { playerId: b.id, skillType: 'melee' },
    data: { dailyXpGained: 500, lastXpResetAt: new Date(now.getTime() - 2 * 86400_000) },
  })
  await call('skills-stale-daily-cap', 'b', 'GET /player/skills')

  // --- Attributes ---
  await call('attributes-initial', 'a', 'GET /player/attributes')
  await call('attributes-invalid-type', 'a', 'POST /player/attributes', { attribute: 'charisma', points: 1 })
  await call('attributes-zero-points', 'a', 'POST /player/attributes', { attribute: 'strength', points: 0 })
  await db.player.update({ where: { id: a.id }, data: { attributePoints: 0 } })
  await call('attributes-insufficient-none', 'a', 'POST /player/attributes', { attribute: 'strength', points: 1 })

  await db.player.update({
    where: { id: a.id },
    data: { attributePoints: 4 },
  })
  await call('attributes-allocate-strength', 'a', 'POST /player/attributes', { attribute: 'strength', points: 3 })
  await call('attributes-allocate-default-one', 'a', 'POST /player/attributes', { attribute: 'vitality' })
  await call('attributes-insufficient-after-spend', 'a', 'POST /player/attributes', { attribute: 'luck', points: 1 })

  // --- Settings & Home Town ---
  await call('settings-empty', 'a', 'PATCH /player/settings', {})
  await call('settings-bad-combat-speed', 'a', 'PATCH /player/settings', { combatLogSpeedMs: 150 })
  await call('settings-bad-explore-speed', 'a', 'PATCH /player/settings', { explorationSpeedMs: 250 })
  await call('settings-bad-explore-turns', 'a', 'PATCH /player/settings', { defaultExploreTurns: 55 })
  await call('settings-bad-heal-percent', 'a', 'PATCH /player/settings', { quickRestHealPercent: 30 })
  await call('settings-hometown-not-in-zone', 'a', 'PATCH /player/settings', { homeTownId: a.homeTownId })
  await call('settings-hometown-not-a-town', 'a', 'PATCH /player/settings', { homeTownId: a.currentZoneId })

  await call('settings-update-prefs', 'a', 'PATCH /player/settings', {
    combatLogSpeedMs: 300,
    explorationSpeedMs: 500,
    autoSkipKnownCombat: true,
    defaultExploreTurns: 200,
    quickRestHealPercent: 75,
    defaultRefiningMax: true,
    lowHpWarning: false,
    confirmRarity: 'rare',
    lootRevealRarity: 'epic',
    forgeConfirmRarity: 'legendary',
    showNpcDialogue: false,
    showItemFlavourText: false,
    showBestiaryLore: false,
    notifyPvpAttack: false,
    notifyTurnBankFull: true,
  })

  await db.player.update({
    where: { id: a.id },
    data: { currentZoneId: a.homeTownId },
  })
  await call('settings-hometown-success', 'a', 'PATCH /player/settings', { homeTownId: a.homeTownId })
  await db.player.update({
    where: { id: a.id },
    data: { currentZoneId: a.currentZoneId },
  })

  // --- Tutorial Branches ---
  await call('tutorial-already-skipped-advance', 'a', 'PATCH /player/tutorial', { step: 0 })
  await call('tutorial-already-skipped-jump', 'a', 'PATCH /player/tutorial', { step: 2 })

  await db.player.update({ where: { id: a.id }, data: { tutorialStep: 0 } })
  await call('tutorial-invalid-jump', 'a', 'PATCH /player/tutorial', { step: 2 })
  for (let step = 1; step <= 13; step++) {
    await call(`tutorial-step-${step}`, 'a', 'PATCH /player/tutorial', { step })
  }
  await call('tutorial-after-complete-skip', 'a', 'PATCH /player/tutorial', { step: -1 })

  await db.player.update({ where: { id: b.id }, data: { tutorialStep: 0 } })
  await call('tutorial-skip-from-zero', 'b', 'PATCH /player/tutorial', { step: -1 })
  await call('tutorial-skip-again', 'b', 'PATCH /player/tutorial', { step: -1 })

  // --- Starter Weapon ---
  await call('starter-weapon-invalid-type', 'a', 'POST /player/starter-weapon', { weaponType: 'axe' })
  await call('starter-weapon-melee', 'a', 'POST /player/starter-weapon', { weaponType: 'melee' })
  await call('starter-weapon-already-claimed', 'a', 'POST /player/starter-weapon', { weaponType: 'ranged' })
  await call('starter-weapon-ranged', 'b', 'POST /player/starter-weapon', { weaponType: 'ranged' })
  await call('starter-weapon-magic', 'c', 'POST /player/starter-weapon', { weaponType: 'magic' })

  // --- Buffs ---
  await call('buffs-empty', 'a', 'GET /player/buffs')
  let buffShopItem = await db.shopItem.findFirst({
    where: { buffType: { not: null } },
    select: { id: true, buffType: true, buffValue: true, buffUses: true },
  })
  if (!buffShopItem) {
    buffShopItem = await db.shopItem.create({
      data: {
        key: 'test_combat_power_scroll',
        name: 'Combat Power Scroll',
        description: 'Boosts combat damage for testing.',
        cost: 100,
        category: 'buff',
        buffType: 'combat_damage',
        buffValue: 0.15,
        buffUses: 5,
      },
      select: { id: true, buffType: true, buffValue: true, buffUses: true },
    })
  }
  await db.playerBuff.upsert({
    where: { playerId_buffType: { playerId: a.id, buffType: buffShopItem.buffType } },
    update: { remainingUses: buffShopItem.buffUses ?? 3, bonusValue: buffShopItem.buffValue ?? 0.15 },
    create: {
      playerId: a.id,
      buffType: buffShopItem.buffType,
      remainingUses: buffShopItem.buffUses ?? 3,
      bonusValue: buffShopItem.buffValue ?? 0.15,
      shopItemId: buffShopItem.id,
    },
  })
  await call('buffs-active', 'a', 'GET /player/buffs')

  // --- Equipment ---
  await call('equipment-list', 'a', 'GET /player/equipment')

  // --- Skill Points ---
  await call('skillpoints-initial', 'a', 'GET /skillpoints')
  await call('skillpoints-node-not-found', 'a', 'POST /skillpoints/allocate', { nodeId: missing })
  await call('skillpoints-prereq-not-met', 'a', 'POST /skillpoints/allocate', { nodeId: 'melee_cleave' })
  await call('skillpoints-allocate-t1', 'a', 'POST /skillpoints/allocate', { nodeId: 'melee_power_strike' })
  await call('skillpoints-already-allocated', 'a', 'POST /skillpoints/allocate', { nodeId: 'melee_power_strike' })
  await call('skillpoints-allocate-t2', 'a', 'POST /skillpoints/allocate', { nodeId: 'melee_cleave' })
  await call('skillpoints-skill-gate-not-met', 'a', 'POST /skillpoints/allocate', { nodeId: 'melee_devastating_blow' })

  await db.playerSkill.updateMany({ where: { playerId: c.id }, data: { level: 1 } })
  await call('skillpoints-spend-all-c', 'c', 'POST /skillpoints/allocate', { nodeId: 'melee_power_strike' })
  await call('skillpoints-insufficient-c', 'c', 'POST /skillpoints/allocate', { nodeId: 'melee_rending_slash' })

  await call('skillpoints-respec-nothing', 'b', 'POST /skillpoints/respec')
  await call('skillpoints-respec-insufficient-turns', 'a', 'POST /skillpoints/respec')
  await db.turnBank.update({
    where: { playerId: a.id },
    data: { currentTurns: 60000, lastRegenAt: now, regenProgress: 0 },
  })
  await call('skillpoints-respec-success', 'a', 'POST /skillpoints/respec')

  // --- Turns & Entitlements ---
  await call('turns-premium-active', 'a', 'GET /turns')
  await db.account.update({
    where: { id: b.accountId },
    data: { isPremium: true, premiumExpiresAt: new Date(now.getTime() - 86400_000) },
  })
  await call('turns-premium-expired', 'b', 'GET /turns')
  await call('turns-free', 'c', 'GET /turns')

  // --- Game Bootstrap ---
  await call('game-bootstrap', 'a', 'GET /game/bootstrap')
}
