// Node 24, offline. Verify by default or regenerate with --write [--game PATH].
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
const {urls, close} = pinned(game, {
  shared,
  drops:['packages/database/prisma/seed-data/drops.ts',
    '127a186d703575d391c2f0a6919ddf87cb458e9e3007c24aba4202167f90242e'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items:['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  recipes:['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
  families:['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
}, {
  crypto:stub('let n = 0; export const randomUUID = () => "fixture-" + ++n;'),
  './ids':'ids', '@pocketrealm/shared':'shared',
});
// Recipes and items both capture IDs at import time. Retain their symbolic
// paths instead of persisting UUIDs or resolving ambiguous display names.
const {IDS} = await import(urls.ids);
for (const [group, entries] of Object.entries(IDS)) {
  for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
}
const {getAllItemTemplates} = await import(urls.items);
const {getAllRecipes} = await import(urls.recipes);
const {getAllMobFamilies} = await import(urls.families);
const {getAllDropTables} = await import(urls.drops);
close();
const templates = getAllItemTemplates(), recipes = getAllRecipes();
const families = getAllMobFamilies().map(f => f.id);

const skills = ['refining','alchemy','tanning','weaving','weaponsmithing','armorsmithing',
  'leatherworking','tailoring','jewelcrafting'];
const byId = new Map(templates.map(t => [t.id,t]));
const byOutput = new Map(recipes.map(r => [r.resultTemplateId,r]));
assert.equal(byId.size, templates.length);
assert.equal(byOutput.size, recipes.length);
assert.equal(new Set(recipes.map(r => r.id)).size, recipes.length);
assert.deepEqual([templates.length, recipes.length, families.length], [303,196,19]);

function uint(n, min, max, label) {
  assert.ok(Number.isInteger(n) && min <= n && n <= max, label + ': ' + n);
  return n;
}

for (const {resultTemplateId:key,materials} of recipes) {
  assert.ok(byId.has(key), 'Unknown output ' + key);
  assert.ok(Array.isArray(materials), key);
  uint(materials.length,1,3,key);
  assert.equal(new Set(materials.map(m => m.templateId)).size, materials.length, key);
}

// Check the actual published IDs, including order, against their seed definitions.
function rows(library, name, first, count) {
  const source = readFileSync(new URL('../' + library + '/src/data.rt', import.meta.url), 'utf8');
  assert.ok(source.startsWith('// Generated from ' + revision + ' '));
  const body = source.split('pub fn ' + name + '(')[1].split('Some(')[0];
  const result = [...body.matchAll(/^ +(\d+) => \((.+)\),/gm)].map(([,id,row], i) => {
    assert.equal(+id, first + i);
    return JSON.parse('[' + row + ']');
  });
  assert.equal(result.length, count);
  return result;
}

const raw = [IDS.res.copperOre, IDS.res.oakLog, IDS.res.forestSage, IDS.gems.roughRuby,
  IDS.gems.treeResin, IDS.gems.rawAmber];
const loot = [IDS.drop.ratTail, IDS.drop.ratPelt, IDS.drop.spiderSilk, IDS.drop.boarHide, IDS.drop.boarTusk];
const first = [IDS.proc.copperIngot, IDS.proc.oakPlank, IDS.pots.minorHealthPotion,
  IDS.pots.minorStaminaPotion, IDS.gems.cutRuby, IDS.gems.cutResin, IDS.gems.cutAmber];
const ordered = (prefix, keys) => [...prefix, ...keys.filter(k => !prefix.includes(k))];
const cuts = recipes.filter(r => r.resultTemplateId.startsWith('gems.cut'));
const gemKeys = ordered(first.slice(4), cuts.map(r => r.resultTemplateId));
const needed = new Set([...getAllDropTables().map(d => d.itemTemplateId), ...Object.values(IDS.res),
  ...cuts.map(r => r.materials[0].templateId)]);
const roster = ordered([...loot,...raw,IDS.pots.minorHealthPotion], templates.filter(t => needed.has(t.id)).map(t => t.id));
assert.equal(needed.size, 88);

// These display names have no like-named sprite at the pin.
const aliases = new Map([
  [IDS.pots.antivenomPotion, 'antivenom_potion'],
  [IDS.pots.manaPotion3, 'mana_potion'],
  [IDS.pots.greaterManaPotion, 'greater_mana_potion'],
]);
const icon = t => aliases.get(t.id) ?? t.name.toLowerCase().replaceAll(' ', '_');
assert.deepEqual(rows('roster','item',0,88), roster.map(key => {
  const t = byId.get(key);
  return [key,t.name,icon(t),t.tier,t.itemType === 'consumable'];
}));
assert.deepEqual(rows('relics','gem',0,15), gemKeys.map(key => {
  const t = byId.get(key), r = byOutput.get(key);
  assert.equal(r.skillType, 'refining');
  assert.equal(r.materials.length, 1);
  return [key,t.name,icon(t),uint(roster.indexOf(r.materials[0].templateId),0,87,key)];
}));

// The first 36 wardrobe kinds are the existing family unlocks. Their bit
// positions follow relics order, independent of the public recipe index.
assert.deepEqual(rows('roster','family',0,19).map(row => row[0]), families);
const advanced = recipes.filter(r => r.isAdvanced);
const bound = ordered([IDS.adv.ratHideGloves, IDS.adv.spiderSilkBelt, IDS.adv.boarHideBoots,
  IDS.wep.boarTuskMace], advanced.map(r => r.resultTemplateId));
const gear = ordered(bound, templates.filter(t => !t.stackable).map(t => t.id));
const pieces = [...rows('relics','piece',1,36), ...rows('wardrobe','piece',37,126)];
assert.deepEqual([advanced.length, bound.length, gear.length], [36,36,162]);
assert.deepEqual(pieces.map(row => row[0]), gear);
for (const [i,key] of gear.entries()) {
  const r = byOutput.get(key);
  assert.equal(byId.get(key).stackable, false);
  const family = i < bound.length ? uint(families.indexOf(r.mobFamilyId),0,18,key) : 19;
  assert.equal(pieces[i][5], family, key);
}

const stackKeys = recipes.filter(r => byId.get(r.resultTemplateId).stackable).map(r => r.resultTemplateId);
const equipmentKeys = recipes.filter(r => !byId.get(r.resultTemplateId).stackable).map(r => r.resultTemplateId);
const order = [...ordered(first, stackKeys), ...equipmentKeys];
assert.deepEqual([stackKeys.length, equipmentKeys.length, order.length], [59,137,196]);
assert.deepEqual(new Set(order), new Set(byOutput.keys()));

// app::goods reserves BASE + 88 through BASE + 247 for owned gear.
const BASE = 100_000_000, EXTRA = BASE + 248;
const initial = [...raw,...first,...loot];
const world = [...roster.slice(12), ...gemKeys.slice(3)];
const existing = new Set([...initial,...world]);
const added = stackKeys.filter(key => !existing.has(key));
const trophies = [IDS.trophy.alphaWolfFang, IDS.trophy.spiritEssence];
assert.deepEqual([initial.length, world.length, existing.size, added.length], [18,88,106,33]);
const cargo = new Map();
for (const [start,keys] of [[1,initial], [BASE,world], [EXTRA,[...added,...trophies]]]) {
  keys.forEach((key,i) => cargo.set(key, start + i));
}
assert.equal(cargo.size, 141);
assert.deepEqual(new Set(cargo.keys()), new Set(templates.filter(t => t.stackable).map(t => t.id)));
assert.deepEqual(new Set(recipes.flatMap(r => r.materials.map(m => m.templateId))
  .filter(key => !existing.has(key) && !added.includes(key))), new Set(trophies));

const parts = [...cargo].map(([key,id]) => {
  const t = byId.get(key), potion = t.itemType === 'consumable';
  assert.match(key, /^[a-zA-Z0-9_.]+$/);
  assert.match(t.name, /^[a-zA-Z0-9 ]+$/);
  assert.match(icon(t), /^[a-z0-9_]+$/);
  assert.equal(t.stackable, true);
  assert.equal(t.itemType, potion ? 'consumable' : 'resource');
  uint(t.tier,1,5,key);
  assert.equal(t.sellPrice, t.tier * (potion ? 2 : 1), key);
  const effect = t.consumableEffect;
  assert.equal(effect !== null, potion, key);
  if (potion) {
    assert.equal(byOutput.get(key).skillType, 'alchemy');
    assert.ok(['heal_flat','restore_stamina','restore_mana','cleanse_magic_dot',
      'buff_attack','buff_defence'].includes(effect.type), key);
  }
  const scale = effect?.type === 'buff_attack' ? 100 : 1;
  const value = effect ? uint(effect.value * scale,1,0xffffffff,key) : 0;
  const duration = uint(effect?.duration ?? 0,0,0xffffffff,key);
  assert.equal(duration > 0, effect?.type.startsWith('buff_') ?? false);
  return [id,key,t.name,icon(t),t.sellPrice,t.tier,effect?.type ?? '',value,duration];
});
assert.equal(parts.filter(p => p[6]).length, 14);
assert.deepEqual(parts.find(p => p[1] === IDS.pots.elixirOfPower).slice(6), ['buff_attack',25,5]);

const entries = order.map((key,id) => {
  const r = byOutput.get(key);
  const skill = uint(skills.indexOf(r.skillType),0,8,key);
  const required = uint(r.requiredLevel,1,100,key);
  const turns = uint(r.turnCost,1,110,key);
  const xp = uint(r.xpReward,1,140,key);
  const equipment = gear.indexOf(key) + 1, output = cargo.get(key) ?? 0;
  assert.equal(equipment > 0, id >= stackKeys.length, key);
  assert.equal(output > 0, id < stackKeys.length, key);
  assert.equal(r.isAdvanced, equipment > 0 && equipment <= bound.length, key);
  assert.equal(r.soulbound, r.isAdvanced, key);
  assert.equal(r.mobFamilyId !== null, r.isAdvanced, key);
  const inputs = r.materials.map(({templateId,quantity}) => {
    assert.ok(cargo.has(templateId) && templateId !== key, key + ' ingredient ' + templateId);
    return [cargo.get(templateId),uint(quantity,1,10,key)];
  });
  while (inputs.length < 3) inputs.push([0,0]);
  return [skill,required,turns,xp,r.isAdvanced,equipment,output,inputs];
});
assert.deepEqual(entries.slice(0,7), [1,2,3,3,4,5,6].map((input,i) =>
  [Number(i === 2 || i === 3),1,5,i < 2 ? 8 : 6,false,0,i+7,[[input,2],[0,0],[0,0]]]));
const perSkill = skills.map((_,i) => entries.filter(r => r[0] === i).length);
assert.deepEqual(perSkill, [30,14,9,6,27,27,28,30,25]);
const millbrook = entries.filter(r => r[1] <= 20);
assert.deepEqual([millbrook.length, millbrook.filter(r => r[6]).length], [157,50]);
assert.deepEqual([Math.max(...recipes.map(r => r.materials.length)),
  Math.max(...recipes.flatMap(r => r.materials.map(m => m.quantity))),
  Math.max(...recipes.map(r => r.turnCost)), Math.max(...recipes.map(r => r.xpReward))], [3,10,110,140]);

const output = [
  '// Generated from ' + revision + ' by node realm/checks/artisan.mjs --write\n',
  'pub const COUNT: u32 = ' + entries.length + ';',
  'pub const STACKS: u32 = ' + stackKeys.length + ';',
  'pub const PARTS: u32 = ' + parts.length + ';',
  'pub const EXTRA: u32 = 100_000_248;\n',
  '#[derive(Clone, Copy, Debug, PartialEq, Eq)]',
  'pub struct Recipe {',
  '    pub id: u32,',
  '    pub skill: u32,',
  '    pub required: u32,',
  '    pub turns: u32,',
  '    pub xp: u32,',
  '    pub advanced: bool,',
  '    pub equipment: u32,',
  '    pub output: u32,',
  '    pub inputs: [(u32, u32); 3],',
  '}\n',
  '#[derive(Clone, Copy, Debug, PartialEq, Eq)]',
  'pub struct Part {',
  '    pub id: u32,',
  "    pub key: &'static str,",
  "    pub name: &'static str,",
  "    pub icon: &'static str,",
  '    pub price: u32,',
  '    pub tier: u32,',
  "    pub effect: &'static str,",
  '    /// Whole percentage points for buff_attack, seed units otherwise.',
  '    pub value: u32,',
  '    pub duration: u32,',
  '}\n',
  '#[total]',
  'pub fn recipe(id: u32) -> Option<Recipe>',
  '    ensures outside { 196 ≤ id → result ≡ None }',
  '{',
  '    if id >= COUNT { return None; }',
  '    let (skill, required, turns, xp, advanced, equipment, output, inputs) = match id {',
  ...entries.map((row,id) => {
    const inputs = row[7].map(pair => '(' + pair.join(', ') + ')');
    return '        ' + id + ' => (' + row.slice(0,7).join(', ') + ', [' + inputs.join(', ') + ']),';
  }),
  '        _ => return None,',
  '    };',
  '    Some(Recipe { id, skill, required, turns, xp, advanced, equipment, output, inputs })',
  '}\n',
  '#[total]',
  'pub fn recipe_for(kind: u32) -> Option<Recipe> {',
  '    let id = match kind {',
  ...gear.flatMap((key,index) => {
    const id = order.indexOf(key);
    return id < 0 ? [] : ['        ' + (index + 1) + ' => ' + id + ','];
  }),
  '        _ => return None,',
  '    };',
  '    recipe(id)',
  '}\n',
  '#[total]',
  'pub fn part(key: u32) -> Option<Part>',
  '    ensures absent { key ≡ 0 → result ≡ None }',
  '    ensures outside { 100000282 < key → result ≡ None }',
  '{',
  '    if key == 0 || key > 100_000_282 { return None; }',
  '    let (stable, name, icon, price, tier, effect, value, duration) = match key {',
  ...parts.map(([id,...row]) =>
    '        ' + id + ' => (' + row.map(x => JSON.stringify(x)).join(', ') + '),'),
  '        _ => return None,',
  '    };',
  '    Some(Part { id: key, key: stable, name, icon, price, tier, effect, value, duration })',
  '}\n',
  '#[total]',
  'pub fn part_key(index: u32) -> u32',
  '    ensures outside { 141 ≤ index → result ≡ 0 }',
  '{',
  '    if index >= PARTS { return 0; }',
  '    if index < 18 { return index + 1; }',
  '    if index < 106 { return 100_000_000 + (index - 18); }',
  '    EXTRA + (index - 106)',
  '}\n',
].join('\n');

const target = new URL('../artisan/src/data.rt', import.meta.url);
if (values.write) writeFileSync(target, output);
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Artisan differs. Regenerate with --write.');
console.log(JSON.stringify({revision, recipes:entries.length, stacks:stackKeys.length,
  equipment:equipmentKeys.length, advanced:bound.length, parts:parts.length,
  perSkill:Object.fromEntries(skills.map((s,i) => [s,perSkill[i]])), millbrook:millbrook.length,
  added:parts.filter(([id]) => id >= EXTRA).map(([id,key,,icon,price]) => ({id,key,icon,price})),
  aliases:Object.fromEntries(aliases), sha256:createHash('sha256').update(output).digest('hex')}));
