// Generate both sides of the transcript from the pinned game before starting the probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {ambushFight} from './wild-reference.mjs';

const worker = process.argv[2];
if (!worker) throw Error('usage: node realm/checks/ambush_replay.mjs PROBE|--reference-only');

const view = new DataView(new ArrayBuffer(8));
function bits(value) {
  view.setFloat64(0, value);
  return view.getBigUint64(0);
}

const input = [], expected = [];
const outcomes = [null,'victory','defeat','draw'];
const counts = {victory:0, defeat:0, draw:0};
let rounds = 0, draws = 0;

function replay(mob, prefix, elite, hp, stamina, mana, level, seed) {
  const row = [7, mob, prefix, elite, hp, bits(stamina), bits(mana), level, seed].join(' ');
  const cap = 100 + 3*Math.floor((level+2)/3);
  assert.ok(hp >= 1 && hp <= 125 && stamina >= 0 && stamina <= cap && mana >= 0 && mana <= 53, row);
  const result = ambushFight(mob, prefix, elite, hp, stamina, mana, level, seed);
  assert.equal(result.length, 11, row);
  const [outcome,n,used,end,health,energy,magic,enemy,maximum,xp,first] = result;
  assert.ok(result.every((x,i) => i === 5 || i === 6 || (x >>> 0) === x), row);
  assert.ok(outcomes[outcome] && n >= 1 && n <= 100 && first <= 1, row);
  assert.ok(health <= hp && enemy <= maximum && energy >= 0 && energy <= cap && magic >= 0 && magic <= 53, row);
  input.push(row);
  expected.push(['OK',outcome,n,used,end,health,bits(energy),bits(magic),enemy,maximum,xp,first].join('\t'));
  counts[outcomes[outcome]]++;
  rounds += n;
  draws += used;
  return result;
}

// HP, stamina, mana, departure melee level, seed. Straddle Light Attack's cost
// and the first change in maximum stamina at level four.
const starts = [
  [125,103,53,1,42],
  [125,0,0,1,0xffffffff],
  [1,10.5,3.75,1,0],
  [1,9.999999999999998,52.875,2,1],
  [43,10,47.85,3,0x7fffffff],
  [124,103.125,47.849999999999994,4,0x80000000],
  [75,0.25,0.875,10,44],
  [14,201.5,52.875,100,52],
  [125,202,53,100,1782],
];
for (let mob=0; mob<11; mob++) {
  for (let prefix=0; prefix<11; prefix++) {
    for (const elite of [0,1]) {
      for (const start of starts) replay(mob, prefix, elite, ...start);
      const varied = Math.imul((11*mob + prefix)*2 + elite + 1, 0x9e3779b1) >>> 0;
      replay(mob, prefix, elite, 125, 198.75, 1.125, 99, varied);
    }
  }
}

// A one-round mouse victory leaves both fractions intact. Carry the exact
// HP, pools and stream into a defend or a multi-round elite fight.
for (const [stamina,mana,mob,prefix,elite] of [
  [10.25,0.875,1,0,0],
  [201.99999999999997,52.99999999999999,10,4,1],
]) {
  const level = 100;
  const [outcome,n,,seed,hp,energy,magic] = replay(1,0,0,125,stamina,mana,level,1782);
  assert.equal(outcome, 1);
  assert.equal(n, 1);
  assert.equal(energy, stamina-10);
  assert.equal(magic, mana);
  const next = replay(mob,prefix,elite,hp,energy,magic,level,seed);
  assert.ok(next[1] > 1);
  if (elite) assert.equal(next[6], 53);
}

const requests = input.join('\n') + '\n';
const responses = expected.join('\n') + '\n';
if (worker !== '--reference-only') {
  const actual = execFileSync(worker, [], {
    input:requests, env:{}, timeout:60000, maxBuffer:4*1024**2, encoding:'utf8',
  }).split('\n');
  for (const [i, line] of expected.entries()) {
    assert.equal(actual[i], line, `row ${i+1} [${input[i]}] expected ${line} got ${actual[i]}`);
  }
  assert.equal(actual.length, expected.length+1, 'unexpected response count');
  assert.equal(actual.at(-1), '', 'expected final newline');
}
const sha256 = text => createHash('sha256').update(text).digest('hex');
console.log(JSON.stringify({fights:input.length, rounds, draws, counts,
  input_sha256:sha256(requests), output_sha256:sha256(responses)}, null, 2));
