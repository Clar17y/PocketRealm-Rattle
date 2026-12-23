// Forest Edge settlement, after the family draw. No live player, database or event effects.
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const game = new URL('../../game/', import.meta.url);
const fixture = existsSync(game) ? game : new URL('../../../turns-lab/', import.meta.url);
const {urls, close} = pinned(fileURLToPath(fixture), {
  shared,
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  resources: ['packages/database/prisma/seed-data/resources.ts',
    'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  recipes: ['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
  capacity: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
    '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  loot: ['apps/api/src/services/cacheLootService.ts',
    '34546e2bddd169d7fe0e9b0a681f73c6e2a4a5f422f8f9cddbbf799a9333200f'],
  events: ['packages/shared/src/constants/worldEventTemplates.ts',
    '3c755e696355608aa4e096811b19d5dff8ae4fc8b5e75960ffcb819759dac433'],
}, {
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  './ids': 'ids', '@pocketrealm/database': database, '@pocketrealm/shared': 'shared',
  '@pocketrealm/game-engine': 'capacity', '../middleware/errorHandler': errors,
  '../utils/random': 'random', './inventoryService': 'inventory',
  './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = tx => tx.champion;'),
});
const {IDS} = await import(urls.ids);
const {getAllResourceNodes} = await import(urls.resources);
const {getAllItemTemplates} = await import(urls.items);
const {getAllRecipes} = await import(urls.recipes);
const {ITEM_RARITY_CONSTANTS} = await import(urls.shared);
const {grantCacheLootTx} = await import(urls.loot);
const {randomIntInclusive} = await import(urls.random);
const {WORLD_EVENT_TEMPLATES} = await import(urls.events);
close();

const zoneId = IDS.zones.forestEdge;
const families = [IDS.families.vermin, IDS.families.spiders, IDS.families.boars];
const gems = [IDS.gems.cutRuby, IDS.gems.cutResin, IDS.gems.cutAmber];
const gear = ['Rat Hide Gloves', 'Spider Silk Belt', 'Boar Hide Boots', 'Boar Tusk Mace'];
const nodes = getAllResourceNodes().filter(n => n.zoneId === zoneId);
const templates = getAllItemTemplates();
const byId = new Map(templates.map(t => [t.id, t]));
// Keep seed order through the join. The service filters refining recipes by
// raw materials (Ruby, Amber, Resin), independently of the wire order above.
const recipes = getAllRecipes().map(r => ({...r, resultTemplate:byId.get(r.resultTemplateId)}));
const refining = recipes.filter(r => r.skillType === 'refining');
const soulbound = families.map(id => recipes.filter(r => r.soulbound && r.mobFamilyId === id));
assert.deepEqual(soulbound.map(pool => pool.map(r => r.resultTemplate.name)),
  [[gear[0]], [gear[1]], [gear[2], gear[3]]]);
assert.deepEqual(gems.map(id => byId.get(id).name), ['Cut Ruby', 'Cut Resin', 'Cut Amber']);

function transaction(champion, rows) {
  return {
    champion:!!champion,
    resourceNode: {findMany({where}) {
      assert.equal(where.zoneId, zoneId);
      return nodes;
    }},
    itemTemplate: {
      findMany: ({where}) => templates.filter(t => t.itemType === where.itemType && where.name.in.includes(t.name)),
      findUnique: ({where}) => byId.get(where.id),
    },
    craftingRecipe: {findMany({where}) {
      if (where.skillType === 'refining') return refining;
      assert.equal(where.soulbound, true);
      if (where.mobFamily) {
        assert.equal(where.mobFamily.zoneMappings.some.zoneId, zoneId);
        return recipes.filter(r => r.soulbound && families.includes(r.mobFamilyId));
      }
      return soulbound[families.indexOf(where.mobFamilyId)];
    }},
    item: {
      findMany: () => [...rows.values()],
      findFirst: ({where}) => rows.get(where.templateId) ?? null,
      create({data}) {
        const id = data.templateId;
        assert.equal(data.ownerId, 'fixture');
        assert.ok(!rows.has(id));
        rows.set(id, {id, ...data});
        return rows.get(id);
      },
      update({where, data}) {
        return Object.assign(rows.get(where.id), data);
      },
    },
  };
}

