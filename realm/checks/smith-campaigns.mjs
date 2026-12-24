// Offline inputs for smith_restart.py. Only the pinned services decide the
// rolls, working stats, wear, repair and price. No native output is read.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture as smith} from './smith-reference.mjs';
import {fixture as outfit} from './outfit-reference.mjs';
import {fixture as upkeep} from './upkeep-reference.mjs';

const {values: {game}} = parseArgs({options: {game: {type: 'string'}}});
const {recipe, batch, roll} = await smith(game);
const {stats, statNames, templates, equip} = await outfit(game);
const {wear, repair, price} = await upkeep(game);

// Check the assumptions behind the hand-written cargo and award projections.
for (const [id, trade, level, cost, xp, inputs] of [
  [59, 'weaponsmithing', 1, 10, 15, [['proc.oakPlank',3]]],
  [74, 'armorsmithing', 1, 10, 15, [['proc.copperIngot',3]]],
  [140, 'jewelcrafting', 1, 10, 15, [['proc.copperIngot',3],['gems.cutRuby',1]]],
  [155, 'leatherworking', 1, 15, 20, [['drop.ratTail',8],['leather.ratLeather',4],['proc.copperIngot',3]]],
  [191, 'tailoring', 5, 20, 25, [['leather.silkCloth',6],['leather.ratLeather',3]]],
]) {
  const r = recipe(id);
  assert.deepEqual([r.skillType, r.requiredLevel, r.turnCost, r.xpReward,
    r.materials.map(m => [m.templateId, m.quantity])], [trade, level, cost, xp, inputs]);
  assert.equal(templates[r.kind-1].id, r.resultTemplateId);
  assert.equal(await equip(r.kind, r.slot, id === 191 ? 5 : 1, 1, 1, 1, 1, 1), 'OK');
}

function working(item) {
  const bonus = statNames.map(k => Math.round((item.bonusStats?.[k] ?? 0) *
    (k.startsWith('crit') ? 100 : 1)));
  return stats(0, 0, [[item.kind, item.rarity, Number(item.maximum > 0), ...bonus]]);
}

const next = seed => (Math.imul(seed, 1664525) + 1013904223) >>> 0;
let mined = 12345;
for (let i = 0; i < 6; i++) mined = next(mined);
const helm = await roll(74, 1, 0, false, mined);
const gloves = await roll(155, 1, 0, false, 152298147);
const ordinary = await roll(59, 1, 0, false, 308453279);
const paid = await roll(59, 1, 0, true, ordinary.seed);
assert.deepEqual([ordinary.rarity, paid.rarity], [1, 2]);

const ring = await roll(140, 1, 0, false, 270189932);
const {luck} = (await working(ring)).totals;
const pair = await batch(59, 10, luck, false, ring.next, 2);
const later = await roll(59, 11, luck, false, pair[1].next);
const baseOnly = await roll(59, 10, recipe(140).resultTemplate.baseStats.luck, false, ring.next);
assert.deepEqual([luck, baseOnly.rarity, ...pair.map(p => p.rarity)], [4, 1, 2, 1]);
assert.deepEqual([...pair, later].map(p => p.maximum), [70, 70, 73]);

const bags = await batch(191, 5, 0, false, 2139709897, 2);
const capacity = [];
for (const bag of bags) capacity.push((await working(bag)).capacity);
assert.deepEqual(capacity, [38, 32]);
const load = await batch(59, 1, 0, false, bags[1].next, 12);

const sword = await roll(59, 1, 0, false, bags[0].seed);
assert.deepEqual(sword.picks, [[1,1],[1,1],[1,1]]);
const {attack} = (await working(sword)).totals;
assert.equal(attack, 7);
const {kind, maximum, rarity} = sword;
const [remaining] = await wear(kind, maximum * 100, maximum, 2, 1, 0);
// site_bench.mice checks the two kills, one incoming hit and common chest.
let roomEnd = sword.next;
for (let i = 0; i < 13; i++) roomEnd = next(roomEnd);
const [spent, draws, current, repaired, destroyed] =
  await repair(kind, remaining, maximum, rarity, next(roomEnd));
assert.deepEqual([draws, destroyed], [1, 0]);
const [gold] = await price(kind, current, repaired, rarity);
assert.ok(gold > 0 && current === repaired * 100);
const replacement = await roll(59, 1, 0, false, next(roomEnd));
console.log(JSON.stringify({revision, helm, gloves, ordinary, paid, ring, pair, later, luck,
  bags, capacity, load, sword, attack, remaining, roomEnd, spent, repaired, gold, replacement}));
