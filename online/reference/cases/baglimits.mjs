import { contractWeek, findShopItem, itemFixtures } from '../fixtures.mjs'

export default async function ({ db, users, call, race, now }) {
  const { a, b, c } = users;
  const originZoneId = a.currentZoneId;

  const { findTemplate, giveItem } = itemFixtures(db, { seasonId: null })

  const [swordTpl, daggerTpl, healPotTpl] = await Promise.all([
    findTemplate('Wooden Sword'),
    findTemplate('Copper Dagger'),
    findTemplate('Minor Health Potion'),
  ]);

  // ── 1. /equipment/equip: NOT_EQUIPABLE & INVALID_TEMPLATE ────────────────
  // Synthetic catalogue errors: slotless armour, unknown weapon skill and inert potion.
  const slotlessArmorTpl = await db.itemTemplate.create({
    data: {
      name: 'Slotless Armor Fixture',
      itemType: 'armor',
      slot: null,
      tier: 1,
      requiredLevel: 1,
      maxDurability: 50,
      stackable: false,
    },
  });
  const badSkillWeaponTpl = await db.itemTemplate.create({
    data: {
      name: 'Bad Skill Weapon Fixture',
      itemType: 'weapon',
      slot: 'main_hand',
      tier: 1,
      requiredSkill: 'invalid_skill',
      requiredLevel: 1,
      maxDurability: 50,
      stackable: false,
    },
  });
  const slotlessArmor = await giveItem(a.id, slotlessArmorTpl.id, { currentDurability: 50, maxDurability: 50 });
  const badSkillWeapon = await giveItem(a.id, badSkillWeaponTpl.id, { currentDurability: 50, maxDurability: 50 });

  await call('equip-not-equipable', 'a', 'POST /equipment/equip', { itemId: slotlessArmor.id, slot: 'chest' });
  await call('equip-invalid-template', 'a', 'POST /equipment/equip', { itemId: badSkillWeapon.id, slot: 'main_hand' });

  // ── 2. /inventory/use: NO_EFFECT & HP_STATE_CHANGED race ─────────────────
  const inertConsumableTpl = await db.itemTemplate.create({
    data: {
      name: 'Inert Potion Fixture',
      itemType: 'consumable',
      consumableEffect: null,
      stackable: true,
    },
  });
  const inertConsumable = await giveItem(a.id, inertConsumableTpl.id, { quantity: 1 });
  await call('use-no-effect', 'a', 'POST /inventory/use', { itemId: inertConsumable.id });

  const raceHealPot = await giveItem(a.id, healPotTpl.id, { quantity: 2 });
  await db.player.update({ where: { id: a.id }, data: { currentHp: 50, lastHpRegenAt: now } });
  await race('use-hp-race', [
    ['a', 'POST /inventory/use', { itemId: raceHealPot.id }],
    ['a', 'POST /inventory/use', { itemId: raceHealPot.id }],
  ], '409 HP_STATE_CHANGED');

  // ── 3. /inventory/repair & repair-equipped: INSUFFICIENT_TURNS & ITEM_STATE_CHANGED ──
  const cDamaged = await giveItem(c.id, swordTpl.id, { currentDurability: 20, maxDurability: 100 });
  await call('equip-damaged-for-repair', 'c', 'POST /equipment/equip', { itemId: cDamaged.id, slot: 'main_hand' });
  const cTurnBank = await db.turnBank.findUniqueOrThrow({ where: { playerId: c.id } });
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 0, lastRegenAt: now } });
  await call('repair-equipped-no-turns', 'c', 'POST /inventory/repair-equipped');
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: cTurnBank.currentTurns, lastRegenAt: now } });

  const aDamaged = await giveItem(a.id, swordTpl.id, { currentDurability: 20, maxDurability: 100 });
  await race('repair-item-race', [
    ['a', 'POST /inventory/repair', { itemId: aDamaged.id }],
    ['a', 'POST /inventory/repair', { itemId: aDamaged.id }],
  ], '409 ITEM_STATE_CHANGED');

  // ── 4. /inventory sell & stash: NO_ZONE ──────────────────────────────────
  const bSellItem = await giveItem(b.id, daggerTpl.id, { currentDurability: 100, maxDurability: 100 });
  const bStashItem = await giveItem(b.id, daggerTpl.id, { inStash: true, currentDurability: 100, maxDurability: 100 });
  // Synthetic missing zone for the NO_ZONE guards.
  await db.player.update({ where: { id: b.id }, data: { currentZoneId: null } });

  const noZoneInvCalls = [
    ['sell-no-zone', 'POST /inventory/sell', { itemId: bSellItem.id }],
    ['sell-bulk-no-zone', 'POST /inventory/sell/bulk', { itemIds: [bSellItem.id] }],
    ['stash-deposit-no-zone', 'POST /inventory/stash/deposit', { itemId: bSellItem.id }],
    ['stash-deposit-batch-no-zone', 'POST /inventory/stash/deposit/batch', { itemIds: [bSellItem.id] }],
    ['stash-withdraw-no-zone', 'POST /inventory/stash/withdraw', { itemId: bStashItem.id }],
    ['stash-withdraw-batch-no-zone', 'POST /inventory/stash/withdraw/batch', { itemIds: [bStashItem.id] }],
  ];
  for (const [slug, route, body] of noZoneInvCalls) {
    await call(slug, 'b', route, body);
  }
  await db.player.update({ where: { id: b.id }, data: { currentZoneId: originZoneId } });

  // ── 5. /gathering/mine: MISSING_TEMPLATE, NOT_STACKABLE, NODE_STATE_CHANGED ──
  // Synthetic ore nodes lack a template or point to an unstackable resource.
  const missingTplNode = await db.resourceNode.create({
    data: {
      zoneId: originZoneId,
      resourceType: 'Unobtainium Ore',
      skillRequired: 'mining',
      levelRequired: 1,
      baseYield: 1,
      discoveryChance: 0.1,
    },
  });
  const aMissingTplNode = await db.playerResourceNode.create({
    data: { playerId: a.id, resourceNodeId: missingTplNode.id, remainingCapacity: 20, discoveredAt: now },
  });
  await call('mine-missing-template', 'a', 'POST /gathering/mine', {
    playerNodeId: aMissingTplNode.id,
    turns: 30,
  });

  await db.itemTemplate.create({
    data: {
      name: 'Unstackable Ore',
      itemType: 'resource',
      stackable: false,
    },
  });
  const unstackableNode = await db.resourceNode.create({
    data: {
      zoneId: originZoneId,
      resourceType: 'Unstackable Ore',
      skillRequired: 'mining',
      levelRequired: 1,
      baseYield: 1,
      discoveryChance: 0.1,
    },
  });
  const aUnstackableNode = await db.playerResourceNode.create({
    data: { playerId: a.id, resourceNodeId: unstackableNode.id, remainingCapacity: 20, discoveredAt: now },
  });
  await call('mine-not-stackable', 'a', 'POST /gathering/mine', {
    playerNodeId: aUnstackableNode.id,
    turns: 30,
  });

  const copperNode = await db.resourceNode.findFirstOrThrow({
    where: { zoneId: originZoneId, resourceType: 'Copper Ore' },
  });
  const aRaceNode = await db.playerResourceNode.create({
    data: { playerId: a.id, resourceNodeId: copperNode.id, remainingCapacity: 50, discoveredAt: now },
  });
  await race('mine-node-race', [
    ['a', 'POST /gathering/mine', { playerNodeId: aRaceNode.id, turns: 30 }],
    ['a', 'POST /gathering/mine', { playerNodeId: aRaceNode.id, turns: 30 }],
  ], '409 NODE_STATE_CHANGED');

  // ── 6. /shop/purchase: NO_HOME_TOWN, OVER_ENCUMBERED, NO_CONTRACTS_AVAILABLE ──
  await db.playerQuestState.upsert({
    where: { playerId: a.id },
    create: { playerId: a.id, questTokens: 5000, lastDailyReset: now, lastWeeklyReset: now },
    update: { questTokens: 5000 },
  });
  await db.playerQuestState.upsert({
    where: { playerId: b.id },
    create: { playerId: b.id, questTokens: 5000, lastDailyReset: now, lastWeeklyReset: now },
    update: { questTokens: 5000 },
  });

  const shopList = await call('shop-list-for-limits', 'a', 'GET /shop');
  const hearthstone = findShopItem(shopList, 'hearthstone');
  const teleport = findShopItem(shopList, 'teleport_scroll');
  const contractReroll = findShopItem(shopList, 'guild_contract_reroll');

  // Synthetic missing home town for hearthstone use.
  const bHomeTownId = b.homeTownId;
  await db.player.update({ where: { id: b.id }, data: { homeTownId: null } });
  await call('shop-hearthstone-no-home-town', 'b', `POST /shop/purchase/${hearthstone.id}`, {});
  await db.player.update({ where: { id: b.id }, data: { homeTownId: bHomeTownId } });

  const overItems = await db.item.createManyAndReturn({
    data: Array.from({ length: 25 }, () => ({ ownerId: b.id, templateId: daggerTpl.id,
      currentDurability: 100, maxDurability: 100 })),
    select: { id: true },
  });
  await call('shop-hearthstone-over-encumbered', 'b', `POST /shop/purchase/${hearthstone.id}`, {});
  await call('shop-teleport-over-encumbered', 'b', `POST /shop/purchase/${teleport.id}`, {
    targetZoneId: bHomeTownId,
  });
  await db.item.deleteMany({ where: { id: { in: overItems.map((i) => i.id) } } });

  const guild = await db.guild.create({
    data: {
      name: 'ShopLimitGuild',
      tag: 'SLG',
      leaderId: a.id,
      members: { create: { playerId: a.id, role: 'leader' } },
    },
  });
  // Synthetic full set to exhaust the reroll pool.
  const contractKeys = [
    'kill_count',
    'kill_family',
    'boss_rounds',
    'craft_items',
    'craft_rare',
    'gather_actions',
    'exploration_turns',
    'pvp_wins',
  ];
  const week = contractWeek(now);
  const contracts = await db.guildContract.createManyAndReturn({
    data: contractKeys.map((contractKey) => ({
      guildId: guild.id,
      contractKey,
      targetValue: 1000,
      ...week,
      rewardGuildXp: 500,
      rewardTreasuryTurns: 5000,
    })),
    select: { id: true },
  });
  await call('shop-contract-none-available', 'a', `POST /shop/purchase/${contractReroll.id}`, {
    targetContractId: contracts[0].id,
  });
}
