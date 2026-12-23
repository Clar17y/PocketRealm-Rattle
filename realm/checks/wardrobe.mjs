// Node 24, offline. Check by default or regenerate with --write [--game PATH].
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './relics-reference.mjs';

const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const f = await fixture(values.game);
const equipment = [...f.byId.values()].filter(t => ['weapon', 'armor'].includes(t.itemType));
const extra = equipment.filter(t => !f.gear.includes(t.id));
const templates = [...f.gear.map(key => f.byId.get(key)), ...extra];
assert.deepEqual([f.gear.length, extra.length, equipment.length], [36, 126, 162]);
assert.deepEqual(new Set(templates.map(t => t.id)), new Set(equipment.map(t => t.id)));

const slots = ['main_hand','off_hand','head','chest','legs','boots','gloves','belt','ring','neck','charm','backpack'];
const skills = [null, 'melee', 'ranged', 'magic'];
const stats = ['attack','armor','health','dodge','magicDefence','rangedPower','magicPower',
  'accuracy','luck','critChance','critDamage'];
const fields = 'key, name, icon, slot, skill, family, required, durability, price, tier, weight_class, ' +
  'attack, armour, health, dodge, magic_defence, ranged_power, magic_power, accuracy, luck, crit_chance_percent, crit_damage_percent';

// These training weapons have no item_<name>-pixelated-128.webp at the pin.
const sharedIcons = new Map([
  ['starter_training_sword', 'wooden_sword'],
  ['starter_training_bow', 'oak_shortbow'],
  ['starter_training_staff', 'oak_staff'],
]);

function uint(value, label) {
  assert.ok(Number.isInteger(value) && value >= 0 && value <= 0xffffffff, label);
  return value;
}

function stat(t, key) {
  if (!Object.hasOwn(t.baseStats, key)) return 0;
  const value = t.baseStats[key];
  const scale = key.startsWith('crit') ? 100 : 1;
  const units = Math.round(value * scale);
  assert.equal(units / scale, value, t.id + '.' + key);
  return uint(units, t.id + '.' + key);
}

