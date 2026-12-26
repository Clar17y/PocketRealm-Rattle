export default async function ({ db, users, call, missing }) {
  const a = users.a;
  const b = users.b;
  const c = users.c;

  const findTemplate = (name) => db.itemTemplate.findFirstOrThrow({ where: { name } });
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

  const [
    oakLogTpl,
    oakPlankTpl,
    copperIngotTpl,
    ratTailTpl,
    ratLeatherTpl,
    swordTpl,
    daggerTpl,
    bucklerTpl,
  ] = await Promise.all([
    findTemplate('Oak Log'),
    findTemplate('Oak Plank'),
    findTemplate('Copper Ingot'),
    findTemplate('Rat Tail'),
    findTemplate('Rat Leather'),
    findTemplate('Wooden Sword'),
    findTemplate('Copper Dagger'),
    findTemplate('Wayfinder Buckler'),
  ]);

  const [
    oakPlankRecipe,
    woodenSwordRecipe,
    ancientIngotRecipe,
    ratGlovesRecipe,
  ] = await Promise.all([
    findRecipeByResult('Oak Plank'),
    findRecipeByResult('Wooden Sword'),
    findRecipeByResult('Ancient Ingot'),
    findRecipeByResult('Rat Hide Gloves'),
  ]);

  const [craftBuffShop, forgeProtectShop] = await Promise.all([
    db.shopItem.findFirstOrThrow({ where: { key: 'crafting_fortune_scroll' } }),
    db.shopItem.findFirstOrThrow({ where: { key: 'forge_protection_scroll' } }),
  ]);

  // ── Recipes & wild-zone facility refusals (Forest Edge) ──────────────────
  await call('recipes-wild', 'a', 'GET /crafting/recipes');
  await call('craft-no-facility', 'a', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 });

  const dSword1 = await giveItem(users.d.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  const dSword2 = await giveItem(users.d.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  await call('forge-upgrade-no-facility', 'd', 'POST /crafting/forge/upgrade', {
    itemId: dSword1.id,
    sacrificialItemId: dSword2.id,
  });
  await call('forge-reroll-no-facility', 'd', 'POST /crafting/forge/reroll', {
    itemId: dSword1.id,
    sacrificialItemId: dSword2.id,
  });
  await call('salvage-no-facility', 'd', 'POST /crafting/salvage', { itemId: dSword1.id });
  await call('salvage-batch-no-facility', 'd', 'POST /crafting/salvage/batch', { itemIds: [dSword1.id] });

  // ── Travel player a to Millbrook (town, maxCraftingLevel = 20) ────────────
  await call('travel-to-town', 'a', 'POST /zones/travel', { zoneId: a.homeTownId });
  await call('recipes-town', 'a', 'GET /crafting/recipes');

  // ── Craft refusals ────────────────────────────────────────────────────────
  await call('craft-missing-recipe', 'a', 'POST /crafting/craft', { recipeId: missing, quantity: 1 });
  await call('craft-insufficient-level', 'a', 'POST /crafting/craft', { recipeId: ancientIngotRecipe.id, quantity: 1 });
  await call('craft-advanced-locked', 'a', 'POST /crafting/craft', { recipeId: ratGlovesRecipe.id, quantity: 1 });
  await call('craft-insufficient-materials', 'a', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 });

  // FORGE_LEVEL_TOO_LOW: user b in Millbrook (maxCraftingLevel 20) with refining 30
  await db.player.update({ where: { id: b.id }, data: { currentZoneId: b.homeTownId } });
  await db.playerSkill.update({
    where: { playerId_skillType: { playerId: b.id, skillType: 'refining' } },
    data: { level: 30 },
  });
  await call('craft-forge-level-too-low', 'b', 'POST /crafting/craft', { recipeId: ancientIngotRecipe.id, quantity: 1 });

  // Recovering / over-encumbered / backpack-full / insufficient-turns refusals
  await db.player.update({ where: { id: c.id }, data: { currentZoneId: c.homeTownId, isRecovering: true } });
  const cSword1 = await giveItem(c.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  const cSword2 = await giveItem(c.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  await call('craft-recovering', 'c', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 });
  await call('forge-upgrade-recovering', 'c', 'POST /crafting/forge/upgrade', {
    itemId: cSword1.id,
    sacrificialItemId: cSword2.id,
  });
  await call('forge-reroll-recovering', 'c', 'POST /crafting/forge/reroll', {
    itemId: cSword1.id,
    sacrificialItemId: cSword2.id,
  });
  await db.player.update({ where: { id: c.id }, data: { isRecovering: false } });

  await giveItem(c.id, oakLogTpl.id, { quantity: 4 });
  for (let i = 0; i < 22; i++) {
    await giveItem(c.id, daggerTpl.id, { currentDurability: 100, maxDurability: 100 });
  }
  // c now has 24 non-stackables and 1 Oak Log stack for 24 slots.
  await call('craft-over-encumbered', 'c', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 });
  // Delete 1 non-stackable so c has exactly 24 used slots (full, not over-encumbered)
  const extraDagger = await db.item.findFirstOrThrow({
    where: { ownerId: c.id, templateId: daggerTpl.id, inStash: false },
  });
  await db.item.delete({ where: { id: extraDagger.id } });
  await call('craft-backpack-full', 'c', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 });

  // INSUFFICIENT_TURNS on craft, forge, salvage
  const bTurnBank = await db.turnBank.findUniqueOrThrow({ where: { playerId: b.id } });
  await giveItem(b.id, oakLogTpl.id, { quantity: 4 });
  const bSword1 = await giveItem(b.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const bSword2 = await giveItem(b.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  await db.turnBank.update({ where: { playerId: b.id }, data: { currentTurns: 0 } });
  await call('craft-no-turns', 'b', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 });
  // Keep the skill at the recipe level. At five levels above it the upgrade
  // and salvage cost zero, so an empty bank would not reach the refusal.
  await db.playerSkill.update({
    where: { playerId_skillType: { playerId: b.id, skillType: woodenSwordRecipe.skillType } },
    data: { level: woodenSwordRecipe.requiredLevel },
  })
  await call('forge-upgrade-no-turns', 'b', 'POST /crafting/forge/upgrade', {
    itemId: bSword1.id,
    sacrificialItemId: bSword2.id,
  });
  await call('forge-reroll-no-turns', 'b', 'POST /crafting/forge/reroll', {
    itemId: bSword1.id,
    sacrificialItemId: bSword2.id,
  });
  await call('salvage-no-turns', 'b', 'POST /crafting/salvage', { itemId: bSword1.id });
  await call('salvage-batch-no-turns', 'b', 'POST /crafting/salvage/batch', { itemIds: [bSword1.id] });
  await db.turnBank.update({ where: { playerId: b.id }, data: { currentTurns: bTurnBank.currentTurns } });

  // ── Craft successes ───────────────────────────────────────────────────────
  await giveItem(a.id, oakLogTpl.id, { quantity: 8 });
  await call('craft-stackable-new', 'a', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 2 });
  await call('craft-stackable-merge', 'a', 'POST /crafting/craft', { recipeId: oakPlankRecipe.id, quantity: 1 });

  // Top up the stack we just crafted. A second stack with the same frozen
  // timestamp would let a newly-generated UUID choose the consumption order.
  await db.item.updateMany({
    where: { ownerId: a.id, templateId: oakPlankTpl.id }, data: { quantity: { increment: 10 } },
  });
  await db.playerBuff.create({
    data: {
      playerId: a.id,
      buffType: 'crafting_crit',
      remainingUses: 1,
      bonusValue: 0.1,
      shopItemId: craftBuffShop.id,
    },
  });
  await call('craft-weapon-with-buff', 'a', 'POST /crafting/craft', { recipeId: woodenSwordRecipe.id, quantity: 2 });

  // Unlock and craft advanced recipe
  await db.playerRecipe.create({ data: { playerId: a.id, recipeId: ratGlovesRecipe.id } });
  await giveItem(a.id, ratTailTpl.id, { quantity: 8 });
  await giveItem(a.id, ratLeatherTpl.id, { quantity: 4 });
  await giveItem(a.id, copperIngotTpl.id, { quantity: 3 });
  await call('craft-advanced-unlocked', 'a', 'POST /crafting/craft', { recipeId: ratGlovesRecipe.id, quantity: 1 });

  // ── Forge Upgrade (POST /crafting/forge/upgrade) ──────────────────────────
  const plankA = await db.item.findFirstOrThrow({
    where: { ownerId: a.id, templateId: oakPlankTpl.id, inStash: false },
  });
  const swordCommon1 = await giveItem(a.id, swordTpl.id, { rarity: 'common', currentDurability: 100, maxDurability: 100 });
  const swordCommon2 = await giveItem(a.id, swordTpl.id, { rarity: 'common', currentDurability: 100, maxDurability: 100 });
  const swordUncommon1 = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const swordUncommon2 = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const daggerUncommon = await giveItem(a.id, daggerTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });
  const armorCommon = await giveItem(a.id, bucklerTpl.id, { rarity: 'common', currentDurability: 40, maxDurability: 40 });
  const swordLegendary = await giveItem(a.id, swordTpl.id, { rarity: 'legendary', currentDurability: 100, maxDurability: 100 });
  const swordEquipped = await giveItem(a.id, swordTpl.id, { rarity: 'uncommon', currentDurability: 100, maxDurability: 100 });

  await call('equip-for-forge-checks', 'a', 'POST /equipment/equip', { itemId: swordEquipped.id, slot: 'main_hand' });

  await call('forge-upgrade-missing-target', 'a', 'POST /crafting/forge/upgrade', {
    itemId: missing,
    sacrificialItemId: swordCommon2.id,
  });
  await call('forge-upgrade-non-gear', 'a', 'POST /crafting/forge/upgrade', {
    itemId: plankA.id,
    sacrificialItemId: swordCommon2.id,
  });
  await call('forge-upgrade-equipped-target', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordEquipped.id,
    sacrificialItemId: swordUncommon2.id,
  });
  await call('forge-upgrade-max-rarity', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordLegendary.id,
    sacrificialItemId: swordCommon2.id,
  });
  await call('forge-upgrade-same-item', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordCommon1.id,
    sacrificialItemId: swordCommon1.id,
  });
  await call('forge-upgrade-missing-sacrifice', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordCommon1.id,
    sacrificialItemId: missing,
  });
  await call('forge-upgrade-equipped-sacrifice', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordUncommon1.id,
    sacrificialItemId: swordEquipped.id,
  });
  await call('forge-upgrade-rarity-mismatch', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordCommon1.id,
    sacrificialItemId: swordUncommon2.id,
  });
  await call('forge-upgrade-type-mismatch', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordCommon1.id,
    sacrificialItemId: armorCommon.id,
  });

  await call('forge-upgrade-common', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordCommon1.id,
    sacrificialItemId: swordCommon2.id,
  });

  const swordRare1 = await giveItem(a.id, swordTpl.id, { rarity: 'rare', currentDurability: 100, maxDurability: 100 });
  const swordRare2 = await giveItem(a.id, swordTpl.id, { rarity: 'rare', currentDurability: 100, maxDurability: 100 });
  await db.playerBuff.create({
    data: {
      playerId: a.id,
      buffType: 'forge_protection',
      remainingUses: 1,
      bonusValue: 1.0,
      shopItemId: forgeProtectShop.id,
    },
  });
  // The first draw is 0.4936, above the rare sword's 0.15 upgrade chance.
  const protectedUpgrade = await call('forge-upgrade-rare-protected', 'a', 'POST /crafting/forge/upgrade', {
    itemId: swordRare1.id,
    sacrificialItemId: swordRare2.id,
  }, { headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-07f2efc60c01' } });
  if (!protectedUpgrade?.forge?.protected || protectedUpgrade.forge.success || protectedUpgrade.forge.destroyed)
    throw Error('Expected forge protection to save the rare sword on failure');

  // ── Forge Reroll (POST /crafting/forge/reroll) ────────────────────────────
  const swordCommon3 = await giveItem(a.id, swordTpl.id, { rarity: 'common', currentDurability: 100, maxDurability: 100 });
  await call('forge-reroll-missing', 'a', 'POST /crafting/forge/reroll', {
    itemId: missing,
    sacrificialItemId: swordUncommon2.id,
  });
  await call('forge-reroll-non-gear', 'a', 'POST /crafting/forge/reroll', {
    itemId: plankA.id,
    sacrificialItemId: swordUncommon2.id,
  });
  await call('forge-reroll-equipped', 'a', 'POST /crafting/forge/reroll', {
    itemId: swordEquipped.id,
    sacrificialItemId: swordUncommon2.id,
  });
  await call('forge-reroll-common-min-rarity', 'a', 'POST /crafting/forge/reroll', {
    itemId: swordCommon3.id,
    sacrificialItemId: swordCommon3.id,
  });
  await call('forge-reroll-template-mismatch', 'a', 'POST /crafting/forge/reroll', {
    itemId: swordUncommon1.id,
    sacrificialItemId: daggerUncommon.id,
  });
  await call('forge-reroll-success', 'a', 'POST /crafting/forge/reroll', {
    itemId: swordUncommon1.id,
    sacrificialItemId: swordUncommon2.id,
  });

  // ── Salvage (POST /crafting/salvage, /salvage/batch) ──────────────────────
  const swordSoulbound = await giveItem(a.id, swordTpl.id, {
    currentDurability: 100,
    maxDurability: 100,
    isSoulbound: true,
  });
  const bucklerNoRecipe = await giveItem(a.id, bucklerTpl.id, { currentDurability: 40, maxDurability: 40 });
  const swordStashed = await giveItem(a.id, swordTpl.id, {
    currentDurability: 100,
    maxDurability: 100,
    inStash: true,
  });

  await call('salvage-missing', 'a', 'POST /crafting/salvage', { itemId: missing });
  await call('salvage-non-gear', 'a', 'POST /crafting/salvage', { itemId: plankA.id });
  await call('salvage-equipped', 'a', 'POST /crafting/salvage', { itemId: swordEquipped.id });
  await call('salvage-soulbound', 'a', 'POST /crafting/salvage', { itemId: swordSoulbound.id });
  await call('salvage-no-recipe', 'a', 'POST /crafting/salvage', { itemId: bucklerNoRecipe.id });

  await call('salvage-backpack-success', 'a', 'POST /crafting/salvage', { itemId: swordCommon3.id });
  await call('salvage-stash-success', 'a', 'POST /crafting/salvage', { itemId: swordStashed.id });

  await call('salvage-batch-none-valid', 'a', 'POST /crafting/salvage/batch', {
    itemIds: [bucklerNoRecipe.id, swordSoulbound.id],
  });

  const batch1 = await giveItem(a.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  const batch2 = await giveItem(a.id, swordTpl.id, { currentDurability: 100, maxDurability: 100, inStash: true });
  await call('salvage-batch-success', 'a', 'POST /crafting/salvage/batch', {
    itemIds: [batch1.id, batch2.id, swordSoulbound.id],
  });
}
