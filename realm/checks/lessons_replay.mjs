// Node 24. node realm/checks/lessons_replay.mjs [PROBE | --reference-only] [--game PATH]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, skills} from './lessons-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals: true, options: {
  game: {type: 'string'}, 'reference-only': {type: 'boolean'},
}});
assert.ok(positionals.length <= 1 && !(positionals.length && values['reference-only']));
const probe = positionals[0] ?? 'bazel-bin/realm/talents/probe/probe';
const {nodes, run, base, registry} = await fixture(values.game);
const indices = new Map(nodes.map((node, i) => [node.id, i]));
const roots = nodes.filter(n => !n.prerequisites.length);
assert.deepEqual([indices.size, roots.length, base.length, registry.length], [68, 15, 12, 50]);

function masks(allocations = {}) {
  const bits = [0, 0, 0, 0];
  for (const id of Object.keys(allocations)) {
    const i = indices.get(id);
    assert.ok(i !== undefined, id);
    bits[Math.floor(i / 18)] |= 1 << (i % 18);
  }
  return bits;
}

const input = [], expected = [], outcomes = {};
let resets = 0, injectedRollbacks = 0;
const start = {levels: {}, turns: 50_000};
const train = (before, skill, level) => ({...before, levels: {...before.levels, [skill]: level}});
async function step(before, op, index = 0, target = 'OK') {
  const levels = skills.map(skill => before.levels[skill] ?? 1);
  const request = [op, index, before.turns, ...levels, ...masks(before.allocations)].join(' ');
  const {code, state, available, after} = await run(before, op, index);
  assert.equal(code, target, request);
  const {totalPointsEarned: earned, totalPointsSpent: spent, availablePoints: left} = state;
  assert.equal(earned, levels.reduce((sum, level) => sum + level - 1, 5));
  assert.ok(left >= 0 && left === earned - spent);
  input.push(request);
  expected.push([code, earned, spent, left, after.turns, ...masks(after.allocations),
    ...available.sort()].join('\t'));
  outcomes[code] = (outcomes[code] ?? 0) + 1;
  if (op === 'reset' && code === 'OK') resets++;
  return after;
}

// Fresh player with no skill rows. An exhausted balance coincides with duplicate,
// unknown, missing parent and insufficient combat level on different requests.
await step(start, 'read');
await step(start, 'reset', 0, 'NOTHING_TO_RESPEC');
await step({...start, turns: 0}, 'reset', 0, 'NOTHING_TO_RESPEC');
await step(start, 'buy', nodes.length, 'NODE_NOT_FOUND');
let invested;
for (const root of roots) {
  const i = indices.get(root.id);
  const owned = await step(start, 'buy', i);
  if (i === 0) invested = owned;
  await step(owned, 'buy', i, 'ALREADY_ALLOCATED');
  await step(owned, 'buy', 4, 'INSUFFICIENT_POINTS');
}
await step(invested, 'buy', 0xffffffff, 'NODE_NOT_FOUND');
for (const skill of skills) {
  let player = await step(train(invested, skill, 2), 'read');
  player = await step(train(player, skill, 5), 'buy', 18, 'INSUFFICIENT_POINTS');
  await step(train(player, skill, 6), 'buy', 18);
}
for (const root of [0, 18, 36]) {
  const funded = train(start, 'mining', 11);
  await step(funded, 'buy', root + 4, 'PREREQUISITE_NOT_MET');
  const player = await step(funded, 'buy', root);
  await step(player, 'buy', root + 4, 'SKILL_GATE_NOT_MET');
}
await resetCases(invested);
const progressionRows = input.length;

