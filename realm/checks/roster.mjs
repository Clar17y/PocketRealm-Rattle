// Node 24, offline. Check by default or regenerate with --write [--game PATH].
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const hash = data => createHash('sha256').update(data).digest('hex');
const seed = execFileSync('git', ['-C', game, 'show', revision + ':packages/database/prisma/seed.ts']);
assert.equal(hash(seed), 'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2');
const files = {shared};
for (const [key, digest] of Object.entries({
  ids:'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa',
  mobs:'5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea',
  families:'226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa',
  resources:'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36',
  items:'1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444',
  drops:'127a186d703575d391c2f0a6919ddf87cb458e9e3007c24aba4202167f90242e',
})) files[key] = ['packages/database/prisma/seed-data/' + key + '.ts', digest];
const source = pinned(game, files, {
  crypto:stub('let n = 0; export const randomUUID = () => ++n;'),
  './ids':'ids', '@pocketrealm/shared':'shared',
});
// The original UUIDs are fresh per seeding. Keep their symbolic IDS paths
// across all joins, including item templates initialized at import time.
const {IDS} = await import(source.urls.ids);
for (const [group, entries] of Object.entries(IDS)) {
  for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
}
const {GEM_CONSTANTS, GEM_CRIT_CONSTANTS, levelToGemTier} = await import(source.urls.shared);
const {getAllMobTemplates} = await import(source.urls.mobs);
const {getAllMobFamilies, getAllMobFamilyMembers, getAllZoneMobFamilies} = await import(source.urls.families);
const {getAllResourceNodes} = await import(source.urls.resources);
const {getAllItemTemplates} = await import(source.urls.items);
const {getAllDropTables} = await import(source.urls.drops);
source.close();

const zoneSource = section(seed.toString(), 'const explorationTiers =', 'const zonesWithFlavor');
const zones = compileFunction(stripTypeScriptTypes(zoneSource) + '\nreturn zones;', ['IDS'])(IDS);
const all = getAllMobTemplates();
const mobs = all.filter(m => !m.isExpeditionMob);
const families = getAllMobFamilies(), members = getAllMobFamilyMembers(), sites = getAllZoneMobFamilies();
const nodes = getAllResourceNodes(), drops = getAllDropTables();
const templates = getAllItemTemplates();

const local = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const atlas = local('../atlas/src/lib.rt'), wilds = local('../wilds/src/lib.rt');
function section(text, start, stop) {
  const i = text.indexOf(start), j = text.indexOf(stop, i + start.length);
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}
function indexBy(rows, key) {
  const index = new Map(rows.map((r, i) => [r[key], i]));
  assert.equal(index.size, rows.length, 'duplicate ' + key);
  return value => {
    assert.ok(index.has(value), 'unknown ' + key + ' ' + value);
    return index.get(value);
  };
}
const zoneId = indexBy(zones, 'id'), familyId = indexBy(families, 'id');
const memberIndex = indexBy(members, 'mobTemplateId');
const member = m => members[memberIndex(m.id)];
const mobId = indexBy(mobs, 'id');
const snake = name => name.toLowerCase().replaceAll(' ', '_');
const zoneConst = z => snake(z.name).toUpperCase();
function u32(n, min = 0, max = 0xffffffff) {
  assert.ok(Number.isInteger(n) && min <= n && n <= max, 'outside integer bounds ' + n);
  return n;
}
function scaled(value, scale = 100) {
  const units = u32(Math.round(value * scale), 1, scale);
  assert.equal(units / scale, value);
  return units;
}

assert.deepEqual([zones.length, all.length, mobs.length, members.length, families.length,
  sites.length, nodes.length, drops.length], [11, 139, 107, 139, 19, 27, 25, 318]);
