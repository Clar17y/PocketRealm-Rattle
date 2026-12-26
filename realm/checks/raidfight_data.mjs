// Node 24. Generate the enemies of the expedition themes and what they can do.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {themes as load} from './raidfight-themes.mjs';

const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
const {themes, registry, rows, patterns, ids} = await load(game);

const tuple = values => '(' + values.map(x => JSON.stringify(x)).join(', ') + ')';
function percent(fraction) {
  const result = Math.round(fraction * 100);
  assert.equal(result / 100, fraction);
  return result;
}

const enemies = [], scripts = [];
for (const [t, theme] of themes.entries()) {
  assert.deepEqual(theme.miniBossAdds, [theme.regularAdd]);
  assert.equal(rows(theme).length, 8);
  for (const [code, mob] of rows(theme).entries()) {
    const s = mob.stats;
    assert.deepEqual([s.hp, s.maxHp, s.attack, s.evasion], [mob.hp, mob.hp, s.accuracy, 0]);
    enemies.push(`        ${8 * t + code} => ` + tuple([mob.name, mob.hp, s.accuracy, s.defence, s.magicDefence, s.dodge,
      s.damageMin, s.damageMax]) + ',');
  }
  for (const [line, steps] of patterns(theme).entries()) {
    assert.ok(steps.length > 0 && steps.length <= 6);
    const packed = steps.map(step => {
      assert.ok(Object.keys(step).every(key => ['actionId', 'targetMode', 'isTelegraphed'].includes(key)));
      return ids.indexOf(step.actionId) + 32 * (step.targetMode === 'aoe') + 64 * !!step.isTelegraphed;
    });
    scripts.push(`        ${10 * t + line} => (${steps.length}, [${[0, 1, 2, 3, 4, 5].map(i => packed[i] ?? 0).join(', ')}]),`);
  }
}
assert.ok(ids.length <= 32);

const kinds = {buff:2, heal_self:4};
const deeds = [], marks = [];
for (const [i, id] of ids.entries()) {
  const a = registry[id];
  assert.deepEqual(a.cost, {stamina:0, mana:0});
  assert.deepEqual([a.accuracyModifier, a.lifeLeechPercent, a.healFlat], [undefined, undefined, undefined]);
  // 0 attacks, 1 summons, 2 strengthens itself, 3 strengthens all, 4 heals itself.
  const kind = id === 'boss_summon_adds' ? 1 : id === 'boss_rally' ? 3 : kinds[a.actionType] ?? 0;
  assert.equal(kind === 0, a.category === 'offensive');
  assert.equal(kind === 0 && a.actionType === 'normal_attack' || id === 'boss_magic_attack', kind === 0 && !a.alwaysHits);
  deeds.push(`        ${i} => ` + tuple([a.name, kind, kind === 0 ? percent(a.damageMultiplier) : 0,
    a.damageType === 'magic', !!a.alwaysHits, percent(a.healPercent ?? 0)]) + `, // ${id}`);
  const e = a.effect;
  if (!e) continue;
  assert.equal(!!e.isDebuff, kind === 0);
  assert.deepEqual([e.alwaysApplies, e.damagePerRoundPercent, e.healPerRound], [undefined, undefined, undefined]);
  // A cleanse removes the poison with the most damage. With equal damage that is the most copies.
  assert.ok(!e.damagePerRound || e.damagePerRound === 5);
  marks.push(`        ${i} => ` + tuple([e.name, e.stat, e.modifier, e.duration, !!e.isDebuff,
    e.damagePerRound ?? 0, e.dotDamageType === 'physical']) + ',');
}

const output = [
  '// Generated from ' + revision + ' by node realm/checks/raidfight_data.mjs --write',
  'use super::{Deed, Enemy};',
  'use tactics::Effect;\n',
  '/// A mark for death triples this deed.',
  `pub const EXECUTION: u32 = ${ids.indexOf('boss_execution_strike')};\n`,
  '#[total]',
  'pub fn theme(index: u32) -> &\'static str {',
  '    match index {',
  ...themes.map((theme, t) => `        ${t} => ${JSON.stringify(theme.name)},`),
  '        _ => "",',
  '    }',
  '}\n',
  '// Eight rows for each theme, in the order of the room generator\'s codes.',
  '#[total]',
  'pub fn enemy(row: u32) -> Option<Enemy> {',
  '    let (name, cap, accuracy, defence, magic_defence, dodge, low, high) = match row {',
  ...enemies,
  '        _ => return None,',
  '    };',
  '    Some(Enemy { name, cap, accuracy, defence, magic_defence, dodge, low, high })',
  '}\n',
  '// Ten patterns for each theme: one for each code below the final boss, then its three.',
  '// A step is a deed, plus 32 when it is meant for everyone and 64 when it is announced.',
  '#[total]',
  'pub fn pattern(row: u32) -> (u32, [u32; 6]) {',
  '    match row {',
  ...scripts,
  '        _ => (0, [0, 0, 0, 0, 0, 0]),',
  '    }',
  '}\n',
  '#[total]',
  'pub fn deed(id: u32) -> Option<Deed> {',
  '    let (name, kind, power, magic, sure, heal) = match id {',
  ...deeds,
  '        _ => return None,',
  '    };',
  '    Some(Deed { name, kind, power, magic, sure, heal })',
  '}\n',
  '#[total]',
  'pub fn mark(id: u32) -> Option<Effect> {',
  '    let (name, stat, modifier, duration, debuff, flat, physical) = match id {',
  ...marks,
  '        _ => return None,',
  '    };',
  '    Some(Effect { name, stat, modifier, duration, debuff, always: false, flat, percent: 0, physical, heal: 0 })',
  '}\n',
].join('\n');
const target = new URL('../raidfight/src/data.rt', import.meta.url);
if (values.write) writeFileSync(target, output);
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Regenerate raidfight data with --write');
console.log(JSON.stringify({revision, themes:themes.length, enemies:enemies.length, patterns:scripts.length,
  deeds:deeds.length, marks:marks.length, sha256:createHash('sha256').update(output).digest('hex')}));
