import { contractWeek, findShopItem, itemFixtures, lockInExpedition } from '../fixtures.mjs'

export default async function ({ db, users, call, refuse, now, missing }) {
  const { findTemplate, giveItem: createItem } = itemFixtures(db, { seasonId: null })
  async function giveItem(ownerId, name, quantity = 1, extra = {}) {
    const template = await findTemplate(name)
    return createItem(ownerId, template.id, {
      quantity, maxDurability: template.maxDurability, currentDurability: template.maxDurability, ...extra,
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

  await refuse(404, 'SHOP_ITEM_NOT_FOUND', 'shop-missing-item', 'a', 'POST /shop/purchase/' + missing, {})
  await refuse(400, 'INSUFFICIENT_TOKENS', 'shop-insufficient-tokens', 'b', 'POST /shop/purchase/' + attrReset.id, {})

  // --- Shop: reset category ---
  await db.player.update({
    where: { id: users.a.id },
    data: { attributes: { strength: 5, dexterity: 3, vitality: 0, intelligence: 0, luck: 0, evasion: 0 } },
  })
  await call('shop-attr-reset', 'a', 'POST /shop/purchase/' + attrReset.id, {})
  await refuse(400, 'WEEKLY_LIMIT_REACHED', 'shop-weekly-limit', 'a', 'POST /shop/purchase/' + attrReset.id, {})

  await db.skillPointAllocation.upsert({
    where: { playerId: users.a.id },
    create: { playerId: users.a.id, allocations: { melee_power_strike: 5 } },
    update: { allocations: { melee_power_strike: 5 } },
  })
  await call('shop-talent-reset', 'a', 'POST /shop/purchase/' + talentReset.id, {})

  // Efficiency reset: active 12h window refusal, then expired window success
  await db.playerSkill.updateMany({
    where: { playerId: users.a.id },
    data: { lastXpResetAt: new Date(now.getTime() - 60_000), dailyXpGained: 100 },
  })
  await refuse(400, 'WINDOW_NOT_EXPIRED', 'shop-eff-window-active', 'a', 'POST /shop/purchase/' + effReset.id, {})

  await db.playerSkill.updateMany({
    where: { playerId: users.a.id },
    data: { lastXpResetAt: new Date(now.getTime() - 13 * 3600 * 1000) },
  })
  await call('shop-eff-reset', 'a', 'POST /shop/purchase/' + effReset.id, {})

  // --- Shop: upgrade & buff categories ---
  await call('shop-forge-luck', 'a', 'POST /shop/purchase/' + forgeLuck.id, {})
  await call('shop-xp-boost', 'a', 'POST /shop/purchase/' + xpBoost.id, {})
  await refuse(400, 'BUFF_ALREADY_ACTIVE', 'shop-buff-active', 'a', 'POST /shop/purchase/' + xpBoost.id, {})

  // --- Shop: utility category ---
  // Teleport & hearthstone
  const undiscoveredZone = await db.zone.findFirstOrThrow({
    where: {
      seasonId: null,
      id: { notIn: [users.a.currentZoneId, users.a.homeTownId] },
    },
  })
  await refuse(400, 'MISSING_TARGET_ZONE', 'shop-teleport-no-target', 'a', 'POST /shop/purchase/' + teleport.id, {})
  await refuse(404, 'ZONE_NOT_FOUND', 'shop-teleport-missing-zone', 'a', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: missing,
  })
  await refuse(400, 'ZONE_NOT_DISCOVERED', 'shop-teleport-undiscovered', 'a', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: undiscoveredZone.id,
  })

  // Hearthstone to home town, then teleport back to Forest Edge
  const originZoneId = users.a.currentZoneId
  await call('shop-hearthstone', 'a', 'POST /shop/purchase/' + hearthstone.id, {})
  await call('shop-teleport', 'a', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: originZoneId,
  })

  // Recovery prevents travel. Backpack limits are covered in baglimits.
  await db.playerQuestState.update({
    where: { playerId: users.b.id },
    data: { questTokens: 200 },
  })
  await db.player.update({
    where: { id: users.b.id },
    data: { isRecovering: true },
  })
  await refuse(400, 'IS_RECOVERING', 'shop-teleport-recovering', 'b', 'POST /shop/purchase/' + teleport.id, {
    targetZoneId: users.b.homeTownId,
  })
  await refuse(400, 'IS_RECOVERING', 'shop-hearthstone-recovering', 'b', 'POST /shop/purchase/' + hearthstone.id, {})

  // Bestiary tome
  const mob = await db.mobTemplate.findFirstOrThrow({ where: { seasonId: null } })
  await refuse(400, 'MISSING_TARGET_MOB', 'shop-bestiary-no-target', 'a', 'POST /shop/purchase/' + bestiaryTome.id, {})
  await refuse(404, 'MOB_NOT_FOUND', 'shop-bestiary-missing-mob', 'a', 'POST /shop/purchase/' + bestiaryTome.id, {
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
  await refuse(400, 'NO_ELIGIBLE_RECIPES', 'shop-recipe-none-eligible', 'c', 'POST /shop/purchase/' + recipeScroll.id, {})

  // Guild contract reroll: missing target, no guild role, invalid contract, then valid reroll
  await refuse(400, 'MISSING_TARGET_CONTRACT', 'shop-contract-no-target', 'a', 'POST /shop/purchase/' + contractReroll.id, {})
  await refuse(403, 'INSUFFICIENT_GUILD_ROLE', 'shop-contract-no-guild', 'a', 'POST /shop/purchase/' + contractReroll.id, {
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
      contractKey: 'kill_count',
      targetValue: 2000,
      ...contractWeek(now),
      rewardGuildXp: 500,
      rewardTreasuryTurns: 5000,
    },
  })
  await refuse(400, 'INVALID_CONTRACT', 'shop-contract-invalid', 'a', 'POST /shop/purchase/' + contractReroll.id, {
    targetContractId: missing,
  })
  const reroll = await call('shop-contract-reroll', 'a', 'POST /shop/purchase/' + contractReroll.id, {
    targetContractId: contract.id,
  })
  if (reroll?.effect?.oldKey !== 'kill_count' || !reroll.effect.newKey || reroll.effect.newKey === 'kill_count')
    throw Error('Contract reroll must replace the active kill contract')

  await lockInExpedition(db, users.c.id, 'Shop Patrol', 'SPAT')
  await refuse(400, 'EXPEDITION_LOCKED', 'shop-hearthstone-expedition', 'c', 'POST /shop/purchase/' + hearthstone.id, {})

  // --- Shop: prestige category & lifetime limit ---
  await call('shop-title-questmaster', 'a', 'POST /shop/purchase/' + titleQuestmaster.id, {})
  await refuse(400, 'LIFETIME_LIMIT_REACHED', 'shop-lifetime-limit', 'a', 'POST /shop/purchase/' + titleQuestmaster.id, {})
  await call('shop-title-hoarder', 'a', 'POST /shop/purchase/' + titleHoarder.id, {})

  // --- Vex exchanges ---
  await call('vex-list', 'a', 'GET /vex/exchanges')
  await refuse(400, 'INVALID_EXCHANGE', 'vex-invalid-key', 'a', 'POST /vex/exchanges/nonexistent_exchange/purchase', {})

  // Insufficient gold & insufficient items
  await db.player.update({ where: { id: users.b.id }, data: { gold: 100 } })
  await refuse(400, 'INSUFFICIENT_GOLD', 'vex-insufficient-gold', 'b', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})

  await refuse(400, 'INSUFFICIENT_ITEMS', 'vex-insufficient-items', 'a', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})

  // Create Wayfarer Aegis
  await giveItem(users.a.id, 'Alpha Wolf Fang', 4)
  await call('vex-wayfarer-aegis', 'a', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})
  const wayfarerTpl = await findTemplate('Wayfarer Aegis')
  const wayfarerItem = await db.item.findFirstOrThrow({
    where: { ownerId: users.a.id, templateId: wayfarerTpl.id },
  })

  // Stashed item & target refusals
  await refuse(400, 'TARGET_REQUIRED', 'vex-target-required', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {})
  await refuse(404, 'NOT_FOUND', 'vex-target-missing', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: missing,
  })
  const stashedBlade = await giveItem(users.a.id, 'Wolfsbane Blade', 1, { inStash: true })
  await refuse(400, 'ITEM_STASHED', 'vex-target-stashed', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: stashedBlade.id,
  })
  const blade = await giveItem(users.a.id, 'Wolfsbane Blade', 1)
  await refuse(400, 'INVALID_TARGET', 'vex-invalid-target-transform', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: blade.id,
  })

  // Transform Wayfarer Aegis -> Spiritbound Aegis (tier 4)
  await giveItem(users.a.id, 'Spirit Essence', 6)
  await call('vex-spiritbound-aegis', 'a', 'POST /vex/exchanges/spiritbound_aegis/purchase', {
    targetItemId: wayfarerItem.id,
  })

  // Temper tier 1-3 (Wolfsbane Blade is tier 2) & wrong tier refusal & duplicate temper refusal
  await giveItem(users.a.id, 'Alpha Wolf Fang', 4)
  await refuse(400, 'INVALID_TARGET', 'vex-temper-wrong-tier-1-3', 'a', 'POST /vex/exchanges/vex_temper_tier_1_3/purchase', {
    targetItemId: wayfarerItem.id,
  })
  await call('vex-temper-1-3', 'a', 'POST /vex/exchanges/vex_temper_tier_1_3/purchase', {
    targetItemId: blade.id,
  })
  await refuse(400, 'AUGMENT_ALREADY_APPLIED', 'vex-temper-already', 'a', 'POST /vex/exchanges/vex_temper_tier_1_3/purchase', {
    targetItemId: blade.id,
  })

  // Temper tier 4-5 (Spiritbound Aegis is tier 4) & wrong tier refusal
  await giveItem(users.a.id, 'Spirit Essence', 2)
  await refuse(400, 'INVALID_TARGET', 'vex-temper-wrong-tier-4-5', 'a', 'POST /vex/exchanges/vex_temper_tier_4_5/purchase', {
    targetItemId: blade.id,
  })
  await call('vex-temper-4-5', 'a', 'POST /vex/exchanges/vex_temper_tier_4_5/purchase', {
    targetItemId: wayfarerItem.id,
  })

  // Fangstone & Spiritstone boss stones + duplicate/invalid target refusals
  const staff = await giveItem(users.a.id, 'Spirit Staff', 1)
  await giveItem(users.a.id, 'Alpha Wolf Fang', 3)
  await refuse(400, 'INVALID_TARGET', 'vex-fangstone-invalid-target', 'a', 'POST /vex/exchanges/fangstone/purchase', {
    targetItemId: staff.id,
  })
  await call('vex-fangstone', 'a', 'POST /vex/exchanges/fangstone/purchase', {
    targetItemId: blade.id,
  })
  await refuse(400, 'AUGMENT_ALREADY_APPLIED', 'vex-fangstone-already', 'a', 'POST /vex/exchanges/fangstone/purchase', {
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
  await refuse(400, 'BACKPACK_FULL', 'vex-backpack-full', 'c', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})
}
