import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { craft, rarity, tiers } from '../rolls/game.mjs';
import { item, project, replay, stats, slots } from './game.mjs';

const random = generator(20261222);
const unit = () => ((random() >>> 5) * 67108864 + (random() >>> 6)) / 2 ** 53;
const top = fromBits(bits(1) - 1n);
const rolls = grid('ordered/bonuses/bonus');
const widths = Array(8).fill(0);
const frequencies = Array(12).fill(0);
const examples = {};
let rows = 0, checksum = 0, repeated = 0, nonDecimal = 0, empty = 0, consumed = 0;
const float = i => i >= 12 || (i >= 5 && i % 2 === 1);

function onTape(draws, fn) {
  return replay((reset, count) => {
    reset(draws);
    return [fn(), count()];
  });
}

function sample(kind, slot, tier, supplied, base, draws) {
  const input = item(kind, slot, base);
  const out = replay((reset, count) => project(kind, slot, tier, supplied, base, draws, reset, count));
  const [actual, calls] = onTape(draws, () => rarity.rollBonusStatsForRarity({
    ...input, rarity: tiers[tier],
    statRolls: supplied ? draws.filter((_, i) => i % 2 === 0) : undefined,
    bonusPercentRolls: supplied ? draws.filter((_, i) => i % 2 === 1) : undefined,
  }));
  assert.equal(out[3], calls);
  assert.equal(calls, supplied ? 0 : 2*out[2]);
  assert.equal(actual === null, out[2] === 0);
  if (actual === null) empty++;
  const keys = Object.keys(actual ?? {});
  assert.ok(keys.every(k => stats.includes(k)));
  const duplicates = keys.length < out[2];
  if (duplicates) repeated++;
  const totals = stats.map(stat => actual?.[stat] ?? 0);
  assert.deepEqual(out.slice(12), totals);
  const changed = totals.some(x => Math.round(x*100)/100 !== x);
  if (changed) nonDecimal++;
  widths[out[1]]++;
  consumed += calls;
  for (let i = 0; i < out[2]; i++) frequencies[out[4+2*i]-1]++;
  const fields = out.map((v, i) => float(i) ? bits(v) : v);
  rows = rolls.write([kind, slot, tier, supplied, ...base, ...draws.map(bits)], fields);
  for (const x of fields) checksum += typeof x === 'bigint' ? Number((x >> 32n) ^ (x & 0xffffffffn)) : x;
  if (duplicates) examples.duplicates ??= { row: rows, actual };
  if (changed) examples.reRounded ??= { row: rows, actual, picks: out.slice(4,12) };
  return actual;
}

// Recreate the epic row of the earlier craft experiment, starting before
// the unused bonus, and replay the six subsequent draws in the new kernel.
const weapon = [70,0,0,0,0,0,20,10,0,0];
const sequence = [0.0002, 0, 0, 0.95, 0.98, 0.95, 0.98, 0.95, 0.98];
const [linked, totalDraws] = onTape(sequence, () => {
  const input = item(1, 1, weapon);
  const first = craft.calculateCraftingCrit({ ...input, skillLevel: 10, requiredLevel: 10, luckStat: 0 });
  const stored = rarity.rollBonusStatsForRarity({ ...input, rarity: first.rarity });
  return { first: [first.rarity, first.bonusStat, first.bonusValue], stored };
});
assert.deepEqual(linked, { first: ['epic', 'attack', 7], stored: { luck: 9 } });
assert.equal(totalDraws, 9);
assert.deepEqual(sample(1, 1, 3, 0, weapon, [...sequence.slice(3), 0, 0]), linked.stored);
const normal = [10,20,30,40,50,60,70,80,90,100];
sample(1, 7, 3, 0, normal, [0,0,0,0.5,0,0.5,0,0]);
sample(1, 7, 3, 0, normal, [0,0.5,0,0.5,0,0,0,0]);
sample(1, 7, 4, 1, normal, [0,0,0,0,0,0,0,0]);

for (const kind of [0, 1, 2]) for (let slot = 0; slot < slots.length; slot++) {
  for (let mask = 0; mask < 32; mask++) {
    const base = normal.map((v, i) => i < 5 && !(mask & (1 << i)) ? 0 : v);
    for (let tier = 0; tier <= 4; tier++) for (const supplied of [0,1]) {
      sample(kind, slot, tier, supplied, base, [0,0,0.5,0.5,top,top,0.25,0.75]);
    }
  }
}

const near = x => [fromBits(bits(x)-1n), x, fromBits(bits(x)+1n)];
for (const kind of [1, 2]) for (let slot = 0; slot < slots.length; slot++) {
  for (const value of [0,1,5,10,15,99,1000,1000000]) {
    const base = Array(10).fill(value);
    const data = item(kind, slot, base);
    const n = craft.getEligibleBonusStats(data.itemType, data.baseStats, data.slot).length;
    const choices = [0, top];
    for (let i = 1; i < n; i++) choices.push(...near(i/n));
    for (const x of choices) for (const supplied of [0,1]) {
      for (const p of [0.05, 0.25, 0.5, 0.75, 0.95]) {
        const [a,b,c] = near(p);
        sample(kind, slot, 4, supplied, base, [x,a,x,b,x,c,x,top]);
      }
    }
  }
}
const directed = rows;
while (rows < 100000) {
  sample(1 + random()%2, random()%13, random()%5, random()%2,
    Array.from({ length: 10 }, () => random()%1001), Array.from({ length: 8 }, unit));
}
assert.equal(rolls.close(), 100000);
assert.ok(Number.isSafeInteger(checksum));
assert.ok(frequencies.every(n => n > 0));
console.log(JSON.stringify({ rows, directed, widths, frequencies, empty, repeated, nonDecimal, consumed,
  linked, totalDraws, examples, checksum }, null, 2));
