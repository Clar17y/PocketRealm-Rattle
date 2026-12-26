export default async function ({ db, users, call, now, missing }) {
  // --- Setup helpers ---
  const findShopItem = (list, key) => {
    const item = list.items.find(i => i.key === key)
    if (!item) throw Error('Missing shop item ' + key)
    return item
  }
  const findTemplate = async (name) =>
    db.itemTemplate.findFirstOrThrow({ where: { name, seasonId: null } })

  const giveItem = async (playerId, templateName, quantity = 1, extra = {}) => {
    const tpl = await findTemplate(templateName)
    return db.item.create({
      data: {
        ownerId: playerId,
        templateId: tpl.id,
        rarity: 'common',
        quantity,
        maxDurability: tpl.maxDurability,
        currentDurability: tpl.maxDurability,
        ...extra,
      },
    })
  }

  // Fund user a with quest tokens and seed resettable state
  await db.playerQuestState.upsert({
    where: { playerId: users.a.id },
    create: {
      playerId: users.a.id,
      questTokens: 5000,
      lastDailyReset: now,
      lastWeeklyReset: now,
    },
    update: { questTokens: 5000 },
  })
  await db.playerQuestState.upsert({
    where: { playerId: users.b.id },
    create: {
      playerId: users.b.id,
      questTokens: 0,
      lastDailyReset: now,
      lastWeeklyReset: now,
    },
    update: { questTokens: 0 },
  })

  // --- Shop listing & general refusals ---
  const shopA = await call('shop-list', 'a', 'GET /shop')
  const attrReset = findShopItem(shopA, 'attribute_reset_scroll')
  const talentReset = findShopItem(shopA, 'talent_reset_scroll')
  const effReset = findShopItem(shopA, 'efficiency_reset_scroll')
  const forgeLuck = findShopItem(shopA, 'forge_luck_scroll')
  const xpBoost = findShopItem(shopA, 'xp_boost_scroll')
  const teleport = findShopItem(shopA, 'teleport_scroll')
  const hearthstone = findShopItem(shopA, 'hearthstone')
  const bestiaryTome = findShopItem(shopA, 'bestiary_tome')
  const recipeScroll = findShopItem(shopA, 'recipe_scroll')
  const contractReroll = findShopItem(shopA, 'guild_contract_reroll')
  const titleQuestmaster = findShopItem(shopA, 'title_questmaster')
  const titleHoarder = findShopItem(shopA, 'title_token_hoarder')

  await call('shop-missing-item', 'a', 'POST /shop/purchase/' + missing, {})
  await call('shop-insufficient-tokens', 'b', 'POST /shop/purchase/' + attrReset.id, {})

  // --- Shop: reset category ---
  await db.player.update({
    where: { id: users.a.id },
    data: { attributes: { strength: 5, dexterity: 3 } },
  })
  await call('shop-attr-reset', 'a', 'POST /shop/purchase/' + attrReset.id, {})
  await call('shop-weekly-limit', 'a', 'POST /shop/purchase/' + attrReset.id, {})

  await db.skillPointAllocation.upsert({
    where: { playerId: users.a.id },
    create: { playerId: users.a.id, allocations: { melee_1: 1 } },
    update: { allocations: { melee_1: 1 } },
  })
  await call('shop-talent-reset', 'a', 'POST /shop/purchase/' + talentReset.id, {})

  // Efficiency reset: active 12h window refusal, then expired window success
  await db.playerSkill.updateMany({
    where: { playerId: users.a.id },
    data: { lastXpResetAt: new Date(now.getTime() - 60_000), dailyXpGained: 100 },
  })
  await call('shop-eff-window-active', 'a', 'POST /shop/purchase/' + effReset.id, {})

  await db.playerSkill.updateMany({
    where: { playerId: users.a.id },
    data: { lastXpResetAt: new Date(now.getTime() - 13 * 3600 * 1000) },
  })
  await call('shop-eff-reset', 'a', 'POST /shop/purchase/' + effReset.id, {})

  // --- Shop: upgrade & buff categories ---
  await call('shop-forge-luck', 'a', 'POST /shop/purchase/' + forgeLuck.id, {})
  await call('shop-xp-boost', 'a', 'POST /shop/purchase/' + xpBoost.id, {})
  await call('shop-buff-active', 'a', 'POST /shop/purchase/' + xpBoost.id, {})

  // --- Shop: utility category ---
  // Teleport & hearthstone
  const undiscoveredZone = await db.zone.findFirstOrThrow({
    where: {
      seasonId: null,
      id: { notIn: [users.a.currentZoneId, users.a.homeTownId] },
    },
  })
  await call('shop-teleport-no-target', 'a', 'POST /shop/purchase/' + teleport.id, {})
  await call('shop-teleport-missing-zone', 'a', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: missing,
  })
  await call('shop-teleport-undiscovered', 'a', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: undiscoveredZone.id,
  })

  // Hearthstone to home town, then teleport back to Forest Edge
  const originZoneId = users.a.currentZoneId
  await call('shop-hearthstone', 'a', 'POST /shop/purchase/' + hearthstone.id, {})
  await call('shop-teleport', 'a', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: originZoneId,
  })

  // Recovering / expedition / over-encumbered travel locks
  await db.playerQuestState.update({
    where: { playerId: users.b.id },
    data: { questTokens: 200 },
  })
  await db.player.update({
    where: { id: users.b.id },
    data: { isRecovering: true },
  })
  await call('shop-teleport-recovering', 'b', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: users.b.homeTownId,
  })
  await call('shop-hearthstone-recovering', 'b', 'POST /shop/purchase/' + hearthstone.id, {})

  // Bestiary tome
  const mob = await db.mobTemplate.findFirstOrThrow({ where: { seasonId: null } })
  await call('shop-bestiary-no-target', 'a', 'POST /shop/purchase/' + bestiaryTome.id, {})
  await call('shop-bestiary-missing-mob', 'a', 'POST /shop/purchase/' + bestiaryTome.id, {
    targetMobTemplateId: missing,
  })
  await call('shop-bestiary-tome', 'a', 'POST /shop/purchase/' + bestiaryTome.id, {
    targetMobTemplateId: mob.id,
  })

  // Recipe scroll: learn one, and test NO_ELIGIBLE_RECIPES on user c
  await call('shop-recipe-scroll', 'a', 'POST /shop/purchase/' + recipeScroll.id, {})

  const soulboundRecipes = await db.craftingRecipe.findMany({
    where: { soulbound: true },
    select: { id: true },
  })
  await db.playerQuestState.upsert({
    where: { playerId: users.c.id },
    create: { playerId: users.c.id, questTokens: 200, lastDailyReset: now, lastWeeklyReset: now },
    update: { questTokens: 200 },
  })
  if (soulboundRecipes.length > 0) {
    await db.playerRecipe.createMany({
      data: soulboundRecipes.map(r => ({ playerId: users.c.id, recipeId: r.id })),
      skipDuplicates: true,
    })
  }
  await call('shop-recipe-none-eligible', 'c', 'POST /shop/purchase/' + recipeScroll.id, {})

  // Guild contract reroll: missing target, no guild role, invalid contract, then valid reroll
  await call('shop-contract-no-target', 'a', 'POST /shop/purchase/' + contractReroll.id, {})
  await call('shop-contract-no-guild', 'a', 'POST /shop/purchase/' + contractReroll.id, {
    targetContractId: missing,
  })

  const guild = await db.guild.create({
    data: {
      name: 'ShopTestGuild',
      tag: 'STG',
      leaderId: users.a.id,
      members: { create: { playerId: users.a.id, role: 'leader' } },
    },
  })
  const contract = await db.guildContract.create({
    data: {
      guildId: guild.id,
      contractKey: 'guild_kill_mobs',
      targetValue: 100,
      weekStartedAt: now,
      expiresAt: new Date(now.getTime() + 7 * 24 * 3600 * 1000),
      rewardGuildXp: 100,
      rewardTreasuryTurns: 200,
    },
  })
  await call('shop-contract-invalid', 'a', 'POST /shop/purchase/' + contractReroll.id, {
    targetContractId: missing,
  })
  await call('shop-contract-reroll', 'a', 'POST /shop/purchase/' + contractReroll.id, {
    targetContractId: contract.id,
  })

  // Expedition lock & over-encumbered on user c
  const exp = await db.guildExpedition.create({
    data: {
      guildId: guild.id,
      tier: 1,
      status: 'in_progress',
      totalRooms: 3,
      roomDefinitions: [],
      launchedBy: users.a.id,
      members: {
        create: {
          playerId: users.c.id,
          currentHp: 100,
          currentStamina: 50,
          currentMana: 50,
          maxHp: 100,
          maxStamina: 50,
          maxMana: 50,
        },
      },
    },
  })
  if (exp) {
    await call('shop-hearthstone-expedition', 'c', 'POST /shop/purchase/' + hearthstone.id, {})
  }

  // --- Shop: prestige category & lifetime limit ---
  await call('shop-title-questmaster', 'a', 'POST /shop/purchase/' + titleQuestmaster.id, {})
  await call('shop-lifetime-limit', 'a', 'POST /shop/purchase/' + titleQuestmaster.id, {})
  await call('shop-title-hoarder', 'a', 'POST /shop/purchase/' + titleHoarder.id, {})

  // --- Vex exchanges ---
  await call('vex-list', 'a', 'GET /vex/exchanges')
  await call('vex-invalid-key', 'a', 'POST /vex/exchanges/nonexistent_exchange/purchase', {})

  // Insufficient gold & insufficient items
  await db.player.update({ where: { id: users.b.id }, data: { gold: 100 } })
  await call('vex-insufficient-gold', 'b', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})

  await call('vex-insufficient-items', 'a', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})

  // Create Wayfarer Aegis
  await giveItem(users.a.id, 'Alpha Wolf Fang', 4)
  await call('vex-wayfarer-aegis', 'a', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})
  const wayfarerTpl = await findTemplate('Wayfarer Aegis')
  const wayfarerItem = await db.item.findFirstOrThrow({
    where: { ownerId: users.a.id, templateId: wayfarerTpl.id },
  })

  // Stashed item & target refusals
  await call('vex-target-required', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {})
  await call('vex-target-missing', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: missing,
  })
  const stashedBlade = await giveItem(users.a.id, 'Wolfsbane Blade', 1, { inStash: true })
  await call('vex-target-stashed', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: stashedBlade.id,
  })
  const blade = await giveItem(users.a.id, 'Wolfsbane Blade', 1)
  await call('vex-invalid-target-transform', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: blade.id,
  })

  // Transform Wayfarer Aegis -> Spiritbound Aegis (tier 4)
  await giveItem(users.a.id, 'Spirit Essence', 6)
  await call('vex-spiritbound-aegis', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: wayfarerItem.id,
  })

  // Temper tier 1-3 (Wolfsbane Blade is tier 2) & wrong tier refusal & duplicate temper refusal
  await giveItem(users.a.id, 'Alpha Wolf Fang', 4)
  await call('vex-temper-wrong-tier-1-3', 'a', 'POST /vex/exchanges/vex_temper_tier_1_3/purchase', {
    targetItemId: wayfarerItem.id,
  })
  await call('vex-temper-1-3', 'a', 'POST /vex/exchanges/vex_temper_tier_1_3/purchase', {
    targetItemId: blade.id,
  })
  await call('vex-temper-already', 'a', 'POST /vex/exchanges/vex_temper_tier_1_3/purchase', {
    targetItemId: blade.id,
  })

  // Temper tier 4-5 (Spiritbound Aegis is tier 4) & wrong tier refusal
  await giveItem(users.a.id, 'Spirit Essence', 2)
  await call('vex-temper-wrong-tier-4-5', 'a', 'POST /vex/exchanges/vex_temper_tier_4_5/purchase', {
    targetItemId: blade.id,
  })
  await call('vex-temper-4-5', 'a', 'POST /vex/exchanges/vex_temper_tier_4_5/purchase', {
    targetItemId: wayfarerItem.id,
  })

  // Fangstone & Spiritstone boss stones + duplicate/invalid target refusals
  const staff = await giveItem(users.a.id, 'Spirit Staff', 1)
  await giveItem(users.a.id, 'Alpha Wolf Fang', 3)
  await call('vex-fangstone-invalid-target', 'a', 'POST /vex/exchanges/fangstone/purchase', {
    targetItemId: staff.id,
  })
  await call('vex-fangstone', 'a', 'POST /vex/exchanges/fangstone/purchase', {
    targetItemId: blade.id,
  })
  await call('vex-fangstone-already', 'a', 'POST /vex/exchanges/fangstone/purchase', {
    targetItemId: blade.id,
  })

  await giveItem(users.a.id, 'Spirit Essence', 3)
  await call('vex-spiritstone', 'a', 'POST /vex/exchanges/spiritstone/purchase', {
    targetItemId: staff.id,
  })

  // Backpack full refusal on create_item (user c has 25+ unstackable items)
  await giveItem(users.c.id, 'Alpha Wolf Fang', 4)
  for (let i = 0; i < 25; i++) {
    await giveItem(users.c.id, 'Wolfsbane Blade', 1)
  }
  await call('vex-backpack-full', 'c', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})
}
