import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { project, rarity, tiers } from './game.mjs';
import { invoke, upgrade } from './route.mjs';

const random = generator(20261222);
const unit = () => ((random() >>> 5) * 67108864 + (random() >>> 6)) / 2 ** 53;
const top = fromBits(bits(1) - 1n);
const samples = name => grid('ordered/rarity/' + name);
const drop = samples('drop'), select = samples('select'), price = samples('price'), forge = samples('forge');
const codes = [0, 0, 0, 0];
const counters = { freeAttempt: 0, namedUnspent: 0, bothConsumed: 0, ties: 0, zeroCommon: 0, empty: 0 };
const examples = {};
let checksum = 0, rows = 0;

function near(values) {
  const draws = new Set([0, top]);
  for (const x of values) {
    if (x > 0) draws.add(fromBits(bits(x) - 1n));
    if (x < 1) draws.add(x);
    if (x < top) draws.add(fromBits(bits(x) + 1n));
  }
  return draws;
}

function chances(weights) {
  const total = weights.reduce((a, b) => a + b);
  let prefix = 0;
  const points = total ? weights.slice(0, 4).map(w => (prefix += w) / total) : [];
  return { total, draws: near(points) };
}

function observe(draw, supplied, fn) {
  const original = Math.random;
  let used = 0;
  try {
    Math.random = () => { used++; return draw; };
    const tier = tiers.indexOf(fn(supplied ? draw : undefined));
    assert.ok(tier >= 0);
    return [tier, used];
  } finally {
    Math.random = original;
  }
}

for (const level of [...Array.from({ length: 331 }, (_, i) => i), 500, 1000000]) {
  for (const scale of [0, 1, 10, 50, 80, 100, 110, 120, 130, 150, 200, 333, 1000]) {
    const weights = rarity.calculateDropRarityWeights(level, scale / 100);
    const values = tiers.map(k => weights[k]);
    const { total, draws } = chances(values);
    for (const draw of draws) for (const supplied of [0, 1]) {
      const result = observe(draw, supplied, x => rarity.rollDropRarity(level, scale / 100, x));
      assert.deepEqual(result, observe(draw, supplied, x => rarity.rollRarityByWeights(weights, x)));
      assert.equal(result[1], Number(!supplied && total > 0));
      counters.empty += Number(!total);
      counters.zeroCommon += Number(total > 0 && !values[0] && !result[0]);
      drop.write([level, scale, supplied, bits(draw)], [...values.map(bits), bits(total), ...result]);
    }
  }
}

for (let i = 0; i < 2048; i++) {
  const values = [[0, 0, 0, 0, 0], [0, 1, 0, 0, 0], [2_000_000_000, 0, 0, 0, 1],
    [1, 1, 1, 1, 1]][i] ?? tiers.map(() => random() % 32);
  const weights = Object.fromEntries(tiers.map((key, j) => [key, values[j]]));
  const { total, draws } = chances(values);
  for (const draw of draws) for (const supplied of [0, 1]) {
    const result = observe(draw, supplied, x => rarity.rollRarityByWeights(weights, x));
    const id = select.write([...values, supplied, bits(draw)], [bits(total), ...result]);
    if (i === 2 && draw === top) {
      examples[supplied ? 'supplied' : 'generated'] = { id, values, draw, tier: result[0], used: result[1] };
    }
  }
}

let discountChanges = 0;
for (const base of [...Array.from({ length: 20001 }, (_, i) => i),
  100000, 1000000, 10000000, 100000000, 999999995, 1000000000]) {
  for (const skill of [0, 10, 11, 12, 13, 14, 15, 100]) {
    const cost = rarity.calculateCraftingTurnDiscount(base, skill, 10);
    const ideal = Math.floor(base * (5 - Math.min(5, Math.max(0, skill - 10))) / 5);
    const slots = base === 1000000000 ? 0xffffffff : base;
    const rank = tiers.indexOf(rarity.rarityFromBonusSlotCount(slots));
    const id = price.write([base, skill, 10, slots], [cost, rank]);
    if (cost !== ideal) {
      discountChanges++;
      examples.discount ??= { id, base, skill, need: 10, cost, ideal };
    }
  }
}

