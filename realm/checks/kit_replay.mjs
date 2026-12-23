// Freeze the original-service transcript before launching the native probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {kit} from './kit-reference.mjs';

const probe = process.argv[2];
if (!probe || process.argv.length !== 3) throw Error('Usage: node realm/checks/kit_replay.mjs PROBE|--reference-only');
const fields = {
  1: ['status', 'attack', 'armour', 'health', 'dodge'],
  2: ['status', 'initial', 'eligible', 'repairCost'],
  3: ['status', 'repairedMaximum'],
  4: ['status', 'remaining', 'warning', 'broken'],
  5: ['status', 'price'],
};
const input = [], expected = [], counts = [0, 0, 0, 0, 0];
async function record(op, ...args) {
  const words = await kit(op, ...args);
  const request = [op, ...args].join(' ');
  assert.equal(words.length + 1, fields[op].length, request);
  assert.ok(words.every(x => x === (x >>> 0)), request);
  counts[op-1]++;
  input.push(request);
  expected.push(['OK', ...words].join('\t'));
  return words;
}

for (const invalid of [
  [0], [1], [1, 16], [1, 1, 1], [2, 0, 8, 0], [2, 5, 8, 0], [2, 1, 8, 2],
  [3, 91, 1, 0], [3, 60, 0, 0], [3, 60, 6, 0], [3, 60, 1, 2**32],
  [4, -1, 60, 1, 0], [4, 101, 1, 0, 0], [4, 0, 60, 501, 0], [4, 1, 90, 1, 2],
  [5, 1, 1, 0, 61], [5, 4, 6, 0, 90], [5, 4, 1, 0, 0],
]) await assert.rejects(kit(...invalid), {code: 'ERR_ASSERTION'});

for (let mask = 0; mask < 16; mask++) {
  const result = await record(1, mask);
  if (!mask) assert.deepEqual(result, [0, 0, 0, 0]);
  if (mask === 15) assert.deepEqual(result, [12, 3, 5, 3]);
}

const kinds = [1, 2, 3, 4], rarities = [1, 2, 3, 4, 5];
const initial = [], costs = [];
for (const kind of kinds) {
  const prices = [];
  for (const melee of [0, 1, 6, 7, 8, 9, 10, 100]) {
    for (const broken of [0, 1]) {
      const [maximum, eligible, cost] = await record(2, kind, melee, broken);
      assert.equal(eligible, Number(kind !== 4 || melee >= 8));
      initial[kind-1] = maximum;
      prices[broken] = cost;
    }
  }
  costs.push(prices);
}
assert.deepEqual(costs, [[50, 75], [50, 75], [50, 75], [75, 113]]);

// Bracket each bucket with consecutive already-advanced uint32 words.
const repair = [];
for (const rarity of rarities) {
  const limit = 6 - rarity;
  const words = new Set([0, 1, 0xffffffff]);
  for (let i = 1; i <= limit; i++) {
    const cut = Math.ceil(i * 2**32 / (limit + 1));
    words.add(cut-1).add(cut);
  }
  const decay = Array(limit).fill(0);
  let destroyed = 0;
  for (let maximum = 0; maximum <= 90; maximum++) {
    for (const word of words) {
      const [next] = await record(3, maximum, rarity, word);
      if (!next) destroyed++;
      else {
        assert.ok(next < maximum && maximum - next <= limit);
        decay[maximum-next-1]++;
      }
    }
  }
  assert.ok(destroyed && decay.every(n => n > 0));
  repair.push({rarity, words: words.size, destroyed, decay});
}

