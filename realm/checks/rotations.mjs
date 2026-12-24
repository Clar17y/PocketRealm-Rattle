// Node 24, offline. Check by default or regenerate with --write [--game PATH].
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision, shared} from '../../inventory/pinned.mjs';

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
}, {'./gameConstants':'shared'});
const [talents, actions] = await Promise.all([import(urls.talents), import(urls.actions)]).finally(close);

// Both slot branches store registry IDs. Preserve set order, then the full talent
// index (including intervening passives) for each action in tree order.
const base = [...actions.ALWAYS_AVAILABLE_ACTION_IDS];
assert.deepEqual(base, [
  'light_attack', 'normal_attack', 'heavy_attack', 'defend', 'counter', 'ward',
  'use_hp_potion', 'use_stamina_potion', 'use_mana_potion', 'use_cleanse_potion',
  'use_resist_potion', 'use_elixir_of_power',
]);
const nodes = talents.getAllTalentNodes();
assert.equal(nodes.length, 68);
const unlocks = new Map(base.map(id => [id, nodes.length]));
for (const [index, node] of nodes.entries()) {
  const id = node.unlocksAction;
  if (id === undefined) {
    assert.ok(node.passiveBonus, node.id);
    continue;
  }
  assert.equal(node.passiveBonus, undefined, node.id);
  assert.equal(node.id, node.tree + '_' + id);
  assert.equal(talents.getTalentNode(node.id), node);
  assert.ok(!unlocks.has(id), id);
  unlocks.set(id, index);
}
const registry = actions.BASE_ACTION_DEFINITIONS;
assert.equal(unlocks.size, 50);
assert.deepEqual(new Set(unlocks.keys()), new Set(Object.keys(registry)));
assert.deepEqual([...unlocks.keys()].filter(id => registry[id].potionType !== undefined), base.slice(6));

const fields = 'id, name, description, category, scaling, stamina, mana, unlock, channeling';
const rows = Array.from(unlocks, ([id, unlock]) => {
  assert.match(id, /^[a-z_]+$/);
  const action = actions.getActionDefinition(id);
  assert.equal(action, registry[id], id);
  assert.equal(action.id, id);
  const {name, description, category, scalingStat, cost, isChanneling = false} = action;
  assert.match(name, /\S/, id);
  assert.match(description, /\S/, id);
  assert.ok(['offensive', 'defensive', 'supportive'].includes(category), id);
  assert.ok(['weapon', 'melee', 'ranged', 'magic'].includes(scalingStat), id);
  for (const value of [cost.stamina, cost.mana]) {
    assert.ok(Number.isInteger(value) && value >= 0 && value <= 0xffffffff, id);
  }
  assert.equal(typeof isChanneling, 'boolean', id);
  return [id, name, description, category, scalingStat, cost.stamina, cost.mana, unlock, isChanneling];
});

const output = [
  '// Generated from ' + revision + ' by node realm/checks/rotations.mjs --write',
  'pub const COUNT: u32 = ' + rows.length + ';\n',
  '/// Unlock is the talent node index, or 68 for an always available action.',
  '#[derive(Clone, Copy)]',
  'pub struct Action {',
  "    pub id: &'static str,",
  "    pub name: &'static str,",
  "    pub description: &'static str,",
  "    pub category: &'static str,",
  "    pub scaling: &'static str,",
  '    pub stamina: u32,',
  '    pub mana: u32,',
  '    pub unlock: u32,',
  '    pub channeling: bool,',
  '}\n',
  '#[total]',
  'pub fn action(index: u32) -> Option<Action>',
  '    ensures outside { ' + rows.length + ' ≤ index → result ≡ None }',
  '{',
  '    if index >= COUNT { return None; }',
  '    let (' + fields + ') = match index {',
  ...rows.map((row,i) => '        ' + i + ' => (' + row.map(x => JSON.stringify(x)).join(', ') + '),'),
  '        _ => return None,',
  '    };',
  '    Some(Action { ' + fields + ' })',
  '}\n',
  '/// Unknown IDs return COUNT.',
  '#[total]',
  'pub fn lookup(id: &str) -> u32 {',
  '    for index in 0..COUNT {',
  '        if let Some(a) = action(index) {',
  '            if a.id == id { return index; }',
  '        }',
  '    }',
  '    COUNT',
  '}\n',
].join('\n');
const target = new URL('../rotations/src/data.rt', import.meta.url);
if (values.write) {
  mkdirSync(new URL('.', target), {recursive:true});
  writeFileSync(target, output);
}
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Action data differs. Regenerate with --write.');
console.log(JSON.stringify({revision, count:rows.length, base:base.length, unlocks:rows.length - base.length,
  sha256:createHash('sha256').update(output).digest('hex')}));
