// Original Forest Edge gear services with in-memory equipment and transactions.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const game = new URL('../../game/', import.meta.url);
const files = {
  shared,
  player: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  costs: ['packages/shared/src/utils/repairUtils.ts',
    'bc9241a66588b3be04e08100b9e0fb97d47a69602f91be19fa64cbcd1ec205d2'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  equipment: ['apps/api/src/services/equipmentService.ts',
    'a6ed7666b9df257ddbe706a4d0d17daedc38a23f3d62eb4311e147f10e62312c'],
  durability: ['apps/api/src/services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
  repair: ['apps/api/src/services/repairService.ts',
    'dd00afddf334c2bdb43bc7d6dfc2550410d219cdf55ebc135875e50c45cf19cf'],
  engine: ['packages/game-engine/src/inventory/sellPrice.ts',
    '8c03310bb677e95d9f5da342d141928b78b41d6e63d0b8f41b0b88097efc3ccf'],
  sale: ['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
};
const database = stub('export const Prisma = {}, prisma = {};');
const {urls, close} = pinned(fileURLToPath(game), files, {
  crypto: stub("let id = 0; export const randomUUID = () => 'kit-' + ++id;"),
  './ids': 'ids', '../constants/gameConstants': 'shared',
  '@pocketrealm/shared': stub(['shared', 'player', 'costs'].map(key =>
    `export * from '${new URL(files[key][0], game).href}';`).join('\n')),
  '@pocketrealm/database': database, '@pocketrealm/game-engine': 'engine',
  '../middleware/errorHandler': errors, './equipmentService': 'equipment',
  './cacheService': stub('export const cachedQuery = (_, read) => read(), invalidateCache = () => {};'),
  './turnBankService': stub('export function spendPlayerTurnsTx() { throw Error("Unexpected turn spend"); }'),
});
const {prisma} = await import(database);
const {ITEM_RARITY_CONSTANTS: {ORDER}} = await import(urls.shared);
const {ALL_EQUIPMENT_SLOTS} = await import(urls.player);
const {getAllItemTemplates} = await import(urls.items);
const {equipItem, getEquipmentStats} = await import(urls.equipment);
const {degradeEquippedDurabilityByHits, resolveExplorationDurabilityMultiplier, countCombatHits} =
  await import(urls.durability);
const {repairTurnCost, repairItemDurability, repairAllEquipped} = await import(urls.repair);
const {calculateSellPrice} = await import(urls.engine);
const {sellItem} = await import(urls.sale);
close();

const playerId = 'fixture';
const templates = getAllItemTemplates();
const gear = ['Rat Hide Gloves', 'Spider Silk Belt', 'Boar Hide Boots', 'Boar Tusk Mace']
  .map(name => templates.find(t => t.name === name));
assert.deepEqual(gear.map(t => t.slot), ['gloves', 'belt', 'boots', 'main_hand']);
assert.deepEqual(gear.map(t => t.maxDurability), [60, 60, 60, 90]);
assert.deepEqual(gear.map(t => t.sellPrice), [0, 0, 0, 20]);
assert.deepEqual(ORDER, ['common', 'uncommon', 'rare', 'epic', 'legendary']);

function instance(template, current, maximum = template.maxDurability, rarity = 1) {
  return {id: template.id, ownerId: playerId, template, quantity: 1, bonusStats: null,
    rarity: ORDER[rarity-1], currentDurability: current / 100, maxDurability: maximum};
}

function equipped(items) {
  return {findMany({where}) {
    assert.deepEqual(where, {playerId, itemId: {not: null}});
    return items.map(item => ({slot: item.template.slot, item}));
  }};
}

async function stats(mask) {
  assert.ok(mask < 16);
  const items = gear.map((t, i) => instance(t, mask & (1 << i) ? 1 : 0));
  prisma.playerEquipment = equipped(items);
  const result = await getEquipmentStats(playerId);
  // Empty slots and broken occupants must be equivalent, even at 0.01 remaining.
  prisma.playerEquipment = equipped(items.filter(item => item.currentDurability > 0));
  assert.deepEqual(await getEquipmentStats(playerId), result);
  const {attack, armor, health, dodge, ...other} = result;
  assert.ok(Object.values(other).every(x => x === 0));
  return [attack, armor, health, dodge];
}

async function requirements(kind, melee, broken) {
  const template = gear[kind-1];
  assert.ok(template && broken <= 1);
  const item = instance(template, broken ? 0 : 1);
  const {slot, tier, maxDurability} = template;
  let occupant = 'previous-copy';
  prisma.item = {findUnique: ({where}) => where.id === item.id ? item : null};
  prisma.player = {findUnique: () => ({characterLevel: 1})};
  prisma.playerSkill = {findUnique({where}) {
    assert.deepEqual(where.playerId_skillType, {playerId, skillType: 'melee'});
    return {level: melee};
  }};
  prisma.playerEquipment = {
    findMany: () => ALL_EQUIPMENT_SLOTS.map(slot => ({slot})),
    updateMany({where}) {
      assert.deepEqual(where, {playerId, itemId: item.id});
      return {count: 0};
    },
    upsert({where, update}) {
      assert.deepEqual(where.playerId_slot, {playerId, slot});
      occupant = update.itemId;
    },
  };
  let eligible = 1;
  try {
    await equipItem(playerId, item.id, slot);
  } catch (err) {
    if (err.code !== 'INSUFFICIENT_LEVEL') throw err;
    eligible = 0;
  }
  assert.equal(occupant, eligible ? item.id : 'previous-copy');
  return [maxDurability, eligible, repairTurnCost(tier, Boolean(broken))];
}

async function repair(maximum, rarity, advancedWord) {
  assert.ok(maximum <= 90 && ORDER[rarity-1]);
  const item = instance(maximum > 60 ? gear[3] : gear[0], 0, maximum, rarity);
  const writes = [];
  const tx = {
    playerEquipment: {updateMany({where, data}) {
      assert.deepEqual(where, {itemId: item.id});
      writes.push(['slot', data.itemId]);
    }},
    item: {
      delete({where}) { writes.push(['delete', where.id]); },
      updateMany({where, data}) {
        assert.deepEqual(where, {id: item.id, ownerId: playerId, currentDurability: 0, maxDurability: maximum});
        writes.push(['refill', data.currentDurability, data.maxDurability]);
        return {count: 1};
      },
    },
  };
  let draws = 0;
  const {newMax, destroyed} = await repairItemDurability(tx, item, () => {
    draws++;
    return advancedWord / 2**32;
  });
  assert.equal(draws, 1);
  assert.equal(destroyed, newMax === 0);
  assert.deepEqual(writes, destroyed ? [['slot', null], ['delete', item.id]] : [['refill', newMax, newMax]]);
  return [newMax];
}

const multipliers = ['trash', 'elite'].map(role => resolveExplorationDurabilityMultiplier(null, role));
assert.deepEqual(multipliers, [1, 1.5]);
assert.equal(resolveExplorationDurabilityMultiplier('prefix', 'trash'), multipliers[1]);

async function degrade(current, maximum, playerHits, mobHits, enhanced) {
  const items = gear.filter(t => maximum <= t.maxDurability).map(t => instance(t, current, maximum));
  // A repeated equipment reference must never double the loss or write.
  prisma.playerEquipment = equipped([...items, items[0]]);
  const writes = new Map();
  prisma.$transaction = run => run({item: {update({where, data}) {
    assert.ok(!writes.has(where.id));
    writes.set(where.id, data.currentDurability);
  }}});
  const losses = await degradeEquippedDurabilityByHits(playerId, playerHits, mobHits, multipliers[enhanced]);
  const results = [];
  for (const item of items) {
    const hits = item.template.itemType === 'weapon' ? playerHits : mobHits;
    const loss = losses.find(l => l.itemId === item.id);
    assert.equal(Boolean(loss), hits > 0);
    const value = loss?.newDurability ?? item.currentDurability;
    const remaining = Math.round(value * 100);
    const amount = Math.round((loss?.amount ?? 0) * 100);
    assert.equal(remaining, Math.max(0, current - amount));
    assert.equal(writes.get(item.id), value === item.currentDurability ? undefined : value);
    results.push([remaining, loss?.crossedWarningThreshold ? 1 : 0, loss?.isBroken ? 1 : 0]);
  }
  assert.equal(losses.length, new Set(losses.map(l => l.itemId)).size);
  return results;
}

async function wear(current, maximum, hits, enhanced) {
  assert.ok(maximum >= 1 && maximum <= 90 && current <= maximum * 100 && hits <= 500 && enhanced <= 1);
  const [first, ...others] = await degrade(current, maximum, hits, hits, enhanced);
  for (const other of others) assert.deepEqual(other, first);
  return first;
}

async function sale(kind, rarity, current, maximum) {
  const template = gear[kind-1];
  assert.ok(template && ORDER[rarity-1] && maximum >= 1 && maximum <= template.maxDurability && current <= maximum * 100);
  const item = instance(template, current, maximum, rarity);
  const quote = calculateSellPrice({baseSellPrice: template.sellPrice, rarity: item.rarity,
    currentDurability: item.currentDurability, maxDurability: maximum});
  let removed = false, gold = 0;
  prisma.$transaction = run => run({
    item: {
      findUnique: () => ({...item, equipment: [], isSoulbound: false, inStash: false}),
      delete({where}) { assert.equal(where.id, item.id); removed = true; },
    },
    player: {update({where, data}) {
      assert.equal(where.id, playerId);
      gold += data.gold.increment;
      return {gold};
    }},
  });
  if (quote) {
    assert.deepEqual(await sellItem(playerId, item.id), {goldEarned: quote, newGold: quote});
  } else {
    await assert.rejects(sellItem(playerId, item.id), {code: 'NOT_SELLABLE'});
  }
  assert.equal(removed, quote > 0);
  assert.equal(gold, quote);
  return [quote];
}

async function serviceChecks() {
  const full = gear.map(t => instance(t, t.maxDurability * 100));
  const skipped = await repairAllEquipped({playerEquipment: equipped(full)}, playerId,
    () => assert.fail('Full gear consumed a repair draw'));
  assert.deepEqual(skipped, {repaired: false, totalTurnCost: 0, items: []});
  const {playerHitsLanded, mobHitsLanded} = countCombatHits([
    {actor: 'combatantA', damage: 1}, {actor: 'combatantB', damage: 0},
    {actor: 'combatantB', damage: 2}, {actor: 'combatantA', damage: 2, evaded: true},
    {actor: 'combatantB'},
  ]);
  assert.deepEqual([playerHitsLanded, mobHitsLanded], [1, 2]);
  assert.deepEqual(await degrade(5, 60, playerHitsLanded, mobHitsLanded, 0),
    [[0, 0, 1], [0, 0, 1], [0, 0, 1], [2, 0, 0]]);
  prisma.$transaction = run => run({item: {findUnique: () => ({...full[3], equipment: [], isSoulbound: true})}});
  await assert.rejects(sellItem(playerId, full[3].id), {code: 'ITEM_SOULBOUND'});
}
await serviceChecks();

// The original services share their injected prisma singleton. Serialize requests.
const operations = [null, stats, requirements, repair, wear, sale];
let active = false;
export async function kit(op, ...args) {
  assert.ok([op, ...args].every(x => x === (x >>> 0)));
  const operation = operations[op];
  assert.ok(operation && args.length === operation.length);
  assert.ok(!active, 'Await the previous kit request');
  active = true;
  try {
    return await operation(...args);
  } finally {
    active = false;
  }
}