async function sample(row) {
  const out = await upgrade(row);
  assert.deepEqual(out, project(...row));
  const [k, luck, , , , , , draw] = row;
  const [, , , , cost, , adjusted, status, , sacrifice, , consumed, reported] = out;
  assert.equal(rarity.rollForgeUpgradeSuccess(tiers[k], luck, draw), k < 4 && draw < out[5]);
  codes[status]++;
  const conditions = { freeAttempt: sacrifice && !cost, namedUnspent: reported === 2 && consumed === 0,
    bothConsumed: consumed === 3, ties: k < 4 && draw === adjusted };
  for (const [name, applies] of Object.entries(conditions)) if (applies) {
    counters[name]++;
    examples[name] ??= { id: rows + 1, input: row, output: out };
  }
  const input = [...row.slice(0, 7), bits(draw)];
  const results = [...out];
  results[5] = bits(results[5]);
  results[6] = bits(results[6]);
  rows = forge.write(input, results);
  for (const x of results) checksum += typeof x === 'bigint' ? Number((x >> 32n) ^ (x & 0xffffffffn)) : x;
}

for (let k = 0; k <= 4; k++)
for (const luck of [0, 1, 20, 99, 100, 101, 1_000_000])
for (const skill of [0, 10, 11, 12, 13, 14, 15, 100])
for (const known of [0, 1])
for (const buff of [0, 50, 100, 125, 200, 1000])
for (const protection of [0, 1]) {
  const prefix = [k, luck, skill, 10, known, buff, protection];
  const adjusted = project(...prefix, 0)[6];
  for (const draw of near([adjusted])) await sample([...prefix, draw]);
}

const directed = rows;
while (rows < 200000) {
  await sample([random() % 5, random() % 151, random() % 101, random() % 101,
    random() % 2, [0, 0, 0, 125, 150, 200][random() % 6], random() % 2, unit()]);
}
assert.ok(rows === 200000 && Number.isSafeInteger(checksum));

const probes = {};
const row = [2, 0, 15, 10, 1, 0, 1, 0];
for (const [name, options] of Object.entries({
  advanced: {}, standard: { standard: true }, missing: { missing: true },
  lost: { missing: true, lost: true }, lateFailure: { missing: true, failWrite: true }, reroll: { reroll: true },
})) {
  const r = await invoke(row, options);
  probes[name] = { transactionReturned: r.paid, quoted: r.price, draws: r.draws,
    targetWrite: Boolean(r.write), error: r.error ?? null };
}
assert.equal(probes.lost.error, 'FORGE_SACRIFICE_UNAVAILABLE');
assert.equal(probes.lost.transactionReturned, false);
assert.equal(probes.lateFailure.error, 'fixture write failed');
assert.equal(probes.lateFailure.transactionReturned, true);
assert.equal(probes.lateFailure.targetWrite, false);
assert.equal(probes.lateFailure.quoted, 500);
assert.equal(probes.lost.quoted, 500);
assert.equal(probes.lost.draws, 0);
const interrupted = await invoke([2, 0, 15, 10, 1, 200, 1, 0], { missing: true, failWrite: true });
assert.equal(interrupted.error, 'fixture write failed');
assert.ok(interrupted.paid && interrupted.price === 500 && interrupted.draws === 3);
assert.deepEqual(interrupted.consumed, []);
probes.lateFailureWithBuffs = { quote: interrupted.price, consumed: interrupted.consumed,
  transactionReturned: interrupted.paid, draws: interrupted.draws, error: interrupted.error };
assert.deepEqual([probes.advanced.quoted, probes.standard.quoted, probes.missing.quoted], [0, 0, 500]);
for (let k = 0; k <= 4; k++) {
  const result = await invoke([k, ...row.slice(1)], { reroll: true });
  if (k === 0) {
    assert.equal(result.error, 'MIN_RARITY_REQUIRED');
    assert.ok(!result.paid);
  } else {
    assert.ok(result.paid && result.write && result.response.forge.success);
    assert.equal(result.price, rarity.getForgeRerollCost(tiers[k]));
    assert.equal(result.draws, 2*k);
  }
}

console.log(JSON.stringify({ forge: forge.close(), directed, drop: drop.close(), select: select.close(),
  price: price.close(), checksum, codes, counters, discountChanges, examples, probes }, null, 2));
