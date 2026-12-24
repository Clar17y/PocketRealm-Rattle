// Node 24. Usage: node realm/checks/outfit_replay.mjs [PROBE | --reference-only] [--game PATH]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './outfit-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.ok(positionals.length <= Number(compared));
const probe = positionals[0] ?? 'bazel-bin/realm/outfit/probe/probe';
const f = await fixture(values.game);
const {templates, slots, skills, statNames, rarities} = f;
const input = [], expected = [];
function record(row, answer) {
  assert.ok(row.every(n => Number.isSafeInteger(n) && n >= 0));
  input.push(row.join(' '));
  expected.push(answer.join('\t'));
}

const results = {OK:0, NOT_FOUND:0, INVALID_SLOT:0, INVALID_STACK:0, INSUFFICIENT_LEVEL:0};
const groups = slots.map(() => []);
const gates = [0,0,0,0];
for (const [i,t] of templates.entries()) {
  const kind = i+1, slot = slots.indexOf(t.slot)+1;
  groups[slot-1].push(kind);
  const skill = skills.indexOf(t.requiredSkill);
  gates[skill]++;
  const high = [100,100,100,100], low = [1,1,1,1];
  async function check(requested, levels, owned = 1, quantity = 1) {
    const args = [kind,requested,...levels,owned,quantity];
    const code = await f.equip(...args);
    results[code]++;
    record([1,...args], code === 'OK' ? [code] : ['ERR',code]);
  }
  // Exercise every requested slot, then overlap failures so precedence is visible.
  for (let s = 1; s <= slots.length; s++) await check(s, high);
  const wrong = slot % slots.length + 1;
  await check(slot, high, 0);
  await check(slot, high, 1, 2);
  await check(wrong, low, 0, 2);
  await check(wrong, low, 1, 2);
  await check(slot, low, 1, 2);
  for (const level of [t.requiredLevel-1,t.requiredLevel,t.requiredLevel+1]) {
    if (level < 1 || level > 100) continue;
    for (const other of [low,high]) await check(slot, other.with(skill,level));
  }
}
const eligibility = input.length;
assert.ok(Object.values(results).every(Boolean) && gates.every(Boolean));

function bits(n) {
  const bytes = Buffer.alloc(8);
  bytes.writeDoubleBE(n);
  return bytes.readBigUInt64BE().toString();
}
const counts = Array(13).fill(0);
let fractional = 0, brokenBelts = 0;
async function project(champion, used, pieces) {
  const {totals,capacity} = await f.stats(champion,used,pieces);
  const answer = statNames.map(name => {
    const n = totals[name];
    assert.ok(Number.isFinite(n) && n >= 0);
    if (name === 'critChance' || name === 'critDamage') return bits(n);
    assert.ok(Number.isSafeInteger(n));
    return n;
  });
  assert.ok(Number.isSafeInteger(capacity) && capacity >= 0);
  record([2,champion,used,pieces.length,...pieces.flat()], ['OK',...answer,capacity]);
  counts[pieces.length]++;
  if (!Number.isInteger(totals.critChance) && !Number.isInteger(totals.critDamage)) fractional++;
  if (pieces.some(p => templates[p[0]-1].slot === 'belt' && !p[2] && p.at(-1))) brokenBelts++;
  return capacity;
}

const zero = Array(statNames.length).fill(0);
const cross = [1,2,3,4,5,6,7,8,9,3,17,4];
const maximum = [...Array(11).fill(50),8];
const ranks = rarities.map((_,i) => i+1);
const cycles = Math.max(...groups.map(g => g.length));
for (const champion of [0,1]) {
  const base = await project(champion,0,[]);
  for (const used of [base-1,base,base+1,500]) await project(champion,used,[]);
  for (const [i,t] of templates.entries()) {
    for (const rank of ranks) for (const working of t.maxDurability ? [0,1] : [0]) {
      await project(champion,0,[[i+1,rank,working,...zero]]);
      await project(champion,500,[[i+1,rank,working,...cross]]);
    }
  }

  // Cycle through every template in complete outfits. Also vary length,
  // durability and the fractions added between critical base stats.
  for (let j = 0; j < cycles; j++) {
    const full = groups.map((group,i) => {
      const kind = group[j % group.length];
      const working = Number(templates[kind-1].maxDurability > 0);
      const bonus = j === 0 ? zero : j === 1 ? maximum :
        cross.with(9,(i+j)%51).with(10,(3*i+j)%51).with(11,(i+j)%9);
      return [kind,ranks[(i+j)%ranks.length],working,...bonus];
    });
    const capacity = await project(champion,0,full);
    for (const used of [capacity-1,capacity,capacity+1]) await project(champion,used,full);
    const mixed = full.map((piece,i) => (i+j)%3 ? piece : piece.with(2,0));
    await project(champion,500,mixed);
    await project(champion,j,mixed.slice(0,2+j%10));
  }
}
assert.ok(counts.every(Boolean) && fractional && brokenBelts);

// Finish the complete original-service transcript before starting the probe.
const requests = input.join('\n') + '\n', responses = expected.join('\n') + '\n';
if (compared) {
  const actual = execFileSync(probe, [], {env:{}, input:requests, encoding:'utf8',
    timeout:90000, maxBuffer:16*1024**2}).split('\n');
  for (const [i,line] of expected.entries()) {
    assert.equal(actual[i], line, `Row ${i+1} [${input[i]}] expected ${line}, got ${actual[i]}`);
  }
  assert.equal(actual.length, expected.length+1);
  assert.equal(actual.at(-1), '');
}
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({ok:true, revision, compared, rows:input.length, templates:templates.length,
  slots:slots.length, gates, eligibility, results, projections:input.length-eligibility,
  by_piece_count:counts, rarities:ranks.length, champions:[0,1], fractional, brokenBelts,
  input_sha256:hash(requests), output_sha256:hash(responses)}));
