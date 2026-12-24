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

// Both the flat order and the per-tree boundaries are part of the save format.
const trees = ['melee', 'ranged', 'magic', 'survival'];
const definitions = talents.TALENT_TREE_DEFINITIONS;
const nodes = talents.getAllTalentNodes();
assert.deepEqual(Object.keys(definitions), trees);
assert.deepEqual(nodes, trees.flatMap(tree => definitions[tree]));
for (const tree of trees) {
  const sizes = tree === 'survival' ? [3,3,3,3,2] : [4,4,4,4,2];
  assert.deepEqual(definitions[tree].map(n => n.tier), sizes.flatMap((size,i) => Array(size).fill(i + 1)));
  assert.ok(definitions[tree].every(n => n.tree === tree), tree);
}
assert.equal(nodes.length, 68);

const base = [...actions.ALWAYS_AVAILABLE_ACTION_IDS];
assert.equal(base.length, 12);
const available = new Set(base);
const indices = new Map();
const joins = [];
const fields = 'id, name, description, action, passive, tree, tier, cost, gate, first, second';
const rows = nodes.map((node, index) => {
  const {id, name, description, tree, tier, pointCost, prerequisites, skillLevelGate,
    unlocksAction, passiveBonus} = node;
  assert.match(id, /^[a-z_]+$/);
  assert.ok(id.startsWith(tree + '_') && !indices.has(id), id);
  assert.equal(talents.getTalentNode(id), node, id);
  assert.match(name, /\S/, id);
  assert.match(description, /\S/, id);
  assert.equal(pointCost, [5,10,20,35,50][tier - 1], id);
  const gate = tree === 'survival' ? 0 : [0,15,35,60,85][tier - 1];
  assert.deepEqual(skillLevelGate, gate ? {skill:tree, level:gate} : undefined, id);

  // Only already indexed parents can be referenced. Keep source order at joins.
  assert.ok(Array.isArray(prerequisites) && prerequisites.length <= 2, id);
  assert.equal(prerequisites.length === 0, tier === 1, id);
  assert.equal(new Set(prerequisites).size, prerequisites.length, id);
  const parents = prerequisites.map(key => {
    const parent = indices.get(key);
    assert.ok(parent !== undefined && nodes[parent].tree === tree && nodes[parent].tier === tier - 1,
      id + ' requires ' + key);
    return parent;
  });
  if (parents.length === 2) joins.push([index, ...parents]);
  indices.set(id, index);

  if (unlocksAction !== undefined) {
    assert.equal(passiveBonus, undefined, id);
    assert.equal(id, tree + '_' + unlocksAction);
    assert.ok(!available.has(unlocksAction), id);
    available.add(unlocksAction);
  } else {
    assert.match(passiveBonus?.description, /\S/, id);
  }
  return [id, name, description, unlocksAction ?? '', passiveBonus?.description ?? '',
    trees.indexOf(tree), tier, pointCost, gate, parents[0] ?? nodes.length, parents[1] ?? nodes.length];
});
assert.deepEqual(joins, [[17,14,15], [35,32,33], [53,50,51], [60,57,59], [67,64,65]]);
const unlocks = available.size - base.length;
const passives = nodes.length - unlocks;
assert.deepEqual([unlocks, passives], [38, 30]);
assert.deepEqual(available, new Set(Object.keys(actions.BASE_ACTION_DEFINITIONS)));
for (const id of available) assert.equal(actions.getActionDefinition(id)?.id, id);

const output = [
  '// Generated from ' + revision + ' by node realm/checks/talents.mjs --write',
  'pub const COUNT: u32 = ' + nodes.length + ';\n',
  '/// Trees 0 through 3 are melee, ranged, magic and survival. A zero gate means no skill',
  '/// requirement. Missing parents use COUNT. Passive text describes the original bonus.',
  '#[derive(Clone, Copy)]',
  'pub struct Node {',
  "    pub id: &'static str,",
  "    pub name: &'static str,",
  "    pub description: &'static str,",
  "    pub action: &'static str,",
  "    pub passive: &'static str,",
  '    pub tree: u32,',
  '    pub tier: u32,',
  '    pub cost: u32,',
  '    pub gate: u32,',
  '    pub first: u32,',
  '    pub second: u32,',
  '}\n',
  '#[total]',
  'pub fn node(index: u32) -> Option<Node>',
  '    ensures outside { ' + nodes.length + ' ≤ index → result ≡ None }',
  '{',
  '    if index >= COUNT { return None; }',
  '    let (' + fields + ') = match index {',
  ...rows.map((row,i) => '        ' + i + ' => (' + row.map(x => JSON.stringify(x)).join(', ') + '),'),
  '        _ => return None,',
  '    };',
  '    Some(Node { ' + fields + ' })',
  '}\n',
  '#[total]',
  "pub fn base(index: u32) -> &'static str {",
  '    match index {',
  ...base.map((id,i) => '        ' + i + ' => ' + JSON.stringify(id) + ','),
  '        _ => "",',
  '    }',
  '}\n',
].join('\n');
const target = new URL('../talents/src/data.rt', import.meta.url);
if (values.write) {
  mkdirSync(new URL('.', target), {recursive:true});
  writeFileSync(target, output);
}
assert.ok(readFileSync(target).equals(Buffer.from(output)), 'Talent data differs. Regenerate with --write.');
console.log(JSON.stringify({revision, count:nodes.length, unlocks, passives, base:base.length, joins,
  sha256:createHash('sha256').update(output).digest('hex')}));
