import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { boss, flee } from './game.mjs';
import { fixture } from './service.mjs';

const rand = generator(20261222);
const unit = () => ((rand() >>> 5) * 67108864 + (rand() >>> 6)) / 2 ** 53;
const top = fromBits(bits(1) - 1n);
const gridFor = name => grid('ordered/escape/' + name);
const players = gridFor('defeat'), enemies = gridFor('enemy'), scores = gridFor('score');
const healing = gridFor('healing'), escapeEdge = gridFor('edge');
const exact = { targets: 0, missed: 0, before: 0, after: 0 };
const outcomes = [0, 0, 0], states = [0, 0, 0, 0];
const traces = {}, examples = {};
let rows = 0, checksum = 0, directed, chanceTies = 0, thresholdChanges = 0, sequence;
let enemiesSeen = 0, subminute = 0, equalReturn = 0, zeroDebits = 0;

function around(x) {
  return [fromBits(bits(x)-1n), x, fromBits(bits(x)+1n)];
}

await fixture(async ({ defeat, encounter, sequence: linked }) => {
  sequence = await linked();
  assert.deepEqual(sequence, {
    first: [3,0,1,2], again: [3,0,1,2], overwritten: [2,0,1,0],
    healed: [1,1,0,0], absent: [0,0,0,0], savedFull: [0,0,0,0],
  });
  async function battle(row) {
    const out = await defeat(row);
    const draw = row[4];
    const [p, code, hp, cost, lost, left, trace] = out;
    assert.ok(code >= 0 && code <= 2 && lost + left === row[3]);
    assert.equal(code === 0, hp === 0 && cost === row[2]);
    assert.equal(trace, (lost > 0 ? 123 : 12) * (code === 0 ? 1000 : 10) + (code === 0 ? 567 : 4));
    outcomes[code]++;
    traces[trace] = (traces[trace] ?? 0) + 1;
    zeroDebits += Number(lost === 0);
    chanceTies += Number(draw === p);
    const altered = draw >= p ? 0 : draw >= 0.8*p ? 2 : 1;
    if (altered !== code) {
      thresholdChanges++;
      examples.threshold ??= { id: rows+1, row, chance: p, ratio: draw/p, product: 0.8*p, code, altered };
    }
    const raw = bits(p);
    rows = players.write([...row.slice(0,4), bits(draw)], [raw, ...out.slice(1)]);
    checksum += Number((raw >> 32n) ^ (raw & 0xffffffffn)) + code + hp + cost + lost + left + trace;
  }
  for (let delta = -100; delta <= 100; delta++) {
    const evasion = Math.max(0, delta), level = Math.max(0, -delta);
    const p = flee.calculateFleeChance(evasion, level);
    for (const hp of [1, 6, 7, 20, 99, 100, 1000000])
    for (const gold of [0, 1, 3, 4, 7, 19, 20, 100, 2147483647])
    for (const draw of [0, ...around(p*0.8), ...around(p), top]) {
      await battle([evasion, level, hp, gold, draw]);
    }
  }
  for (const pair of [[1000000, 0], [0, 1000000], [1000000, 1000000]]) {
    await battle([...pair, 1000000, 2147483647, 0.5]);
  }
  directed = rows;
  while (rows < 200000) {
    await battle([rand()%101, rand()%101, 1+rand()%10000, rand()%1000000, unit()]);
  }
  assert.equal(players.close(), 200000);
  assert.ok(Number.isSafeInteger(checksum));

  async function enemy(row) {
    const [exists, saved, cap, injury, now, draw] = row;
    const out = await encounter(row);
    const [current, status, deleted, used, returned] = out;
    assert.equal(deleted, Number(status === 1));
    assert.equal(used, Number(status >= 2));
    assert.equal(returned, status === 3 ? current : 0);
    assert.equal(Boolean(exists), status !== 0);
    assert.ok(saved <= current && current <= cap);
    states[status]++;
    if (used && draw === 0.3) {
      assert.equal(status, 3);
      equalReturn++;
    }
    if (exists && now >= injury && now-injury < 60000 && current > saved) {
      subminute++;
      examples.subminute ??= { row, out };
    }
    enemiesSeen = enemies.write([...row.slice(0,5), bits(draw)], out);
  }
  for (const cap of [1, 2, 5, 10, 15, 33, 49, 50, 51, 99, 100, 101, 200, 1000, 1000000])
  for (const saved of new Set([0, 1, Math.floor(cap/2), cap-1, cap]))
  for (const exists of [0, 1])
  for (const draw of [0, ...around(0.30), top]) {
    await enemy([exists, saved, cap, 1000, 999, draw]);
    for (const now of [0, 1, 6, 999, 1000, 29999, 30000, 59999, 60000, 60001,
      119999, 120000, 600000, 5999999, 6000000, 7200000, 31536000999]) {
      await enemy([exists, saved, cap, 0, now, draw]);
    }
  }
  while (enemiesSeen < 120000) {
    const cap = 1 + rand()%5000;
    await enemy([Number(rand()%5 !== 0), rand()%(cap+1), cap, rand()%1000000, rand()%7000000, unit()]);
  }
  assert.equal(enemies.close(), 120000);

  // Separate probes after the initial grids. A one-point difference at
  // full health affects both deletion and the cursor of the next draw.
  for (let cap = 1; cap <= 4000; cap++) for (let gain = 2; gain < cap; gain++) {
    if ((gain * 6000000) % cap !== 0) continue;
    exact.targets++;
    const time = gain * 6000000 / cap;
    for (const offset of [-1, 0, 1]) {
      const row = [1, cap-gain, cap, 0, time+offset, 0.3];
      const result = await encounter(row);
      const id = healing.write([...row.slice(0,5), bits(0.3)], result);
      if (!offset && result[0] < cap) {
        assert.deepEqual(result, [cap-1, 3, 0, 1, cap-1]);
        exact.missed++;
        examples.healing ??= { id, row, result };
      }
      if (offset < 0 && result[0] === cap) exact.before++;
      if (offset > 0 && result[0] !== cap) exact.after++;
    }
  }
  examples.adjacent = [];
  for (const draw of [0.8*0.35, 0.28]) {
    const row = [5, 10, 200, 100, draw];
    const result = await defeat(row);
    examples.adjacent.push({ row, result });
    escapeEdge.write([...row.slice(0,4), bits(draw)], [bits(result[0]), ...result.slice(1)]);
  }
});

let scoreCount = 0;
function score(row) {
  const [totalDamage, totalHealing, damageAbsorbed, roundsSurvived] = row;
  const amount = boss.calculateContributionScore({ totalDamage, totalHealing, damageAbsorbed, roundsSurvived });
  scoreCount = scores.write(row, [bits(amount)]);
}
const values = [0, 1, 2, 9, 10, 11, 100, 65535, 2147483647, 4294967295];
for (const d of values) for (const h of values) for (const a of values) for (const r of values) score([d,h,a,r]);
while (scoreCount < 100000) score([rand(), rand(), rand(), rand()]);
assert.equal(scores.close(), 100000);
console.log(JSON.stringify({ defeat: rows, directed, outcomes, chanceTies, thresholdChanges, zeroDebits,
  checksum, traces, enemy: enemiesSeen, states, subminute, equalReturn, score: scoreCount,
  healing: healing.close(), edge: escapeEdge.close(), exact, examples, sequence }, null, 2));
