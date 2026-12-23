// One completed Forest Edge site, with an empty bag and no live services.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const game = new URL('../../game/', import.meta.url);
const files = {
  shared,
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  families: ['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  recipes: ['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
  chests: ['packages/database/prisma/seed-data/chests.ts',
    'c13858c09f936adc11d96e28dd341912e6762eebd5aa59d67aa7879ff7d5c407'],
  capacity: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
    '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  encounter: ['packages/game-engine/src/exploration/encounterChest.ts',
    '6f872b08a204a36617296e687cff4bc1ceee99822dbe71988ab98fe1161d5648'],
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  weighted: ['apps/api/src/utils/pickWeighted.ts',
    'b2a0d9d4d9bbbe0f1872568e4d3e1604c9d7b37cd07e5a9daf29fac525bc4ae8'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  drops: ['apps/api/src/services/dropRollingService.ts',
    '5165bc55e01eabad3f01af5f18a9fcdbc82287e2ebae31633b23deab4a602352'],
  chest: ['apps/api/src/services/chestService.ts',
    '2a30377b4c18eef997b3e0ca033539f482bcc284f4a9bf1b6d819f2714034362'],
};
const {urls, close} = pinned(fileURLToPath(game), files, {
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  './ids': 'ids', '@pocketrealm/database': database, '@pocketrealm/shared': 'shared',
  '@pocketrealm/game-engine': stub(`
    export * from '${new URL(files.capacity[0], game).href}';
    export * from '${new URL(files.encounter[0], game).href}';
  `),
  '../middleware/errorHandler': errors, '../utils/random': 'random',
  '../utils/pickWeighted.js': 'weighted', './inventoryService': 'inventory',
  './dropRollingService': 'drops',
  './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = () => false;'),
});
const {IDS} = await import(urls.ids);
const {getAllItemTemplates} = await import(urls.items);
const {getAllMobFamilies} = await import(urls.families);
const {getAllRecipes} = await import(urls.recipes);
const {getAllChestDropTables} = await import(urls.chests);
const {grantEncounterSiteChestRewardsTx} = await import(urls.chest);
close();

const zoneId = IDS.zones.forestEdge;
const families = [IDS.families.vermin, IDS.families.spiders, IDS.families.boars];
const familyById = new Map(getAllMobFamilies().map(f => [f.id, f]));
const templates = new Map(getAllItemTemplates().map(t => [t.id, t]));
export const stacks = ['Rat Tail', 'Rat Pelt', 'Spider Silk', 'Boar Hide', 'Boar Tusk',
  'Copper Ore', 'Oak Log', 'Forest Sage', 'Rough Ruby', 'Tree Resin', 'Raw Amber', 'Minor Health Potion'];
const gear = ['Rat Hide Gloves', 'Spider Silk Belt', 'Boar Hide Boots', 'Boar Tusk Mace'];

// Unordered chest queries retain seed order, including Tusk before Hide.
const entries = getAllChestDropTables()
  .filter(e => families.includes(e.mobFamilyId) && (e.zoneId === null || e.zoneId === zoneId))
  .map(e => ({...e, itemTemplate:templates.get(e.itemTemplateId),
    mobFamily:familyById.get(e.mobFamilyId), zone:e.zoneId ? {name:'Forest Edge'} : null}));
for (const {itemTemplate:t} of entries) {
  assert.ok(t.stackable && stacks.includes(t.name), 'Unmapped chest item ' + t.name);
}
const recipes = getAllRecipes().filter(r => r.isAdvanced && families.includes(r.mobFamilyId))
  .map(r => ({...r, resultTemplate:templates.get(r.resultTemplateId)}))
  .sort((a, b) => a.requiredLevel - b.requiredLevel || a.id.localeCompare(b.id));
const code = r => gear.indexOf(r.resultTemplate.name) + 1;
const pool = id => recipes.filter(r => r.mobFamilyId === id);
assert.deepEqual(families.map(id => pool(id).map(code)), [[1], [2], [3, 4]]);

function transaction(known, rows, learned) {
  const knownIds = recipes.filter(r => known & (1 << (code(r)-1))).map(r => r.id);
  return {
    chestDropTable: {findMany({where}) {
      const {mobFamilyId, zoneId, chestRarity} = where;
      const rarities = chestRarity.in ?? [chestRarity];
      return entries.filter(e => e.mobFamilyId === mobFamilyId && e.zoneId === zoneId
        && rarities.includes(e.chestRarity));
    }},
    craftingRecipe: {findMany({where, orderBy}) {
      assert.equal(where.isAdvanced, true);
      assert.deepEqual(orderBy, [{requiredLevel:'asc'}, {id:'asc'}]);
      return pool(where.mobFamilyId);
    }},
    playerRecipe: {
      findMany({where}) {
        assert.equal(where.playerId, 'fixture');
        return knownIds.filter(id => where.recipeId.in.includes(id)).map(recipeId => ({recipeId}));
      },
      create({data}) {
        assert.equal(data.playerId, 'fixture');
        assert.ok(!knownIds.includes(data.recipeId));
        learned.push(data.recipeId);
        return data;
      },
    },
    itemTemplate: {
      findMany: ({where}) => where.id.in.map(id => templates.get(id)),
      findUnique: ({where}) => templates.get(where.id),
    },
    item: {
      findMany: () => [...rows.values()],
      findFirst: ({where}) => rows.get(where.templateId) ?? null,
      create({data}) {
        const id = data.templateId;
        assert.equal(data.ownerId, 'fixture');
        assert.equal(data.rarity, 'common');
        assert.ok(!rows.has(id));
        rows.set(id, {id, ...data});
        return rows.get(id);
      },
      update: ({where, data}) => Object.assign(rows.get(where.id), data),
    },
  };
}

