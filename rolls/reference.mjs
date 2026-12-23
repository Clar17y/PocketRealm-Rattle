// Synchronous engine calls only. Each pair uses the same recorded first draw.
import assert from 'node:assert/strict';
import { gem, craft, rarity, equipment, resource, multiplier, tiers } from './game.mjs';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';

const random = generator(20261222);
const unit = () => ((random() >>> 5) * 67108864 + (random() >>> 6)) / 2 ** 53;
const paired = grid('ordered/rolls/roll');
const batch = grid('ordered/rolls/batch');
const usage = { 0: 0, 1: 0, 5: 0, 7: 0, 9: 0 };
const counts = { gem: 0, eligible: 0, champion: 0, common: 0, uncommon: 0, rare: 0, epic: 0 };
const equal = { gem: 0, crit: 0, rare: 0, epic: 0 };
const examples = {};
let rows = 0, checksum = 0;
let tape = [], cursor = 0;
function take() {
  if (cursor >= tape.length) throw Error('Random tape exhausted');
  return tape[cursor++];
}

function pair(skill, need, luck, champion, eligible, draw, linked = false) {
  const factor = multiplier(champion);
  const g = gem.rollGemCrit({ skillLevel: skill, nodeLevel: need, luckStat: luck, championMultiplier: factor }, draw);
  const input = { skillLevel: skill, requiredLevel: need, luckStat: luck, championMultiplier: factor,
    ...(eligible ? equipment : resource) };
  if (!linked) {
    tape = [draw, 0, 0, 0.95, 0.98, 0.95, 0.98, 0.95, 0.98];
    cursor = 0;
  }
  const before = cursor;
  const c = craft.calculateCraftingCrit(input);
  const initial = cursor - before;
  // Reproduce the two engine calls in craftRouteService in order. A hit
  // already sampled a bonus, but the service writes the second result.
  const stored = rarity.rollBonusStatsForRarity({ ...input, rarity: c.rarity });
  const consumed = cursor - before;
  const tier = tiers.indexOf(c.rarity);
  assert.equal(c.isCrit, tier > 0);
  assert.equal(initial, eligible + 2 * Number(c.isCrit));
  assert.equal(consumed, initial + 2 * tier);
  assert.equal(stored !== null, c.isCrit);
  assert.equal(g.isCrit, draw < g.critChance);
  assert.ok(draw >= 0 && draw < 1);
  const chances = [
    craft.calculateCritChance(skill, need, luck),
    craft.calculateRareCraftChance(skill, need, luck),
    craft.calculateEpicCraftChance(skill, need, luck),
    c.critChance, c.rareCraftChance, c.epicCraftChance,
  ];
  const inputRow = [skill, need, luck, champion, eligible, bits(draw)];
  const output = [bits(g.critChance), Number(g.isCrit), ...chances.map(bits),
    tier, Number(c.isCrit), initial, consumed];
  rows = paired.write(inputRow, output);
  for (const x of output) checksum += typeof x === 'bigint' ? Number((x >> 32n) ^ (x & 0xffffffffn)) : x;
  usage[consumed]++;
  counts.gem += Number(g.isCrit);
  counts.champion += champion;
  counts.eligible += eligible;
  counts[c.rarity]++;
  equal.gem += Number(draw === g.critChance);
  if (eligible) {
    equal.crit += Number(draw === c.critChance);
    equal.rare += Number(draw === c.rareCraftChance);
    equal.epic += Number(draw === c.epicCraftChance);
  }
  examples[consumed] ??= { row: rows, skill, need, luck, champion, eligible, draw, rarity: c.rarity,
    initial, consumed, firstStat: c.bonusStat, firstValue: c.bonusValue, stored };
}

function boundaries(skill, need, luck, champion) {
  const factor = multiplier(champion);
  const g = gem.calculateGemCritChance(skill, need, luck, factor);
  const c = craft.calculateCraftingCrit({
    ...equipment, skillLevel: skill, requiredLevel: need, luckStat: luck, championMultiplier: factor,
  }, { critRoll: 0.75 });
  const inputs = new Set([0, fromBits(bits(1) - 1n)]);
  for (const limit of [g, c.critChance, c.rareCraftChance, c.epicCraftChance]) {
    if (limit > 0) inputs.add(fromBits(bits(limit) - 1n));
    inputs.add(limit);
    inputs.add(fromBits(bits(limit) + 1n));
  }
  return inputs;
}

const original = Math.random;
const linkedCount = 4096;
let directed, linkedStart, linkedDraws, actions = 0, gems = 0;
try {
  Math.random = take;
  // Matching skill, no luck. A tier uses the same draw as the critical test.
  for (const draw of [0.02, 0.002, 0.0002, 0.05]) pair(10, 10, 0, 0, 1, draw);
  pair(10, 10, 0, 0, 0, 0);
  for (let delta = -100; delta <= 100; delta++) {
    const skill = Math.max(0, delta), need = Math.max(0, -delta);
    for (const luck of [0, 1, 2, 5, 10, 25, 49, 50, 70, 99, 100, 225, 1_000_000]) {
      for (const champion of [0, 1]) {
        const draws = boundaries(skill, need, luck, champion);
        for (const draw of draws) {
          for (const eligible of [0, 1]) pair(skill, need, luck, champion, eligible, draw);
        }
      }
    }
  }
  directed = rows;
  // Subsequent items start where the preceding item left the tape.
  tape = Array.from({ length: linkedCount * 9 }, unit);
  cursor = 0;
  linkedStart = rows + 1;
  for (let i = 0; i < linkedCount; i++) {
    pair(random() % 101, random() % 101, random() % 101, i % 2, Number(i % 7 !== 0), tape[cursor], true);
  }
  linkedDraws = cursor;
  while (rows < 240000) {
    pair(random() % 101, random() % 101, random() % 251, random() % 2, random() % 2, unit());
  }
  assert.equal(rows, 240000);
  assert.ok(Number.isSafeInteger(checksum));
  assert.ok([...Object.values(usage), ...Object.values(equal)].every(x => x > 0));
  for (let i = 0; i < 4096; i++) {
    const skill = random() % 101, need = random() % 101, luck = random() % 101, champion = i % 2;
    const input = { skillLevel: skill, nodeLevel: need, luckStat: luck, championMultiplier: multiplier(champion) };
    const n = i === 4095 ? 65536 : i % 129;
    const cutoff = gem.calculateGemCritChance(skill, need, luck, input.championMultiplier);
    tape = Array.from({ length: n }, (_, k) => k < 3 ? fromBits(bits(cutoff) + BigInt(k-1)) : unit());
    cursor = 0;
    const observed = gem.rollGemCritBatch(input, n);
    assert.equal(cursor, n);
    assert.deepEqual(observed, gem.rollGemCritBatch(input, n, tape));
    assert.equal(observed.critChance, cutoff);
    assert.equal(observed.gemsFound, tape.filter(x => x < cutoff).length);
    batch.write([skill, need, luck, champion, n, ...tape.map(bits)], [bits(cutoff), observed.gemsFound]);
    actions += n;
    gems += observed.gemsFound;
  }
} finally {
  Math.random = original;
}
console.log(JSON.stringify({ rolls: paired.close(), directed, linkedStart, linkedCount, linkedDraws,
  checksum, usage, counts, equal, examples, batches: batch.close(), actions, gems }, null, 2));
