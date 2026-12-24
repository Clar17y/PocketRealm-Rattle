// Node 24. Freeze the original service results before opening a private game.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, source_sha256} from './forge-reference.mjs';
import {fixture as outfit} from './outfit-reference.mjs';
import {fixture as upkeep} from './upkeep-reference.mjs';

const {values: {game}} = parseArgs({options: {game: {type: 'string'}}});
const {apply, roll, gear} = await fixture(game);
const {stats, statNames} = await outfit(game);
const {repair, price, wear} = await upkeep(game);
const next = seed => (Math.imul(seed, 1664525) + 1013904223) >>> 0;
async function working({kind, rarity, bonusStats}) {
  const bonus = statNames.map(k => Math.round((bonusStats?.[k] ?? 0) *
    (k.startsWith('crit') ? 100 : 1)));
  const active = Number(gear.get(kind).template.maxDurability > 0);
  return stats(0, 0, [[kind, rarity, active, ...bonus]]);
}

// Track operation inputs as well as results. The Python projection checks
// the starting word, charge, cursor distance and revision at each boundary.
async function order(input, status, cost, options = {}) {
  const result = await apply(input, {...options, turns: cost});
  assert.deepEqual([result.status, result.cost, result.consumed], [status, cost, 0]);
  if (cost) {
    const short = await apply(input, {...options, turns: cost - 1});
    assert.equal(short.error, 'FIXTURE_SHORT');
  }
  return result;
}
const reroll = (piece, seed, cost) => order({...piece, seed, reroll: true, skill: 1}, 4, cost);

// Six gathers, the same three ingots and helm as smith_restart.miner.
let mined = 12345;
for (let i = 0; i < 6; i++) mined = next(mined);
const helm = await roll(74, 1, 0, false, mined);
assert.deepEqual([helm.kind, helm.rarity], [55, 1]);
const named = await order({...helm, seed: helm.next, skill: 1}, 1, 100, {otherKind: 136});

// Supplied, separately rolled crafts. Preserve the original uncommon pick
// through an upgrade. Two kills then one repair precede the first reroll.
const sword = await roll(59, 1, 0, false, 560215269);
const rare = await roll(59, 1, 0, false, 3204309093);
assert.deepEqual([sword.rarity, rare.rarity], [2, 3]);
const blade = await order({...sword, seed: 90553031, skill: 1}, 1, 250);
assert.deepEqual(blade.picks, [[1, 1], [1, 1]]);
const {attack} = (await working(blade)).totals;
const {kind, maximum} = sword;
const [remaining] = await wear(kind, maximum * 100, maximum, 2, 1, 0);
let roomEnd = blade.next;
for (let i = 0; i < 13; i++) roomEnd = next(roomEnd);
const [spent, draws, current, repaired, destroyed] =
  await repair(kind, remaining, maximum, blade.rarity, next(roomEnd));
assert.deepEqual([draws, destroyed, current], [1, 0, repaired * 100]);
const first = await reroll(blade, next(roomEnd), 150);
const second = await reroll(first, first.next, 150);
assert.notEqual(second.code, blade.code);
const [gold] = await price(kind, current, repaired, second.rarity);
assert.ok(gold > 0);

// A skill surplus of five on a known recipe. At four the same order costs 20.
const pack = await roll(191, 10, 0, false, 1);
assert.deepEqual([pack.rarity, pack.maximum], [1, 0]);
const free = await order({...pack, seed: 0, skill: 10}, 1, 0);
const partial = await order({...pack, seed: 0, skill: 9}, 1, 20);
assert.equal(partial.code, free.code);
const {capacity} = await working(free);

// The gloves' advanced recipe is unknown even though the skill is high.
// At 60.45%, either missing the spent point or losing the ring changes fate.
const ring = await roll(140, 1, 0, false, 270189932);
const {luck} = (await working(ring)).totals;
assert.equal(luck, 4);
const gloves = {kind: 1, rarity: 1, skill: 10, seed: 4106820799};
const lucky = await order({...gloves, luck: luck + 1}, 1, 100, {equipmentLuck: luck});
const broken = await order({...gloves, luck: 1}, 3, 100);
assert.equal((await apply({...gloves, luck})).status, 3);

// Full-rarity drops have no original bonuses. Only the reroll fills all four.
const epic = await order({kind: 20, rarity: 4, seed: 1408515922, skill: 1}, 1, 1000);
const legendary = await reroll({kind: 20, rarity: 5}, epic.next, 600);
assert.deepEqual(legendary.picks, [[11, 19], [8, 1], [10, 4], [11, 17]]);
const replaced = await reroll(epic, legendary.next, 600);
const maximumDrop = gear.get(20).template.maxDurability;

const common = {kind: 1, rarity: 1, skill: 1};
const high = await order({...common, seed: 310}, 1, 100);
const low = await order({...common, seed: high.next}, 1, 100);
const failure = await order({...low, seed: low.next, skill: 1}, 3, 250);
const same = await reroll({kind: 1, rarity: 2}, 5, 75);
const again = await reroll(same, same.next, 75);
assert.equal(again.code, same.code);

const refusals = {};
for (const [name, input, options] of [
  ['target', {}, {equipped: 'target'}], ['sacrifice', {}, {equipped: 'sacrifice'}],
  ['same', {}, {same: true}], ['type', {}, {otherKind: 4}],
  ['rarity', {}, {otherRarity: 2}], ['template', {rarity: 2, reroll: true}, {otherKind: 2}],
  ['maximum', {rarity: 5}, {}], ['minimum', {reroll: true}, {}],
  ['missing', {}, {sacrifice: {ownerId: 'other'}}], ['recovering', {}, {recovering: true}],
]) {
  const {error} = await apply({...common, ...input}, {...options, turns: 0});
  assert.ok(error && error !== 'FIXTURE_SHORT', name);
  refusals[name] = error;
}
console.log(JSON.stringify({revision, source_sha256, helm, named, sword, rare, blade,
  attack, remaining, roomEnd, spent, repaired, first, second, gold, pack, free, partial,
  capacity, ring, lucky, broken, maximumDrop, epic, legendary, replaced, high, low,
  failure, same, again, refusals}));