// Await grants serially. The original code calls Math.random across async writes.
let active = false;
async function opened(family, rooms, automatic, elite, known, seed, rows, availableSlots) {
  assert.ok([family, rooms, automatic, elite, known, seed].every(x => x === (x >>> 0)));
  assert.ok(family < 3 && rooms >= 1 && rooms <= 2 && automatic >= 1 && automatic <= rooms);
  assert.ok(elite <= 10 && known <= 15);
  const learned = [];
  const original = Math.random;
  let result, draws = 0;
  assert.ok(!active, 'Await the previous chest before starting another');
  active = true;
  try {
    Math.random = () => {
      draws++;
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 2**32;
    };
    result = await grantEncounterSiteChestRewardsTx(transaction(known, rows, learned), {
      playerId:'fixture', zoneId, mobFamilyId:families[family], totalRooms:rooms,
      autoResolvedBonusRooms:automatic, defeatedPromotedRoleCounts:{elite}, availableSlots,
    });
  } finally {
    Math.random = original;
    active = false;
  }
  return {result, learned, seed, draws};
}

export async function limitedChest(family, seed, stock, free) {
  const rows = new Map();
  const codes = [14,15,16,17,18,1,2,3,4,5,6,9];
  const slots = [...templates.values()].filter(t => stacks.includes(t.name));
  const codeFor = t => codes[stacks.indexOf(t.name)];
  for (const t of slots) {
    const quantity = stock[codeFor(t)-1];
    if (quantity) rows.set(t.id, {id:t.id, templateId:t.id, quantity, rarity:'common'});
  }
  const {result, seed:end} = await opened(family, 1, 1, 0, 0, seed, rows, free);
  const granted = [...stock];
  for (const t of slots) granted[codeFor(t)-1] = rows.get(t.id)?.quantity ?? 0;
  const waiting = result.overflow.map(item => {
    const t = templates.get(item.templateId);
    const key = t.stackable ? codeFor(t) : 19 + 5*gear.indexOf(t.name);
    assert.ok((t.stackable || gear.includes(t.name)) && key && item.rarity === 'common');
    return [key, item.quantity];
  });
  // The original accumulator lists rolled non-stackables even if no row
  // was created. Count ownership from the transaction, never from the log.
  const piece = result.loot.map(d => templates.get(d.itemTemplateId)).find(t => !t.stackable && rows.has(t.id));
  const recipe = result.recipeUnlocked ? 1 << gear.indexOf(result.recipeUnlocked.recipeName) : 0;
  return {seed:end, stock:granted, waiting, granted:piece ? 5*gear.indexOf(piece.name) : -1, recipe};
}

export async function chest(family, rooms, automatic, elite, known, seed) {
  const rows = new Map();
  const openedChest = await opened(family, rooms, automatic, elite, known, seed, rows, stacks.length + 1);
  const {result, learned, draws} = openedChest;
  seed = openedChest.seed;
  const {materialRolls, recipeUnlocked:recipe, loot} = result;
  assert.equal(result.chestRarity, rooms === 1 ? 'common' : 'uncommon');
  assert.deepEqual(result.overflow, []);
  assert.equal(result.slotsConsumed, rows.size);
  assert.equal(loot.length, rows.size);
  assert.deepEqual(learned, recipe ? [recipe.recipeId] : []);
  const learnedCode = recipe ? gear.indexOf(recipe.recipeName) + 1 : 0;
  if (recipe) assert.ok(learnedCode > 0);
  const counts = stacks.map(() => 0);
  let gearCode = 0;
  for (const {itemTemplateId:id, quantity, rarity} of loot) {
    const {name, stackable} = templates.get(id);
    assert.equal(rarity, 'common');
    assert.equal(rows.get(id).quantity, quantity);
    if (stackable) {
      assert.ok(stacks.includes(name), name);
      counts[stacks.indexOf(name)] = quantity;
    } else {
      assert.ok(!recipe && !gearCode && gear.includes(name), name);
      assert.equal(quantity, 1);
      gearCode = gear.indexOf(name) + 1;
    }
  }
  // Common has only a potion after seeding. Its signature falls back to
  // uncommon, and its ordinary and elite material pools consume no draws.
  // Each actual drop takes two draws, even for a singleton or fixed quantity.
  const drops = 1 + elite + (rooms === 2 ? materialRolls : 0);
  assert.equal(draws, 1 + 2*drops + 2 + (gearCode ? 3 : 0));
  return [seed, materialRolls, learnedCode, gearCode, ...counts];
}
