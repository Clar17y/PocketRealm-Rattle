// Node 24, offline. Check by default or regenerate with --write [--game PATH].
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './relics-reference.mjs';

const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const f = await fixture(values.game);
const roster = readFileSync(new URL('../roster/src/data.rt', import.meta.url), 'utf8');
assert.ok(roster.startsWith('// Generated from ' + revision + ' '));
function rows(name, count) {
  const body = roster.split('pub fn ' + name + '(')[1].split('Some(')[0];
  const result = [...body.matchAll(/^ +(\d+) => \((.+)\),/gm)].map(([,id,row], i) => {
    assert.equal(+id, i);
    return JSON.parse('[' + row + ']');
  });
  assert.equal(result.length, count);
  return result;
}
const families = rows('family',19).map(r => r[0]);
assert.deepEqual(families, f.families);
assert.deepEqual(rows('site',27).map(r => r.slice(0,3)),
  f.sites.map(s => [f.zones.indexOf(s.zoneId), families.indexOf(s.mobFamilyId), s.discoveryWeight]));
const items = rows('item',88).map(r => r[0]), nodes = rows('resource',25);
for (const [i,[zone,,gem]] of nodes.entries()) {
  assert.equal(f.zones[zone], f.nodes[i].zoneId);
  assert.equal(f.byId.get(items[gem]).name, f.rawName(f.nodes[i]));
}
function icon(name) {
  const key = name.toLowerCase().replaceAll("'", '').replaceAll(' ', '_');
  assert.match(key, /^[a-z0-9_]+$/);
  return key;
}
const gems = f.gems.map(key => {
  const t = f.byId.get(key);
  assert.ok(t.stackable && t.itemType === 'resource');
  const {materials} = f.cuts.find(r => r.resultTemplateId === key);
  assert.equal(materials.length, 1);
  const raw = items.indexOf(materials[0].templateId);
  assert.ok(raw >= 0 && items[raw].startsWith('gems.'));
  return [key,t.name,icon(t.name),raw];
});
const gemPools = f.zones.map((_,z) => {
  const raw = nodes.filter(n => n[0] === z).map(n => items[n[2]]);
  return f.cuts.filter(r => r.materials.some(m => raw.includes(m.templateId)))
    .map(r => f.gems.indexOf(r.resultTemplateId));
});
assert.deepEqual(gemPools.map(p => p.length), [0,3,3,3,2,2,3,0,3,3,3]);
assert.deepEqual(gemPools[1], [0,2,1]);
assert.equal(new Set(gemPools.flat()).size, 15);

const stats = ['attack','armor','health','dodge','magicDefence','rangedPower','magicPower',
  'accuracy','luck','critChance','critDamage'];
const pieces = f.gear.map(key => {
  const t = f.byId.get(key);
  assert.ok(!t.stackable && ['weapon','armor'].includes(t.itemType));
  assert.equal(t.itemType === 'weapon', !!t.requiredSkill);
  const family = families.indexOf(f.bound.find(r => r.resultTemplateId === key).mobFamilyId);
  assert.ok(family >= 0 && t.requiredLevel > 0 && t.maxDurability > 0);
  assert.ok(Object.keys(t.baseStats).every(k => stats.includes(k)));
  const bonus = stats.map(k => {
    const value = t.baseStats[k] ?? 0;
    const scale = k.startsWith('crit') ? 100 : 1;
    const units = Math.round(value * scale);
    assert.equal(units / scale, value);
    return units;
  });
  return [key,t.name,icon(t.name),t.slot,t.requiredSkill ?? '',family,t.requiredLevel,
    t.maxDurability,t.sellPrice,t.tier,t.weightClass ?? '',...bonus];
});
assert.deepEqual(pieces.slice(0,4).map(r => [r[1],r[7],r[8]]), [
  ['Rat Hide Gloves',60,0], ['Spider Silk Belt',60,0], ['Boar Hide Boots',60,0], ['Boar Tusk Mace',90,20],
]);
const codes = recipes => recipes.map(r => f.gear.indexOf(r.resultTemplateId) + 1);
const familyPools = families.map((_,i) => codes(f.familyRecipes(i)));
const fallbackPools = f.zones.map((_,i) => codes(f.zoneRecipes(i)));
assert.deepEqual(familyPools.slice(0,3), [[1],[2],[3,4]]);
assert.deepEqual(familyPools.slice(17), [[],[]]);
assert.deepEqual(fallbackPools.map(p => p.length), [0,4,8,6,7,7,8,0,7,6,3]);
assert.equal(new Set(fallbackPools.flat()).size, 36);

function table(name, type, first, fields, data) {
  const limit = first + data.length;
  const outside = first ? 'id == 0 || ' : '';
  const arms = data.map((row,i) => {
    assert.equal(row.length, fields.split(', ').length);
    assert.ok(row.every(x => typeof x === 'string' || x === (x >>> 0)));
    return '        ' + (i+first) + ' => (' + row.map(x => JSON.stringify(x)).join(', ') + '),';
  });
  return [
    '#[total]',
    'pub fn ' + name + '(id: u32) -> Option<' + type + '>',
    '    ensures outside { ' + limit + ' ≤ id → result ≡ None }',
    ...(first ? ['    ensures absent { id ≡ 0 → result ≡ None }'] : []),
    '{',
    '    if ' + outside + 'id >= ' + limit + ' { return None; }',
    '    let (' + fields + ') = match id {',
    ...arms,
    '        _ => return None,',
    '    };',
    '    Some(' + type + ' { id, ' + fields + ' })',
    '}\n',
  ].join('\n');
}

// Each pool has a live prefix. Padding never participates in the draw.
function pool(name, lists) {
  const width = Math.max(...lists.map(p => p.length));
  const arms = lists.map((p,i) => {
    assert.ok(p.every(n => n >= (name === 'gem_pool' ? 0 : 1)));
    const padded = p.concat(Array(width-p.length).fill(0));
    return '        ' + i + ' => (' + p.length + ', [' + padded.join(', ') + ']),';
  });
  return [
    '#[total]',
    'pub fn ' + name + '(id: u32) -> (u32, [u32; ' + width + '])',
    '    ensures bound { result.0 ≤ ' + width + ' }',
    '    ensures outside { ' + lists.length + ' ≤ id → result.0 ≡ 0 }',
    '{',
    '    match id {',
    ...arms,
    '        _ => (0, [0; ' + width + ']),',
    '    }',
    '}\n',
  ].join('\n');
}
const output = [
  '// Generated from ' + revision + ' by node realm/checks/relics.mjs --write',
  'use super::{Gem, Piece};\n',
  'pub const GEM_COUNT: u32 = ' + gems.length + ';',
  'pub const PIECE_COUNT: u32 = ' + pieces.length + ';\n',
  table('gem','Gem',0,'key, name, icon, raw',gems),
  table('piece','Piece',1,'key, name, icon, slot, skill, family, required, durability, price, tier, weight_class, ' +
    'attack, armour, health, dodge, magic_defence, ranged_power, magic_power, accuracy, luck, crit_chance_percent, crit_damage_percent',pieces),
  pool('gem_pool',gemPools), pool('family_pool',familyPools), pool('fallback_pool',fallbackPools),
].join('\n');
const target = new URL('../relics/src/data.rt', import.meta.url);
if (values.write) writeFileSync(target, output);
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Relics differ. Regenerate with --write.');
console.log(JSON.stringify({revision, gems:gems.length, pieces:pieces.length, families:families.length,
  zones:gemPools.filter(p => p.length).length, sha256:createHash('sha256').update(output).digest('hex')}));
