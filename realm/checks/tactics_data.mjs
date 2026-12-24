// Node 24. Generate only the combat fields missing from the rotations registry.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {names} from './phials-reference.mjs';

const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {urls, close} = pinned(game, {
  shared,
  talents:['packages/shared/src/constants/talentTreeDefinitions.ts',
    '6f83f88bf1db051815c67b6d58ef241da1b0c0f5af9edb61a2f58745241acf01'],
  actions:['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items:['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
}, {'./gameConstants':'shared', './ids':'ids', '@pocketrealm/shared':'shared',
  crypto:stub('let n = 0; export const randomUUID = () => ++n;')});
const [talents, actions, constants, seed] = await Promise.all(
  [urls.talents, urls.actions, urls.shared, urls.items].map(url => import(url))
).finally(close);

const ids = [...actions.ALWAYS_AVAILABLE_ACTION_IDS,
  ...talents.getAllTalentNodes().map(n => n.unlocksAction).filter(Boolean)];
const registry = actions.BASE_ACTION_DEFINITIONS;
assert.equal(ids.length, 50);
assert.deepEqual(new Set(ids), new Set(Object.keys(registry)));
const rotation = readFileSync(new URL('../rotations/src/data.rt', import.meta.url), 'utf8');
const rows = [], effects = [];
const tuple = values => '(' + values.map(x => JSON.stringify(x)).join(', ') + ')';
function percent(fraction) {
  const result = Math.round(fraction * 100);
  assert.equal(result / 100, fraction);
  return result;
}
for (const [i,id] of ids.entries()) {
  const a = registry[id];
  assert.ok(rotation.includes(' ' + i + ' => ("' + id + '",'), id);
  assert.equal(!!a.avoidsPhysical, i === 4);
  assert.equal(!!a.resistsMagic, i === 5);
  assert.equal(a.damageReductionPercent ?? 0, i === 3 ? 0.35 : 0);
  assert.equal(a.potionType, ['hp','stamina','mana','cleanse','buff_defence','buff_attack'][i-6]);
  assert.equal(a.healFlat, undefined);
  // The sole alwaysHits definition uses supportive dispatch and never rolls.
  if (a.category === 'offensive') assert.ok(!a.alwaysHits);
  if (a.scalingStat === 'weapon') assert.equal(a.damageType, undefined);
  const values = [percent(a.damageMultiplier ?? 1), a.accuracyModifier ?? 0, a.damageType === 'magic',
    a.defenceReduction ?? 0, a.lifeLeechPercent ?? 0, percent(a.healPercent ?? 0)];
  if (values.some((v,j) => j === 0 ? v !== 100 : !!v)) {
    rows.push('        ' + i + ' => ' + tuple(values) + ', // ' + id);
  }
  const e = a.effect;
  if (!e) continue;
  assert.ok(['accuracy','attack','attackPercent','defence','magicDefence','evasion','hp','pinned'].includes(e.stat));
  assert.equal(typeof e.isDebuff, 'boolean');
  const modifier = e.stat === 'attackPercent' ? percent(e.modifier) : e.modifier;
  effects.push('        ' + i + ' => ' + tuple([e.name, e.stat, modifier, e.duration, e.isDebuff,
    !!e.alwaysApplies, e.damagePerRound ?? 0, e.damagePerRoundPercent ?? 0,
    e.dotDamageType === 'physical', e.healPerRound ?? 0]) + ',');
}

const items = seed.getAllItemTemplates().filter(item => item.itemType === 'consumable');
assert.equal(names.length,14);
assert.deepEqual(items.map(item => item.name).sort(), [...names].sort());
const potions = names.map((name,i) => {
  const {type, value:amount, duration = 0} = items.find(item => item.name === name).consumableEffect;
  const index = {heal_flat:6, restore_stamina:7, restore_mana:8, cleanse_magic_dot:9,
    buff_defence:10, buff_attack:11}[type];
  assert.ok(index);
  assert.ok(amount > 0);
  if (index === 9) assert.equal(amount,1); // one magic DOT group
  return '        ' + i + ' => ' + tuple([index, index === 11 ? percent(amount) : amount, duration]) + ', // ' + name;
});
const c = constants.COMBAT_ACTION_CONSTANTS;
const output = [
  '// Generated from ' + revision + ' by node realm/checks/tactics_data.mjs --write',
  'use super::{Effect, Rule};\n',
  'pub const BUFF_LIMIT: u32 = ' + c.MAX_ACTIVE_BUFFS + ';',
  'pub const IMMUNITY: u32 = ' + c.PINNED_IMMUNITY_ROUNDS + ';',
  'pub const SICKNESS: u32 = ' + c.POTION_SICKNESS_ROUNDS + ';\n',
  '#[total]',
  'pub fn rule(id: u32) -> Rule {',
  '    let (power, accuracy, magic, pierce, leech, heal) = match id {',
  ...rows,
  '        _ => (100, 0, false, 0, 0, 0),',
  '    };',
  '    Rule { power, accuracy, magic, pierce, leech, heal }',
  '}\n',
  '#[total]',
  'pub fn effect(id: u32) -> Option<Effect> {',
  '    let (name, stat, modifier, duration, debuff, always, flat, percent, physical, heal) = match id {',
  ...effects,
  '        _ => return None,',
  '    };',
  '    Some(Effect { name, stat, modifier, duration, debuff, always, flat, percent, physical, heal })',
  '}\n',
  '/// Action index, amount (percentage points for Elixir), duration.',
  '#[total]',
  'pub fn potion(index: u32) -> (u32, u32, u32) {',
  '    match index {',
  ...potions,
  '        _ => (50, 0, 0),',
  '    }',
  '}\n',
].join('\n');
const target = new URL('../tactics/src/data.rt', import.meta.url);
if (values.write) {
  mkdirSync(new URL('.', target), {recursive:true});
  writeFileSync(target, output);
}
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Regenerate tactics data with --write');
console.log(JSON.stringify({revision, actions:ids.length, effects:effects.length, potions:potions.length,
  sha256:createHash('sha256').update(output).digest('hex')}));