// Buy just the ancestors in topological order. The high noncombat levels pay
// for the entire path even one skill level below the gate. Each missing-parent
// case buys every other ancestor, including the other arm of a join.
function ancestors(node, path = new Set()) {
  for (const id of node.prerequisites) {
    const i = indices.get(id);
    assert.ok(i < indices.get(node.id));
    ancestors(nodes[i], path);
    path.add(i);
  }
  return path;
}
let edges = 0, joins = 0, gates = 0;
for (const [i, node] of nodes.entries()) {
  const parents = node.prerequisites.map(id => indices.get(id));
  if (!parents.length) continue;
  if (parents.length === 2) joins++;
  const gate = node.skillLevelGate;
  const funded = {...start, levels: {mining: 100, foraging: 100}};
  const ready = gate ? train(funded, gate.skill, gate.level) : funded;
  const path = ancestors(node);
  for (const missing of parents) {
    let player = ready;
    for (const j of path) if (j !== missing) player = await step(player, 'buy', j);
    await step(player, 'buy', i, 'PREREQUISITE_NOT_MET');
    player = await step(player, 'buy', missing);
    await step(player, 'buy', i);
    edges++;
  }
  if (gate) {
    let player = train(funded, gate.skill, gate.level - 1);
    for (const j of path) player = await step(player, 'buy', j);
    player = await step(player, 'buy', i, 'SKILL_GATE_NOT_MET');
    await step(train(player, gate.skill, gate.level), 'buy', i);
    gates++;
  }
}
assert.deepEqual([edges, joins, gates], [58, 5, 42]);

// One shared balance through all four trees. The last purchase is one point
// short until a level-up, then consumes the exact remainder.
const maximum = Object.fromEntries(skills.map(skill => [skill, 100]));
let full = train({...start, levels: maximum}, 'jewelcrafting', 59);
for (const i of nodes.keys()) {
  if (i === nodes.length - 1) {
    full = await step(full, 'buy', i, 'INSUFFICIENT_POINTS');
    full = train(full, 'jewelcrafting', 60);
  }
  full = await step(full, 'buy', i);
  await step(full, 'buy', i, 'ALREADY_ALLOCATED');
}
assert.deepEqual(masks(full.allocations), [0x3ffff, 0x3ffff, 0x3ffff, 0x3fff]);
assert.deepEqual(expected.at(-1).split('\t').slice(9), registry.sort());
await step({...full, levels: maximum}, 'read');

await resetCases(full);

async function resetCases(player) {
  for (const turns of [0, 49_999]) {
    await step({...player, turns}, 'reset', 0, 'INSUFFICIENT_TURNS');
  }
  // A synthetic write fault exercises rollback only in the service harness.
  // It has no native counterpart and contributes no transcript row.
  assert.equal((await run(player, 'reset', 0, true)).code, 'INJECTED');
  injectedRollbacks++;
  for (const turns of [50_000, 86_400]) {
    const cleared = await step({...player, turns}, 'reset');
    await step(cleared, 'reset', 0, 'NOTHING_TO_RESPEC');
    await step(cleared, 'buy', 0);
  }
}

// Freeze the oracle before invoking the probe. Sort only the action columns,
// preserving duplicate entries so an extra action cannot silently disappear.
const hash = data => createHash('sha256').update(data).digest('hex');
const requests = input.join('\n') + '\n';
const referenceHash = hash(expected.join('\n') + '\n');
let probeHash = null;
if (!values['reference-only']) {
  const lines = execFileSync(probe, [], {env: {}, input: requests, encoding: 'utf8',
    timeout: 90_000, maxBuffer: 16 * 1024 ** 2}).split(/\r?\n/);
  assert.equal(lines.pop(), '', 'missing final newline');
  assert.equal(lines.length, expected.length, 'wrong probe row count');
  const actual = lines.map((line, i) => {
    const fields = line.split('\t');
    const row = [...fields.slice(0, 9), ...fields.slice(9).sort()].join('\t');
    assert.equal(row, expected[i], 'Mismatch at row ' + (i + 1) + ' [' + input[i] + ']');
    return row;
  });
  probeHash = hash(actual.join('\n') + '\n');
  assert.equal(probeHash, referenceHash);
}
console.log(JSON.stringify({revision, compared: probeHash !== null, rows: input.length,
  uniqueRows: new Set(input).size, progressionRows, highLevelRows: input.length - progressionRows,
  roots: roots.length, skills: skills.length, purchases: nodes.length, edges, joins, gates,
  baseActions: base.length, unlockedActions: registry.length - base.length, resets, injectedRollbacks, outcomes,
  input_sha256: hash(requests), reference_sha256: referenceHash, probe_sha256: probeHash}));