const wear = [];
for (const enhanced of [0, 1]) {
  const summary = {enhanced, hitCounts: 0, warnings: 0, breaks: 0, alreadyBroken: 0};
  wear.push(summary);
  async function sample(current, maximum, hits) {
    const [left, warning, broken] = await record(4, current, maximum, hits, enhanced);
    assert.ok(left <= current && warning + broken <= 1);
    assert.equal(broken, Number(current > 0 && left === 0));
    if (!hits) assert.deepEqual([left, warning, broken], [current, 0, 0]);
    if (!current) summary.alreadyBroken++;
    summary.warnings += warning;
    summary.breaks += broken;
    return left;
  }
  for (let hits = 0; hits <= 500; hits++) {
    // Use the actual rounded loss to position both sides of each transition.
    const loss = 6000 - await sample(6000, 60, hits);
    assert.equal(9000 - await sample(9000, 90, hits), loss);
    summary.hitCounts++;
    const maximum = hits % 2 === enhanced ? 60 : 90;
    const alarm = maximum * 10;
    const currents = new Set([0, 1]);
    for (const edge of [loss, alarm, alarm + loss]) {
      for (const delta of [-1, 0, 1]) if (edge + delta >= 0) currents.add(edge + delta);
    }
    for (const current of currents) await sample(current, maximum, hits);
  }
  for (let maximum = 1; maximum < 90; maximum++) {
    if (maximum === 60) continue;
    const alarm = maximum * 10;
    for (const current of [1, alarm-1, alarm, alarm+1, alarm+3, alarm+4, alarm+5, alarm+6]) {
      await sample(current, maximum, 1);
    }
  }
  assert.ok(summary.warnings && summary.breaks && summary.alreadyBroken);
}

const sale = [];
for (const kind of kinds) {
  const fullPrices = [];
  for (const rarity of rarities) {
    const limit = initial[kind-1];
    const [base] = await record(5, kind, rarity, limit * 100, limit);
    fullPrices.push(base);
    for (let maximum = 1; maximum <= limit; maximum++) {
      const half = maximum * 50;
      const currents = new Set([0, 1, half-1, half, half+1, 2*half-1, 2*half]);
      // Also target floors inside the penalized interval for fractional wear.
      if (base) {
        for (const step of [2, base/4, base/2-1]) {
          const cut = Math.ceil(step * 2 * half / base);
          currents.add(cut-1).add(cut).add(cut+1);
        }
      }
      if (maximum === limit) currents.delete(2*half);
      for (const current of currents) {
        const [price] = await record(5, kind, rarity, current, maximum);
        if (!base || current >= half) assert.equal(price, base);
        else assert.ok(price >= 1 && price < base);
      }
    }
  }
  sale.push(fullPrices);
}
assert.deepEqual(sale[3], [20, 40, 80, 160, 320]);
assert.ok(input.length >= 5000 && input.length <= 40000);
assert.equal(new Set(input).size, input.length);

const requests = input.join('\n') + '\n';
const responses = expected.join('\n') + '\n';
function mismatch(i, field, want, got) {
  const show = x => x === undefined ? '<missing>' : JSON.stringify(x);
  throw Error(`row ${i+1} [${input[i] ?? 'no input'}] ${field} expected ${show(want)} actual ${show(got)}`);
}
if (probe !== '--reference-only') {
  const output = execFileSync(probe, [], {
    input: requests, env: {}, encoding: 'utf8', timeout: 60000, maxBuffer: 4*1024**2,
  });
  const actual = output.split('\n');
  if (actual.at(-1) === '') actual.pop();
  for (const [i, line] of expected.entries()) {
    if (actual[i] === line) continue;
    const want = line.split('\t'), got = actual[i]?.split('\t') ?? [];
    let j = 0;
    while (want[j] === got[j]) j++;
    mismatch(i, fields[input[i][0]][j] ?? 'extra field ' + j, want[j], got[j]);
  }
  if (actual.length > input.length) mismatch(input.length, 'extra row', '<EOF>', actual[input.length]);
  if (!output.endsWith('\n')) mismatch(input.length-1, 'line ending', '\n', undefined);
}
const sha256 = text => createHash('sha256').update(text).digest('hex');
console.log(JSON.stringify({revision, rows: input.length, counts, initial, costs, repair, wear, sale,
  input_sha256: sha256(requests), output_sha256: sha256(responses)}));