assert.deepEqual(zones.filter(z => z.zoneType === 'town').map(z => zoneId(z.id)), [0, 7]);
assert.ok(atlas.includes('pub const ZONE_COUNT: u32 = 11;'));
const atlasNames = section(atlas, 'pub fn name(', 'pub fn description(');
const atlasStats = section(atlas, 'fn stats(', 'pub fn difficulty(');
const difficulty = new Map();
for (const [,ids,level] of atlasStats.matchAll(/^ +([\d |]+) => \((\d+),/gm)) {
  for (const id of ids.split('|')) difficulty.set(Number(id), Number(level));
}
assert.ok(atlasStats.includes('_ => (0, 0, 0, 0)'));
for (const [i,z] of zones.entries()) {
  assert.ok(atlas.includes('pub const ' + zoneConst(z) + ': u32 = ' + i + ';'));
  assert.ok(atlasNames.includes('        ' + i + ' => "' + z.name + '",'));
  assert.equal(difficulty.get(i) ?? 0, z.difficulty);
  if (z.zoneType === 'wild') assert.deepEqual(z.explorationTiers, {1:0, 2:25, 3:50, 4:75});
}
assert.deepEqual(all.map(m => m.id), Object.values(IDS.mobs));
for (const m of all) {
  assert.equal(m.isExpeditionMob, member(m).role.startsWith('expedition_'));
  assert.equal(m.isExpeditionMob, m.id.startsWith('mobs.exp'));
}
assert.deepEqual(mobs.filter(m => m.isBoss).map(m => m.id), [IDS.mobs.alphaWolf, IDS.mobs.ancientSpirit]);
assert.equal(mobs.filter(m => m.damageType === 'magic').length, 22);
// Site order comes from the zone-family join. Member order inside each
// zone/family must also be recoverable by walking the filtered mob slots.
for (const s of sites) {
  const ids = mobs.filter(m => m.zoneId === s.zoneId && member(m).mobFamilyId === s.mobFamilyId).map(m => m.id);
  assert.ok(ids.length >= 3);
  assert.deepEqual(members.map(m => m.mobTemplateId).filter(id => ids.includes(id)), ids);
}

// Match existing numeric slots, HP/name/icon aliases and base rotation,
// keeping the old Forest Edge sequence intact.
const stats = m => [m.level, m.hp, m.accuracy, m.defence, m.magicDefence,
  m.evasion, m.damageMin, m.damageMax, m.xpReward];
const icon = m => ({
  'Forest Rat':'rat', 'Forest Spider':'spider', 'Forest Wolf':'wolf',
  // The original WebP filename omits the second i.
  'Goblin Chieftain':'goblin_chieftan',
})[m.name] ?? snake(m.name);
const forest = mobs.slice(0, 11);
assert.deepEqual(forest, mobs.filter(m => m.zoneId === IDS.zones.forestEdge));
assert.ok(forest.every(m => m.damageType === 'physical'));
const base = section(wilds, 'fn species(', 'pub fn mob_level(');
assert.deepEqual([...base.matchAll(/(\d+) => \(([\d, ]+)\)/g)].map(([,i,row]) => [+i,...row.split(',').map(Number)]),
  forest.map((m,i) => [i,...stats(m)]));
// The map now obtains display fields directly from this catalog. Compare
// with the eleven original UI rows from 6441afe, independent of layout.
assert.deepEqual(forest.map(m => [icon(m), m.name, m.hp]), [
  ["rat","Forest Rat",12],
  ["field_mouse","Field Mouse",8],
  ["giant_rat","Giant Rat",22],
  ["rat_king","Rat King",40],
  ["spider","Forest Spider",10],
  ["web_spinner","Web Spinner",14],
  ["venomous_spider","Venomous Spider",20],
  ["brood_mother","Brood Mother",45],
  ["wild_boar","Wild Boar",20],
  ["tusked_boar","Tusked Boar",30],
  ["great_boar","Great Boar",50],
]);
const rotation = section(wilds, 'fn rotation(', 'let schedule');
assert.deepEqual([...rotation.matchAll(/(\d+) => \[(\d+), (\d+)\]/g)].map(r => r.slice(1).map(Number)),
  forest.flatMap((m,i) => m.spellPattern.length ? [[i,m.spellPattern[0].round,m.spellPattern[1]?.round ?? 0]] : []));
assert.ok(rotation.includes('_ => [0, 0]') && forest.every(m => m.spellPattern.length <= 2));

// Keep the 12 existing spoils slots. Append only referenced templates,
// in getAllItemTemplates order. Shared Tin Ore nodes have one item ID.
const gemName = n => GEM_CONSTANTS.GEM_BY_SKILL_TIER[n.skillRequired][levelToGemTier(n.levelRequired)];
const needed = new Set(drops.map(d => d.itemTemplateId));
for (const n of nodes) {
  for (const name of [n.resourceType, gemName(n)]) {
    const found = templates.filter(t => t.name === name && t.itemType === 'resource');
    assert.equal(found.length, 1, name);
    needed.add(found[0].id);
  }
}
const initial = [IDS.drop.ratTail, IDS.drop.ratPelt, IDS.drop.spiderSilk, IDS.drop.boarHide, IDS.drop.boarTusk,
  IDS.res.copperOre, IDS.res.oakLog, IDS.res.forestSage, IDS.gems.roughRuby, IDS.gems.treeResin,
  IDS.gems.rawAmber, IDS.pots.minorHealthPotion];
const items = [...initial.map(id => templates.find(t => t.id === id)),
  ...templates.filter(t => needed.has(t.id) && !initial.includes(t.id))];
assert.equal(items.length, 88);
assert.equal(items.length, needed.size);
const itemId = indexBy(items, 'id'), itemNamed = indexBy(items, 'name');
const dropsFor = mobs.map(() => []);
for (const d of drops) {
  dropsFor[mobId(d.mobTemplateId)].push([itemId(d.itemTemplateId), scaled(d.dropChance),
    u32(d.minQuantity, 1), u32(d.maxQuantity, d.minQuantity, 6)]);
}
const loot = section(local('../spoils/src/lib.rt'), 'let table: [Row;', '_ => return Err("INVALID_MOB")');
assert.deepEqual([...loot.matchAll(/(\d+) => \[(.+)\],/g)].map(([,i,rows]) =>
  [+i, [...rows.matchAll(/\(([\d, ]+)\)/g)].map(r => r[1].split(',').map(Number))]),
  forest.map((_,i) => [i,dropsFor[i]]));

const skills = ['mining', 'woodcutting', 'foraging'];
const sizes = ['small', 'medium', 'large'];
function choice(list, key) {
  return u32(list.indexOf(key), 0, list.length - 1);
}
const mobRows = mobs.map((m,id) => {
  const {mobFamilyId,role} = member(m);
  assert.ok(['trash','elite','mini_boss'].includes(role));
  assert.equal(sites.filter(s => s.zoneId === m.zoneId && s.mobFamilyId === mobFamilyId).length, 1);
  assert.equal(m.isBoss, m.bossAoeDmg !== null);
  assert.equal(m.isBoss, m.bossBaseHp !== null);
  assert.ok(['physical','magic'].includes(m.damageType));
  stats(m).forEach(n => u32(n));
  assert.ok(m.level > 0 && m.hp > 0 && m.damageMin > 0 && m.damageMin <= m.damageMax && m.xpReward > 0);
  return [m.id,m.name,icon(m),zoneId(m.zoneId),familyId(mobFamilyId),role,
    u32(m.explorationTier,1,4),u32(m.encounterWeight,1),...stats(m),m.damageType === 'magic',
    m.isBoss,u32(m.bossAoeDmg ?? 0),u32(m.bossBaseHp ?? 0),
    u32(m.spellPattern.length,0,4),u32(dropsFor[id].length,1,6)];
});
const nodeRows = nodes.map(n => {
  const item = itemNamed(n.resourceType), gem = itemNamed(gemName(n));
  assert.equal(items[item].tier, zones[zoneId(n.zoneId)].difficulty);
  assert.equal(items[gem].tier, levelToGemTier(n.levelRequired));
  return [zoneId(n.zoneId),item,gem,choice(skills,n.skillRequired),u32(n.levelRequired,1),
    u32(n.baseYield,1),u32(n.minCapacity,1),u32(n.maxCapacity,n.minCapacity),
    u32(n.discoveryWeight,1),scaled(n.discoveryChance)];
});
const spellRows = mobs.map(m => m.spellPattern.map(s => {
  const effect = s.effects?.[0];
  assert.ok(!s.effects || s.effects.length === 1);
  if (effect) {
    assert.ok(['attack','defence','accuracy','evasion'].includes(effect.stat));
    u32(Math.abs(effect.modifier),1,6);
    u32(effect.duration,1);
  }
  return [u32(s.round,1,100),s.name,u32(s.damage ?? 0),u32(s.heal ?? 0),
    effect?.stat ?? '',effect?.modifier ?? 0,effect?.duration ?? 0];
}));
assert.equal(spellRows.flat().length, 125);
const itemRows = items.map(t => {
  assert.ok(['resource','consumable'].includes(t.itemType));
  // Focused Mana Potion lacks its own matching sprite in the pinned assets.
  return [t.id,t.name,t.name === 'Focused Mana Potion' ? 'mana_potion' : snake(t.name),
    u32(t.tier,1,5),t.itemType === 'consumable'];
});
const siteRows = sites.map(s => [zoneId(s.zoneId),familyId(s.mobFamilyId),u32(s.discoveryWeight,1),
  choice(sizes,s.minSize),choice(sizes,s.maxSize)]);
const familyRows = families.map(f =>
  [f.id,f.name,snake(f.name),f.siteNounSmall,f.siteNounMedium,f.siteNounLarge]);

// Keep rows compact. Named destructuring binds the columns once per table.
// Slot indices in spells and loot are local to each mob.
function table(name, type, columns, rows, slots = 0) {
  const arms = [];
  const fields = columns.split(', ');
  function arm(key, row) {
    assert.equal(row.length, fields.length);
    assert.ok(row.every(value => ['number','boolean','string'].includes(typeof value)));
    arms.push('        ' + key + ' => (' + row.map(x => JSON.stringify(x)).join(', ') + '),');
  }
  for (const [id,row] of rows.entries()) {
    if (slots) row.forEach((entry,i) => arm('(' + id + ', ' + i + ')',entry));
    else arm(id,row);
  }
  const n = rows.length;
  let head = '#[total]\npub fn ' + name + '(id: u32' + (slots ? ', slot: u32' : '') + ') -> Option<' + type + '>\n';
  head += '    ensures outside { ' + n + ' ≤ id → result ≡ None }\n';
  if (slots) head += '    ensures past_end { ' + slots + ' ≤ slot → result ≡ None }\n';
  head += '{\n    if id >= ' + n + (slots ? ' || slot >= ' + slots : '') + ' { return None; }\n';
  const extra = fields.includes('zone') ? ', difficulty: atlas::difficulty(zone)' : '';
  return head + '    let (' + columns + ') = match ' + (slots ? '(id, slot)' : 'id') + ' {\n' +
    arms.join('\n') + '\n        _ => return None,\n    };\n    Some(' + type + ' { ' +
    (slots ? '' : 'id, ') + columns + extra + ' })\n}\n';
}

// Derive half-open spans from the actual order, which differs between
// mobs and resources (Ancient Grove precedes Cave Entrance for mobs).
function spans(name, rows, counts) {
  const arms = zones.map((z,i) => {
    const start = rows.findIndex(r => r.zoneId === z.id);
    const group = rows.filter(r => r.zoneId === z.id);
    assert.equal(group.length,counts[i]);
    assert.equal(group.length === 0, z.zoneType === 'town');
    if (!group.length) return '';
    const end = start + group.length;
    assert.deepEqual(rows.slice(start,end),group);
    return '        ' + i + ' => (' + start + ', ' + end + '), // ' + z.name + '\n';
  });
  return '#[total]\npub fn ' + name + '_range(zone: u32) -> (u32, u32)\n' +
    '    ensures ordered { result.0 ≤ result.1 }\n    ensures bound { result.1 ≤ ' + rows.length + ' }\n' +
    '    ensures unknown { 11 ≤ zone → result.1 ≡ 0 }\n{\n    match zone {\n' +
    arms.join('') + '        _ => (0, 0),\n    }\n}\n';
}
const output = [
  '// Generated from ' + revision + ' by node realm/checks/roster.mjs --write\n' +
  'use super::{Mob, Resource, Item, Family, Site, Spell, Loot};\n',
  'pub const MOB_COUNT: u32 = ' + mobs.length + ';\n' +
  'pub const RESOURCE_COUNT: u32 = ' + nodes.length + ';\n' +
  'pub const ITEM_COUNT: u32 = ' + items.length + ';\n' +
  'pub const FAMILY_COUNT: u32 = ' + families.length + ';\n' +
  'pub const SITE_COUNT: u32 = ' + sites.length + ';\n',
  ...Object.entries(GEM_CRIT_CONSTANTS).map(([key,value]) =>
    'pub const GEM_' + key + '_PER_MILLE: u32 = ' + scaled(value,1000) + ';'),
  '',
  spans('mob',mobs,[0,11,12,12,12,12,12,0,12,12,12]),
  spans('resource',nodes,[0,3,3,3,2,2,3,0,3,3,3]),
  spans('site',sites,[0,3,3,3,3,3,3,0,3,3,3]),
  table('mob','Mob','key, name, icon, zone, family, role, tier, weight, level, hp, accuracy, defence, magic_defence, evasion, low, high, xp, magic, boss, boss_aoe, boss_hp, spells, drops',mobRows),
  table('resource','Resource','zone, item, gem, skill, level, base_yield, min_capacity, max_capacity, weight, chance_percent',nodeRows),
  table('item','Item','key, name, icon, tier, consumable',itemRows),
  table('family','Family','key, name, icon, small, medium, large',familyRows),
  table('site','Site','zone, family, weight, min_size, max_size',siteRows),
  table('spell','Spell','round, name, damage, heal, stat, modifier, duration',spellRows,4),
  table('loot','Loot','item, chance_percent, low, high',dropsFor,6),
].join('\n');
const target = new URL('../roster/src/data.rt', import.meta.url);
if (values.write) writeFileSync(target,output);
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Roster differs. Regenerate with --write.');
console.log(JSON.stringify({revision, mobs:mobs.length, excluded:all.length-mobs.length, bosses:2,
  resources:nodes.length, items:items.length, spells:spellRows.flat().length, drops:drops.length,
  sha256:hash(output)}));
