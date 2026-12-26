export default async function ({ db, users, call, missing, now }) {
  let acquired = now.getTime() - 60000
  const a = users.a;
  const b = users.b;
  const c = users.c;

  const findTemplate = (name) => db.itemTemplate.findFirstOrThrow({ where: { name } });
  const giveItem = (ownerId, templateId, data = {}) =>
    db.item.create({
      data: {
        ownerId,
        templateId,
        createdAt: new Date(acquired++),
        rarity: 'common',
        quantity: 1,
        ...data,
      },
    });

  const [
    swordTpl,
    daggerTpl,
    highWepTpl,
    highRingTpl,
    packTpl,
    bucklerTpl,
    oreTpl,
    healPotTpl,
    stamPotTpl,
  ] = await Promise.all([
    findTemplate('Wooden Sword'),
    findTemplate('Copper Dagger'),
    findTemplate('Mithril Blade'),
    findTemplate('Ancient Ring'),
    findTemplate('Cloth Satchel'),
    findTemplate('Wayfinder Buckler'),
    findTemplate('Copper Ore'),
    findTemplate('Minor Health Potion'),
    findTemplate('Minor Stamina Potion'),
  ]);

  const swordA = await giveItem(a.id, swordTpl.id, { currentDurability: 50, maxDurability: 100 });
  const swordA2 = await giveItem(a.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  const fragileSwordA = await giveItem(a.id, swordTpl.id, { currentDurability: 0, maxDurability: 1 });
  const daggerA = await giveItem(a.id, daggerTpl.id, { currentDurability: 100, maxDurability: 100 });
  const highWepA = await giveItem(a.id, highWepTpl.id, { currentDurability: 100, maxDurability: 100 });
  const highRingA = await giveItem(a.id, highRingTpl.id, { currentDurability: 150, maxDurability: 150 });
  const packA = await giveItem(a.id, packTpl.id, { currentDurability: 100, maxDurability: 100 });
  const unsellableA = await giveItem(a.id, bucklerTpl.id, { currentDurability: 40, maxDurability: 40 });
  const soulboundA = await giveItem(a.id, swordTpl.id, {
    currentDurability: 100,
    maxDurability: 100,
    isSoulbound: true,
  });
  const oreStackA = await giveItem(a.id, oreTpl.id, { quantity: 6 });
  const badStackSwordA = await giveItem(a.id, swordTpl.id, { quantity: 2 });
  const healStackA = await giveItem(a.id, healPotTpl.id, { quantity: 2 });
  const stamPotA = await giveItem(a.id, stamPotTpl.id, { quantity: 1 });
  const otherItemB = await giveItem(b.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });

  // ── Equipment (/equipment) ────────────────────────────────────────────────
  await call('equip-init', 'a', 'POST /equipment/init');
  await call('inventory-list-initial', 'a', 'GET /inventory');

  await call('equip-missing', 'a', 'POST /equipment/equip', { itemId: missing, slot: 'main_hand' });
  await call('equip-other-owner', 'a', 'POST /equipment/equip', { itemId: otherItemB.id, slot: 'main_hand' });
  await call('equip-non-gear', 'a', 'POST /equipment/equip', { itemId: oreStackA.id, slot: 'main_hand' });
  await call('equip-wrong-slot', 'a', 'POST /equipment/equip', { itemId: swordA.id, slot: 'off_hand' });
  await call('equip-stacked', 'a', 'POST /equipment/equip', { itemId: badStackSwordA.id, slot: 'main_hand' });
  await call('equip-weapon-level', 'a', 'POST /equipment/equip', { itemId: highWepA.id, slot: 'main_hand' });
  await call('equip-armor-level', 'a', 'POST /equipment/equip', { itemId: highRingA.id, slot: 'ring' });

  const cSword = await giveItem(c.id, swordTpl.id, { currentDurability: 40, maxDurability: 100 });
  const cHeal = await giveItem(c.id, healPotTpl.id, { quantity: 1 });
  await db.player.update({ where: { id: c.id }, data: { isRecovering: true } });
  await call('equip-recovering', 'c', 'POST /equipment/equip', { itemId: cSword.id, slot: 'main_hand' });
  await call('unequip-recovering', 'c', 'POST /equipment/unequip', { slot: 'main_hand' });
  await call('use-recovering', 'c', 'POST /inventory/use', { itemId: cHeal.id });
  await db.player.update({ where: { id: c.id }, data: { isRecovering: false } });

  await call('equip-sword', 'a', 'POST /equipment/equip', { itemId: swordA.id, slot: 'main_hand' });
  await call('equip-swap', 'a', 'POST /equipment/equip', { itemId: swordA2.id, slot: 'main_hand' });
  await call('equip-backpack', 'a', 'POST /equipment/equip', { itemId: packA.id, slot: 'backpack' });
  await call('unequip-main-hand', 'a', 'POST /equipment/unequip', { slot: 'main_hand' });
  await call('unequip-empty-slot', 'a', 'POST /equipment/unequip', { slot: 'neck' });

  // ── Consumables (POST /inventory/use) ─────────────────────────────────────
  await call('use-missing', 'a', 'POST /inventory/use', { itemId: missing });
  await call('use-other-owner', 'a', 'POST /inventory/use', { itemId: otherItemB.id });
  await call('use-non-consumable', 'a', 'POST /inventory/use', { itemId: swordA.id });
  await call('use-combat-only', 'a', 'POST /inventory/use', { itemId: stamPotA.id });
  await db.player.update({ where: { id: a.id }, data: { currentHp: 1000 } });
  await call('use-full-hp', 'a', 'POST /inventory/use', { itemId: healStackA.id });

  await db.player.update({ where: { id: a.id }, data: { currentHp: 50 } });
  await call('use-heal-partial', 'a', 'POST /inventory/use', { itemId: healStackA.id });
  await db.player.update({ where: { id: a.id }, data: { currentHp: 50 } });
  await call('use-heal-last', 'a', 'POST /inventory/use', { itemId: healStackA.id });

  // ── Repair (POST /inventory/repair, /repair-equipped) ─────────────────────
  await call('repair-missing', 'a', 'POST /inventory/repair', { itemId: missing });
  await call('repair-other-owner', 'a', 'POST /inventory/repair', { itemId: otherItemB.id });
  await call('repair-non-gear', 'a', 'POST /inventory/repair', { itemId: oreStackA.id });
  await call('repair-full-durability', 'a', 'POST /inventory/repair', { itemId: daggerA.id });
  await call('repair-damaged', 'a', 'POST /inventory/repair', { itemId: swordA.id });
  await call('repair-destroyed', 'a', 'POST /inventory/repair', { itemId: fragileSwordA.id });

  await call('repair-equipped-none', 'a', 'POST /inventory/repair-equipped');
  await db.item.update({ where: { id: swordA.id }, data: { currentDurability: 20 } });
  await call('equip-for-repair', 'a', 'POST /equipment/equip', { itemId: swordA.id, slot: 'main_hand' });
  await call('repair-equipped-damaged', 'a', 'POST /inventory/repair-equipped');
  await call('unequip-after-repair', 'a', 'POST /equipment/unequip', { slot: 'main_hand' });

  const cTurnBank = await db.turnBank.findUniqueOrThrow({ where: { playerId: c.id } });
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: 0 } });
  await call('repair-no-turns', 'c', 'POST /inventory/repair', { itemId: cSword.id });
  await db.turnBank.update({ where: { playerId: c.id }, data: { currentTurns: cTurnBank.currentTurns } });

  // ── Wild-zone town gate refusals (still in Forest Edge) ──────────────────
  await call('sell-not-in-town', 'a', 'POST /inventory/sell', { itemId: daggerA.id });
  await call('sell-bulk-not-in-town', 'a', 'POST /inventory/sell/bulk', { itemIds: [daggerA.id] });
  await call('stash-deposit-not-in-town', 'a', 'POST /inventory/stash/deposit', { itemId: daggerA.id });
  await call('stash-deposit-batch-not-in-town', 'a', 'POST /inventory/stash/deposit/batch', { itemIds: [daggerA.id] });
  await call('stash-withdraw-not-in-town', 'a', 'POST /inventory/stash/withdraw', { itemId: daggerA.id });
  await call('stash-withdraw-batch-not-in-town', 'a', 'POST /inventory/stash/withdraw/batch', { itemIds: [daggerA.id] });

  // ── Travel to Millbrook (town) ────────────────────────────────────────────
  await call('travel-to-town', 'a', 'POST /zones/travel', { zoneId: a.homeTownId });

  // ── Sell (POST /inventory/sell, /sell/bulk) ───────────────────────────────
  await call('equip-for-sell-check', 'a', 'POST /equipment/equip', { itemId: swordA.id, slot: 'main_hand' });
  await call('sell-equipped', 'a', 'POST /inventory/sell', { itemId: swordA.id });
  await call('unequip-after-sell-check', 'a', 'POST /equipment/unequip', { slot: 'main_hand' });

  const stashedItemA = await giveItem(a.id, daggerTpl.id, { inStash: true, currentDurability: 100, maxDurability: 100 });
  await call('sell-missing', 'a', 'POST /inventory/sell', { itemId: missing });
  await call('sell-other-owner', 'a', 'POST /inventory/sell', { itemId: otherItemB.id });
  await call('sell-stashed', 'a', 'POST /inventory/sell', { itemId: stashedItemA.id });
  await call('sell-soulbound', 'a', 'POST /inventory/sell', { itemId: soulboundA.id });
  await call('sell-not-sellable', 'a', 'POST /inventory/sell', { itemId: unsellableA.id });
  await call('sell-bad-quantity', 'a', 'POST /inventory/sell', { itemId: oreStackA.id, quantity: 99 });
  await call('sell-partial-stack', 'a', 'POST /inventory/sell', { itemId: oreStackA.id, quantity: 2 });
  await call('sell-full-item', 'a', 'POST /inventory/sell', { itemId: daggerA.id });

  const bulk1 = await giveItem(a.id, daggerTpl.id, { currentDurability: 100, maxDurability: 100 });
  const bulk2 = await giveItem(a.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  await call('sell-bulk', 'a', 'POST /inventory/sell/bulk', { itemIds: [bulk1.id, bulk2.id, unsellableA.id] });

  // ── Stash (GET /stash, deposit, withdraw, batch) ──────────────────────────
  // Read the un-ordered stash when it holds one item. The batch operations
  // below capture multi-item state changes without assuming a SQL scan order.
  await call('stash-list-initial', 'a', 'GET /inventory/stash');

  await call('equip-for-stash-check', 'a', 'POST /equipment/equip', { itemId: swordA.id, slot: 'main_hand' });
  await call('stash-deposit-equipped', 'a', 'POST /inventory/stash/deposit', { itemId: swordA.id });
  await call('unequip-after-stash-check', 'a', 'POST /equipment/unequip', { slot: 'main_hand' });

  await call('stash-deposit-missing', 'a', 'POST /inventory/stash/deposit', { itemId: missing });
  await call('stash-deposit-other', 'a', 'POST /inventory/stash/deposit', { itemId: otherItemB.id });
  await call('stash-deposit-already', 'a', 'POST /inventory/stash/deposit', { itemId: stashedItemA.id });
  await call('stash-deposit-bad-qty', 'a', 'POST /inventory/stash/deposit', { itemId: oreStackA.id, quantity: 99 });
  await call('stash-deposit-partial', 'a', 'POST /inventory/stash/deposit', { itemId: oreStackA.id, quantity: 2 });
  await call('stash-deposit-full-merge', 'a', 'POST /inventory/stash/deposit', { itemId: oreStackA.id });
  await call('stash-deposit-gear', 'a', 'POST /inventory/stash/deposit', { itemId: swordA.id });

  const batchDep1 = await giveItem(a.id, daggerTpl.id, { currentDurability: 100, maxDurability: 100 });
  const batchDep2 = await giveItem(a.id, swordTpl.id, { currentDurability: 100, maxDurability: 100 });
  await call('stash-deposit-batch', 'a', 'POST /inventory/stash/deposit/batch', { itemIds: [batchDep1.id, batchDep2.id] });

  const stashedOre = await db.item.findFirstOrThrow({
    where: { ownerId: a.id, templateId: oreTpl.id, inStash: true },
  });
  await call('stash-withdraw-missing', 'a', 'POST /inventory/stash/withdraw', { itemId: missing });
  await call('stash-withdraw-not-in-stash', 'a', 'POST /inventory/stash/withdraw', { itemId: swordA2.id });
  await call('stash-withdraw-bad-qty', 'a', 'POST /inventory/stash/withdraw', { itemId: stashedOre.id, quantity: 99 });
  await call('stash-withdraw-partial', 'a', 'POST /inventory/stash/withdraw', { itemId: stashedOre.id, quantity: 1 });
  await call('stash-withdraw-merge', 'a', 'POST /inventory/stash/withdraw', { itemId: stashedOre.id });
  // findFirst in the original withdrawal response identifies gear by template.
  // Stash other swords while withdrawing this one to make the selected copy unique.
  await db.item.updateMany({ where: { ownerId: a.id, templateId: swordTpl.id, inStash: false },
    data: { inStash: true } })
  await call('stash-withdraw-gear', 'a', 'POST /inventory/stash/withdraw', { itemId: swordA.id });
  await call('stash-withdraw-batch', 'a', 'POST /inventory/stash/withdraw/batch', { itemIds: [batchDep1.id, batchDep2.id] });

  // Backpack full refusal on withdraw for user c
  await db.player.update({ where: { id: c.id }, data: { currentZoneId: c.homeTownId } });
  const cStashItem = await giveItem(c.id, daggerTpl.id, { inStash: true, currentDurability: 100, maxDurability: 100 });
  for (let i = 0; i < 24; i++) {
    await giveItem(c.id, daggerTpl.id, { currentDurability: 100, maxDurability: 100 });
  }
  await call('stash-withdraw-backpack-full', 'c', 'POST /inventory/stash/withdraw', { itemId: cStashItem.id });

  // ── Delete (DELETE /inventory/:id) ────────────────────────────────────────
  const backpackOre = await db.item.findFirstOrThrow({
    where: { ownerId: a.id, templateId: oreTpl.id, inStash: false },
  });
  await call('delete-missing', 'a', `DELETE /inventory/${missing}`);
  await call('delete-other-owner', 'a', `DELETE /inventory/${otherItemB.id}`);

  await call('equip-for-delete-check', 'a', 'POST /equipment/equip', { itemId: swordA.id, slot: 'main_hand' });
  await call('delete-equipped', 'a', `DELETE /inventory/${swordA.id}`);
  await call('unequip-after-delete-check', 'a', 'POST /equipment/unequip', { slot: 'main_hand' });

  await call('delete-partial-stack', 'a', `DELETE /inventory/${backpackOre.id}?quantity=1`);
  await call('delete-full-item', 'a', `DELETE /inventory/${swordA.id}`);

  // ── Pending Loot (GET /loot/:sessionId, POST /loot/claim) ─────────────────
  await call('loot-get-empty', 'a', `GET /inventory/loot/${missing}`);
  await call('loot-claim-expired', 'a', 'POST /inventory/loot/claim', {
    sessionId: missing,
    selectedIndices: [0],
  });
}