function stream(seed) {
  assert.equal(seed >>> 0, seed);
  const state = {seed, draws:0};
  state.random = () => {
    state.draws++;
    state.seed = (Math.imul(state.seed, 1664525) + 1013904223) >>> 0;
    return state.seed / 2**32;
  };
  return state;
}

// Await each cache before starting the next one. The original service draws
// on both sides of asynchronous stack writes.
async function opened(family, champion, seed, availableSlots, rows) {
  assert.ok([0,1,2].includes(family) && [0,1].includes(champion));
  const rng = stream(seed);
  const original = Math.random;
  let result;
  try {
    Math.random = rng.random;
    result = await grantCacheLootTx(transaction(champion, rows), {
      playerId:'fixture', zoneId, mobFamilyId:families[family], luck:0, availableSlots,
    });
  } finally {
    Math.random = original;
  }
  return {result, rng};
}

export async function limitedCache(family, champion, seed, counts, free) {
  const rows = new Map();
  gems.forEach((id, i) => {
    if (counts[i]) rows.set(id, {id, templateId:id, quantity:counts[i], rarity:'common'});
  });
  const {result, rng} = await opened(family, champion, seed, free, rows);
  const waiting = result.overflow.map(item => {
    const slot = gems.indexOf(item.templateId);
    if (slot >= 0) return [11 + slot, item.quantity];
    const kind = gear.indexOf(item.templateName);
    const tier = ITEM_RARITY_CONSTANTS.ORDER.indexOf(item.rarity);
    assert.ok(kind >= 0 && tier >= 0 && item.quantity === 1);
    return [19 + 5*kind + tier, 1];
  });
  const worn = result.soulboundItem;
  const granted = worn && rows.has(worn.itemTemplateId)
    ? 5*gear.indexOf(worn.name) + ITEM_RARITY_CONSTANTS.ORDER.indexOf(worn.rarity) : -1;
  const normal = await cache(family, champion, seed);
  return {seed:rng.seed, counts:gems.map(id => rows.get(id)?.quantity ?? 0), granted, waiting,
    fallback:normal[3] === 0 && !!worn};
}

export async function cache(family, champion, seed) {
  const rows = new Map();
  const {rng, result} = await opened(family, champion, seed, 4, rows);
  const {materials, soulboundItem:item, slotsConsumed, overflow} = result;
  assert.deepEqual(overflow, []);
  assert.equal(slotsConsumed, rows.size);
  assert.equal(rows.size, materials.length + Number(!!item));
  const counts = [0,0,0];
  for (const {itemTemplateId:id, quantity} of materials) {
    assert.ok(gems.includes(id) && quantity > 0);
    assert.equal(rows.get(id).quantity, quantity);
    counts[gems.indexOf(id)] = quantity;
  }
  const gearCode = item ? gear.indexOf(item.name) + 1 : 0;
  const rarityCode = item ? ITEM_RARITY_CONSTANTS.ORDER.indexOf(item.rarity) + 1 : 0;
  if (item) {
    assert.ok(gearCode && rarityCode);
    assert.equal(rows.get(item.itemTemplateId).rarity, item.rarity);
  }
  const total = counts[0] + counts[1] + counts[2];
  assert.ok(total >= 2 + champion && total <= 4 + champion);
  assert.equal(rng.draws, total + (item ? 4 : 2));
  return [...counts, gearCode, rarityCode, rng.seed];
}

const eligible = WORLD_EVENT_TEMPLATES.filter(t => t.scope === 'zone' && t.targeting === 'zone');
assert.deepEqual(eligible.map(t => t.title), [
  'Bountiful Harvest', 'Barren Lands', 'Lucky Finds', 'Picked Clean', 'Frenzy',
  'Scorched Earth', 'Fortified Beasts', 'Weakened Foes', 'Swarming', 'Thinning Herd',
]);
export const eventCount = eligible.length;

// Project explorationOutcomeService's event_discovery with no available boss.
// Even a successful boss roll falls through. Stop before spawnWorldEvent.
export function event(seed) {
  const rng = stream(seed);
  const original = Math.random;
  try {
    Math.random = rng.random;
    Math.random();
    const code = eventCount ? randomIntInclusive(0, eventCount - 1) + 1 : 0;
    return [code, rng.seed];
  } finally {
    Math.random = original;
  }
}
