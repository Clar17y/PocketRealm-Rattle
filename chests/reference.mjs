import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { chest, project, ranks, sizes } from './game.mjs';
import { exercise } from './service.mjs';

const tables = grid('ordered/chests/lookup');
const calls = grid('ordered/chests/rewards');
const next = generator(20261222);
const unit = () => ((next() >>> 5) * 67108864 + (next() >>> 6)) / 2 ** 53;
const top = fromBits(bits(1)-1n);
const near = x => [fromBits(bits(x)-1n), x, fromBits(bits(x)+1n)];
const examples = {};
const tiers = [0,0,0,0,0];
const traces = { 123: 0, 124: 0, 1245: 0 };
let lookups = 0, above = 0, legacyAbove = 0;
let rows = 0, checksum = 0, reportedGap = 0, knownHit = 0, knownGrant = 0, fallback = 0;

function once(fn, value) {
  let n = 0;
  const result = fn(() => { n++; return value; });
  assert.equal(n, 1);
  return result;
}

function lookup(sizeId, rooms, draw, recipe) {
  const size = sizes[sizeId];
  const legacy = ranks.indexOf(chest.getChestRarityForEncounterSize(size));
  const upgraded = sizes.indexOf(chest.getUpgradedChestSize(size));
  const a = chest.getChestMaterialRollRangeForEncounterSize(size);
  const oldChance = chest.getChestRecipeChanceForEncounterSize(size);
  const oldRolls = once(rng => chest.rollChestMaterialRolls(size, rng), draw);
  const hit = once(rng => chest.rollEncounterChestRecipeDrop(size, rng), recipe);
  const rank = ranks.indexOf(chest.getChestRarityForRoomCount(rooms));
  const b = chest.getChestMaterialRollRangeForRoomCount(rooms);
  const chance = chest.getChestRecipeChanceForRoomCount(rooms);
  const advanced = chest.getChestAdvancedItemChanceForRoomCount(rooms);
  const rolls = once(rng => chest.rollChestMaterialRollsByRoomCount(rooms, rng), draw);
  tiers[rank]++;
  if (rolls > b.max) above++;
  if (oldRolls > a.max) legacyAbove++;
  assert.equal(rolls > b.max, draw >= 1);
  assert.equal(oldRolls > a.max, draw >= 1);
  lookups = tables.write([sizeId, rooms, bits(draw), bits(recipe)], [legacy, upgraded, a.min, a.max,
    bits(oldChance), oldRolls, Number(hit), rank, b.min, b.max, bits(chance), bits(advanced), rolls]);
}

for (let s = 0; s <= 2; s++) for (const rooms of [0,1,2,3,4,5,9,100,1000000,4294967295]) {
  const thresholds = new Set([-1,-0.1,0,top,1,2]);
  for (const width of [2,3,4,5]) for (let i = 1; i < width; i++) {
    for (const value of near(i/width)) thresholds.add(value);
  }
  for (const draw of thresholds) for (const recipe of near(chest.getChestRecipeChanceForEncounterSize(sizes[s]))) {
    lookup(s, rooms, draw, recipe);
  }
}
const controlled = lookups;
while (lookups < 100000) lookup(next()%3, next()%9, unit(), unit());
assert.equal(tables.close(), 100000);

async function sample(row) {
  const {output, queries} = await exercise(row);
  const [, , , base, reported, extra, , , , passed, unlocked, grant, , trace] = output;
  traces[trace]++;
  if (reported > base + extra) {
    reportedGap++;
    examples.gap ??= {id:rows+1, row, output};
  }
  if (passed && !unlocked && row[6] > 0) {
    knownHit++;
    if (grant === 2) {
      knownGrant++;
      examples.known ??= {id:rows+1, row, output};
    }
  }
  if (row[4] && !row[5]) {
    assert.deepEqual(queries.map(q => q[0]), ['zone','zone',null]);
    fallback++;
  }
  const result = output.map((v,i) => [2,7,8].includes(i) ? bits(v) : v);
  rows = calls.write([...row.slice(0,8), ...row.slice(8).map(bits)], result);
  for (const x of result) checksum += typeof x === 'bigint' ? Number((x>>32n) ^ (x&0xffffffffn)) : x;
  return output;
}

// Select the first unknown entry twice. After the second unlock the same
// winning recipe draw reaches the advanced item path instead.
const chain = [];
let prefix = 0;
for (let i = 0; i < 3; i++) {
  const output = await sample([4,2,1,1,1,0,2,prefix,0.2,0,0,0]);
  chain.push(output);
  prefix += output[10];
}
assert.deepEqual(chain.map(r => r.slice(9)), [[1,1,1,1,123],[1,1,1,2,123],[1,0,2,1,1245]]);

for (const rooms of [0,1,2,3,4,5,7,9,10,21,1000000])
for (const bonus of new Set([0, 1, Math.floor(rooms/2), rooms])) {
  if (bonus > rooms) continue;
  for (const [elites,bosses] of [[0,0],[1,0],[0,1],[2,1],[4,2],[1000,1000]])
  for (const signature of [0,1]) for (const eligible of [0,1])
  for (const [count,known] of [[0,0],[1,0],[1,1],[3,2],[3,3]]) {
    const common = [rooms,bonus,elites,bosses,signature,eligible,count,known];
    const p = project(...common, 0, 0, 0, 0);
    for (const recipe of near(p[7])) for (const advanced of near(p[8])) {
      await sample([...common, rows % 2 ? 0 : top, recipe, advanced, rows%3 ? 0 : top]);
    }
  }
}
for (const known of [0,999,1000]) await sample([4,4,0,0,1,1,1000,known,top,0,0,top]);
const directed = rows;
while (rows < 120000) {
  const rooms = next()%20+1, count = next()%16;
  await sample([rooms,next()%(rooms+1),next()%9,next()%3,next()%2,next()%2,count,next()%(count+1),
    unit(),unit(),unit(),unit()]);
}
assert.equal(calls.close(), 120000);
assert.ok(Number.isSafeInteger(checksum));
console.log(JSON.stringify({lookups, controlled, above, legacyAbove, tiers, rewards:rows, directed, checksum,
  traces, reportedGap, knownHit, knownGrant, fallback, examples, chain}, null, 2));
