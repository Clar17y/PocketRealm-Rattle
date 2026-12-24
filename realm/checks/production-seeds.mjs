// Only the pinned seed modules supply the browser expectations. No generated
// tables, game process, database or service replay are needed here.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {fileURLToPath} from 'node:url';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {values} = parseArgs({options: {game: {type: 'string'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
const {urls, close} = pinned(game, {
  shared,
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  recipes: ['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
  families: ['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
}, {crypto: stub('let n=0; export const randomUUID=()=>"fixture-"+ ++n;'),
  './ids': 'ids', '@pocketrealm/shared': 'shared'});

const {IDS} = await import(urls.ids);
for (const [group, entries] of Object.entries(IDS)) {
  for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
}
const {getAllItemTemplates} = await import(urls.items);
const {getAllRecipes} = await import(urls.recipes);
const {getAllMobFamilies} = await import(urls.families);
close();

const items = new Map(getAllItemTemplates().map(t => [t.id, t]));
const families = new Map(getAllMobFamilies().map(f => [f.id, f.name]));
const recipes = getAllRecipes();
const byOutput = new Map(recipes.map(r => [r.resultTemplateId, r]));
assert.deepEqual([items.size, families.size, recipes.length, byOutput.size], [303, 19, 196, 196]);
const first = [IDS.proc.copperIngot, IDS.proc.oakPlank, IDS.pots.minorHealthPotion,
  IDS.pots.minorStaminaPotion, IDS.gems.cutRuby, IDS.gems.cutResin, IDS.gems.cutAmber];
const order = [...first];
for (const stackable of [true, false]) {
  for (const key of byOutput.keys()) {
    if (!first.includes(key) && items.get(key).stackable === stackable) order.push(key);
  }
}
const rows = order.map((key, id) => {
  const t = items.get(key), r = byOutput.get(key);
  assert.equal(t.stackable, id < 59);
  assert.equal(families.has(r.mobFamilyId), r.isAdvanced);
  return {key, name: t.name, price: t.sellPrice, trade: r.skillType, level: r.requiredLevel,
    turns: r.turnCost, xp: r.xpReward, family: families.get(r.mobFamilyId) ?? null,
    inputs: r.materials.map(m => [m.quantity, items.get(m.templateId).name])};
});
console.log(JSON.stringify({revision, rows}));
