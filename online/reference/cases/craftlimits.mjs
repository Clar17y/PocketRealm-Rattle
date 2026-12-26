export default async function ({ db, users, call, race, now, missing }) {
  const { a, b, c } = users;
  const townId = a.homeTownId;

  const findTemplate = (name) => db.itemTemplate.findFirstOrThrow({ where: { name, seasonId: null } });
  const findRecipeByResult = async (name) => {
    const tpl = await findTemplate(name);
    return db.craftingRecipe.findFirstOrThrow({ where: { resultTemplateId: tpl.id } });
  };
  const giveItem = (ownerId, templateId, data = {}) =>
    db.item.create({
      data: {
        ownerId,
        templateId,
        rarity: 'common',
        quantity: 1,
        ...data,
      },
    });

  const [oakPlankTpl, swordTpl, daggerTpl] = await Promise.all([
    findTemplate('Oak Plank'),
    findTemplate('Wooden Sword'),
    findTemplate('Copper Dagger'),
  ]);
  const [oakPlankRecipe, woodenSwordRecipe] = await Promise.all([
    findRecipeByResult('Oak Plank'),
    findRecipeByResult('Wooden Sword'),
  ]);

  // Put a, b, c in town (Millbrook) for crafting facility access
  await db.player.updateMany({
    where: { id: { in: [a.id, b.id, c.id] } },
    data: { currentZoneId: townId },
  });

  // ── 1. NO_ZONE across all 5 /crafting endpoints ──────────────────────────
  const aSwordNoZone = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const aSacNoZone = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: null } });

  const noZoneCalls = [
    ['craft-no-zone', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 }],
    ['forge-upgrade-no-zone', 'POST /crafting/forge/upgrade', { itemId: aSwordNoZone.id, sacrificialItemId: aSacNoZone.id }],
    ['forge-reroll-no-zone', 'POST /crafting/forge/reroll', { itemId: aSwordNoZone.id, sacrificialItemId: aSacNoZone.id }],
    ['salvage-no-zone', 'POST /crafting/salvage', { itemId: aSwordNoZone.id }],
    ['salvage-batch-no-zone', 'POST /crafting/salvage/batch', { itemIds: [aSwordNoZone.id] }],
  ];
  for (const [slug, route, body] of noZoneCalls) {
    await call(slug, 'a', route, body);
  }
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: townId } });

  // ── 2. ENCOUNTER_SITE_LOCKED across all 5 /crafting endpoints ────────────
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Field Mouse' } });
  const familyLink = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: mouse.id } });
  const lockSite = await db.encounterSite.create({
    data: {
      playerId: a.id,
      zoneId: townId,
      mobFamilyId: familyLink.mobFamilyId,
      name: 'Craft Lockout Site',
      size: 'small',
      mobs: { mobs: [{ slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 }] },
      discoveredAt: now,
    },
  });
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: lockSite.id } });

  const encounterLockCalls = [
    ['craft-encounter-locked', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 }],
    ['forge-upgrade-encounter-locked', 'POST /crafting/forge/upgrade', { itemId: aSwordNoZone.id, sacrificialItemId: aSacNoZone.id }],
    ['forge-reroll-encounter-locked', 'POST /crafting/forge/reroll', { itemId: aSwordNoZone.id, sacrificialItemId: aSacNoZone.id }],
    ['salvage-encounter-locked', 'POST /crafting/salvage', { itemId: aSwordNoZone.id }],
    ['salvage-batch-encounter-locked', 'POST /crafting/salvage/batch', { itemIds: [aSwordNoZone.id] }],
  ];
  for (const [slug, route, body] of encounterLockCalls) {
    await call(slug, 'a', route, body);
  }
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: null } });
  await db.encounterSite.delete({ where: { id: lockSite.id } });

  // ── 3. EXPEDITION_LOCKED across all 5 /crafting endpoints ────────────────
  const bSwordExp = await giveItem(b.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const bSacExp = await giveItem(b.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const guild = await db.guild.create({ data: { name: 'CraftLockGuild', tag: 'CLKG', leaderId: b.id } });
  const expedition = await db.guildExpedition.create({
    data: { guildId: guild.id, tier: 1, status: 'in_progress', totalRooms: 1, roomDefinitions: [], launchedBy: b.id },
  });
  await db.guildExpeditionMember.create({
    data: { expeditionId: expedition.id, playerId: b.id, currentHp: 100, currentStamina: 100, currentMana: 50, maxHp: 100, maxStamina: 100, maxMana: 50 },
  });

  const expeditionLockCalls = [
    ['craft-expedition-locked', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 }],
    ['forge-upgrade-expedition-locked', 'POST /crafting/forge/upgrade', { itemId: bSwordExp.id, sacrificialItemId: bSacExp.id }],
    ['forge-reroll-expedition-locked', 'POST /crafting/forge/reroll', { itemId: bSwordExp.id, sacrificialItemId: bSacExp.id }],
    ['salvage-expedition-locked', 'POST /crafting/salvage', { itemId: bSwordExp.id }],
    ['salvage-batch-expedition-locked', 'POST /crafting/salvage/batch', { itemIds: [bSwordExp.id] }],
  ];
  for (const [slug, route, body] of expeditionLockCalls) {
    await call(slug, 'b', route, body);
  }
  await db.guild.delete({ where: { id: guild.id } });

  // ── 4. /crafting/craft: BACKPACK_FULL (multi-qty non-stackable) & INVALID_RECIPE ──
  // c has 22 daggers and 1 oak plank stack for 24 slots (1 free), craft 2 swords
  await giveItem(c.id, oakPlankTpl.id, { quantity: 10 });
  for (let i = 0; i < 22; i++) {
    await giveItem(c.id, daggerTpl.id, { currentDurability: 100, maxDurability: 100 });
  }
  await call('craft-backpack-full-multi', 'c', 'POST /crafting/craft', {
    recipeId: woodenSwordRecipe.id,
    quantity: 2,
  });

  const badSkillRecipe = await db.craftingRecipe.create({
    data: {
      skillType: 'invalid_skill',
      requiredLevel: 1,
      resultTemplateId: oakPlankTpl.id,
      turnCost: 1,
      materials: [],
      xpReward: 1,
    },
  });
  await call('craft-invalid-recipe', 'a', 'POST /crafting/craft', {
    recipeId: badSkillRecipe.id,
    quantity: 1,
  });

  // ── 5. /crafting/forge/upgrade & reroll: INVALID_ITEM, INVALID_STACK, FORGE_SACRIFICE_UNAVAILABLE ──
  // The original items_rarity_check rejects invalid rarities before HTTP can observe them.
  const stackedSword = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', quantity: 2, currentDurability: 100, maxDurability: 100 });
  const uncTarget1 = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const uncTarget2 = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const uncSac = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });

  await call('forge-upgrade-stacked-target', 'a', 'POST /crafting/forge/upgrade', {
    itemId: stackedSword.id,
    sacrificialItemId: uncSac.id,
  });
  await call('forge-upgrade-stacked-sacrifice', 'a', 'POST /crafting/forge/upgrade', {
    itemId: uncTarget1.id,
    sacrificialItemId: stackedSword.id,
  });
  await call('forge-reroll-stacked-target', 'a', 'POST /crafting/forge/reroll', {
    itemId: stackedSword.id,
    sacrificialItemId: uncSac.id,
  });
  await call('forge-reroll-stacked-sacrifice', 'a', 'POST /crafting/forge/reroll', {
    itemId: uncTarget1.id,
    sacrificialItemId: stackedSword.id,
  });

  await race('forge-upgrade-sacrifice-race', [
    ['a', 'POST /crafting/forge/upgrade', { itemId: uncTarget1.id, sacrificialItemId: uncSac.id }],
    ['a', 'POST /crafting/forge/upgrade', { itemId: uncTarget2.id, sacrificialItemId: uncSac.id }],
  ]);

  const rerollTarget1 = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const rerollTarget2 = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const rerollSac = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  await race('forge-reroll-sacrifice-race', [
    ['a', 'POST /crafting/forge/reroll', { itemId: rerollTarget1.id, sacrificialItemId: rerollSac.id }],
    ['a', 'POST /crafting/forge/reroll', { itemId: rerollTarget2.id, sacrificialItemId: rerollSac.id }],
  ]);

  // ── 6. /crafting/salvage & salvage/batch: INVALID_STACK, INVALID_RECIPE, SALVAGE_*_UNAVAILABLE ──
  await call('salvage-stacked', 'a', 'POST /crafting/salvage', { itemId: stackedSword.id });

  const brokenMatWeaponTpl = await db.itemTemplate.create({
    data: {
      name: 'Corrupted Recipe Blade',
      itemType: 'weapon',
      slot: 'main_hand',
      tier: 1,
      requiredSkill: 'melee',
      requiredLevel: 1,
      maxDurability: 100,
      stackable: false,
    },
  });
  await db.craftingRecipe.create({
    data: {
      skillType: 'weaponsmithing',
      requiredLevel: 1,
      resultTemplateId: brokenMatWeaponTpl.id,
      turnCost: 5,
      materials: [{ templateId: missing, quantity: 2 }],
      xpReward: 10,
    },
  });
  const brokenMatItem = await giveItem(a.id, brokenMatWeaponTpl.id, { currentDurability: 100, maxDurability: 100 });
  await call('salvage-invalid-recipe', 'a', 'POST /crafting/salvage', { itemId: brokenMatItem.id });
  await call('salvage-batch-invalid-recipe', 'a', 'POST /crafting/salvage/batch', { itemIds: [brokenMatItem.id] });

  const salvageRaceItem = await giveItem(a.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  await race('salvage-race', [
    ['a', 'POST /crafting/salvage', { itemId: salvageRaceItem.id }],
    ['a', 'POST /crafting/salvage', { itemId: salvageRaceItem.id }],
  ]);

  const salvageBatchRaceItem = await giveItem(a.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  await race('salvage-batch-race', [
    ['a', 'POST /crafting/salvage/batch', { itemIds: [salvageBatchRaceItem.id] }],
    ['a', 'POST /crafting/salvage/batch', { itemIds: [salvageBatchRaceItem.id] }],
  ]);
}