const rows = templates.map(t => {
  const weapon = t.itemType === 'weapon';
  const backpack = t.slot === 'backpack';
  assert.equal(t.stackable, false);
  assert.match(t.id, /^[a-zA-Z0-9_.]+$/);
  assert.match(t.name, /^[a-zA-Z0-9' ]+$/);
  assert.ok(slots.includes(t.slot) && skills.includes(t.requiredSkill), t.id);
  assert.equal(t.slot === 'main_hand', weapon, t.id);
  assert.equal(t.requiredSkill !== null, weapon, t.id);
  assert.ok([null, 'light', 'medium', 'heavy'].includes(t.weightClass), t.id);
  assert.ok(uint(t.requiredLevel, t.id) > 0);
  assert.ok(uint(t.tier, t.id) >= 1 && t.tier <= 5);
  assert.equal(uint(t.maxDurability, t.id) === 0, backpack, t.id);
  uint(t.sellPrice, t.id);
  for (const key of Object.keys(t.baseStats)) {
    assert.ok(stats.includes(key) || key === 'inventorySlots', t.id + '.' + key);
  }
  const inventory = stat(t, 'inventorySlots');
  assert.equal(inventory, backpack ? 8 * t.tier : 0, t.id);
  const recipe = f.bound.find(r => r.resultTemplateId === t.id);
  const family = recipe ? f.families.indexOf(recipe.mobFamilyId) : 19;
  assert.ok(family >= 0 && (family < 19) === f.gear.includes(t.id), t.id);
  const icon = sharedIcons.get(t.id) ?? t.name.toLowerCase().replaceAll("'", '').replaceAll(' ', '_');
  const piece = [t.id,t.name,icon,t.slot,t.requiredSkill ?? '',family,t.requiredLevel,
    t.maxDurability,t.sellPrice,t.tier,t.weightClass ?? '',...stats.map(key => stat(t, key))];
  assert.equal(piece.length, fields.split(', ').length);
  return {piece, slot:slots.indexOf(t.slot) + 1, skill:skills.indexOf(t.requiredSkill), inventory};
});

// Compare every field of the reused rows, including the original family IDs.
const relics = readFileSync(new URL('../relics/src/data.rt', import.meta.url), 'utf8');
assert.ok(relics.startsWith('// Generated from ' + revision + ' '));
assert.ok(relics.includes('pub const PIECE_COUNT: u32 = 36;'));
const body = relics.split('pub fn piece(')[1].split('Some(')[0];
assert.ok(body.includes('let (' + fields + ') = match id'));
const original = [...body.matchAll(/^ +(\d+) => \((.+)\),/gm)].map(([,id,row], i) => {
  assert.equal(+id, i + 1);
  return JSON.parse('[' + row + ']');
});
assert.deepEqual(original, rows.slice(0, f.gear.length).map(r => r.piece));

const perSlot = Object.fromEntries(slots.map(slot => [slot, templates.filter(t => t.slot === slot).length]));
assert.deepEqual(Object.values(perSlot), [31,6,19,20,13,13,14,11,11,8,11,5]);
const perSkill = Object.fromEntries(skills.map(skill =>
  [skill ?? 'armor', templates.filter(t => t.requiredSkill === skill).length]));
assert.deepEqual(Object.values(perSkill), [131,12,9,10]);
// Generated armor omits positions in earlier tiers. Never fill these gaps.
const armorByTier = [1,2,3,4,5].map(tier => templates.filter(t => t.id.startsWith('arm.') && t.tier === tier).length);
assert.deepEqual(armorByTier, [6,9,15,18,18]);

function lookup(name, numbers) {
  return [
    '#[total]',
    'pub fn ' + name + '(id: u32) -> u32',
    '    ensures bound { result ≤ ' + Math.max(...numbers) + ' }',
    '    ensures absent { id ≡ 0 → result ≡ 0 }',
    '    ensures outside { ' + rows.length + ' < id → result ≡ 0 }',
    '{',
    '    if id == 0 || id > COUNT { return 0; }',
    '    match id {',
    ...numbers.flatMap((value,i) => value ? ['        ' + (i+1) + ' => ' + value + ','] : []),
    '        _ => 0,',
    '    }',
    '}\n',
  ].join('\n');
}

const output = [
  '// Generated from ' + revision + ' by node realm/checks/wardrobe.mjs --write',
  'use relics::Piece;\n',
  'pub const COUNT: u32 = ' + rows.length + ';\n',
  '#[total]',
  'pub fn piece(id: u32) -> Option<Piece>',
  '    ensures absent { id ≡ 0 → result ≡ None }',
  '    ensures outside { ' + rows.length + ' < id → result ≡ None }',
  '{',
  '    if id == 0 || id > COUNT { return None; }',
  '    if id <= relics::PIECE_COUNT { return relics::piece(id); }',
  '    let (' + fields + ') = match id {',
  ...rows.slice(f.gear.length).map(({piece},i) =>
    '        ' + (i + f.gear.length + 1) + ' => (' + piece.map(x => JSON.stringify(x)).join(', ') + '),'),
  '        _ => return None,',
  '    };',
  '    Some(Piece { id, ' + fields + ' })',
  '}\n',
  lookup('slot', rows.map(r => r.slot)),
  lookup('skill', rows.map(r => r.skill)),
  lookup('inventory_slots', rows.map(r => r.inventory)),
].join('\n');
const target = new URL('../wardrobe/src/data.rt', import.meta.url);
if (values.write) writeFileSync(target, output);
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Wardrobe differs. Regenerate with --write.');

const maxima = {};
for (const key of ['tier','requiredLevel','maxDurability','sellPrice']) {
  maxima[key] = Math.max(...templates.map(t => t[key]));
}
for (const key of [...stats, 'inventorySlots']) {
  maxima[key] = Math.max(...templates.map(t => t.baseStats[key] ?? 0));
}
const names = Object.groupBy(templates, t => t.name);
const sharedNames = Object.keys(names).filter(name => names[name].length > 1);
console.log(JSON.stringify({revision, count:rows.length, reused:original.length, added:extra.length,
  perSlot, perSkill, armorByTier, maxima, zeroPrices:templates.filter(t => t.sellPrice === 0).length,
  zeroDurability:templates.filter(t => t.maxDurability === 0).length,
  sharedNames, missingIconFallbacks:Object.fromEntries(sharedIcons),
  sha256:createHash('sha256').update(output).digest('hex')}));
