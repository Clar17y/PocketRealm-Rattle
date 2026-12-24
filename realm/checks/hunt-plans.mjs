// Node 24. Read the frozen HTTP cases from tactics_restart.py --reference-only.
// No native game, live database or generated Rattle data participates.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {reference} from './tactics-reference.mjs';

// harvest-reference takes its Git directory from argv[3].
assert.equal(process.argv[2], '--game');
const game = process.argv[3];
assert.ok(game && process.argv.length === 4);
const cases = JSON.parse(readFileSync(0, 'utf8'));
const {hunt, kit, mobs, actions} = await reference(game);
const {drops} = await import('./harvest-reference.mjs');
const files = {
  shared,
  types:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  xp:['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  flee:['packages/game-engine/src/hp/fleeMechanics.ts',
    'a6e57a5c2747d895b7cbcf62bdb92e25d390935ed4023d8930ec0baf6a8bf312'],
};
const exportsFrom = key => 'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';';
const source = pinned(game, files, {
  '@pocketrealm/shared':stub(exportsFrom('shared') + exportsFrom('types') +
    'export const SkillType = undefined, SkillXpResult = undefined;'),
  './gameConstants':'shared',
});
const {applyXpGain, calculateCharacterXpGain} = await import(source.urls.xp);
const {calculateFleeResult} = await import(source.urls.flee);
source.close();

const skills = ['melee', 'ranged', 'magic'];
const next = seed => (Math.imul(seed, 1664525) + 1013904223) >>> 0;
let rounds = 0;
for (const [name, c] of Object.entries(cases)) {
  const [hp, stamina, mana] = c.pools;
  const rotation = c.slots.map(s => [s.normal,s.condition,s.resource,s.threshold,s.then,s.effect || '-']);
  let seed = next(c.seed);
  assert.ok(seed / 2**32 < 100/156, name + ' normal prefix');
  if (c.enemy) {
    seed = next(seed);
    assert.ok(seed / 2**32 <= .3, name + ' returning opponent');
  }
  const r = await hunt({gear:await kit(c.gear), profile:c.profile, levels:c.levels,
    mob:c.mob, prefix:0, enemy:c.enemy, seed, rotation, reset:c.reset, hp, stamina, mana, stock:c.stock});
  assert.deepEqual(r.request.split('\t').slice(30,34).map(Number), c.masks, name);
  assert.deepEqual(r.words.slice(16,19), c.cost, name);
  assert.deepEqual(r.shares, c.raw, name);
  // The amount depends on the window and category alone. Level transitions
  // and lifetime balances are tested against the HTTP campaign separately.
  const paid = r.shares.map((xp,i) => applyXpGain(0, 1, c.windows[i], xp, skills[i]).xpAfterEfficiency);
  assert.deepEqual(paid, c.paid, name);
  assert.equal(paid.reduce((sum,xp) => sum + calculateCharacterXpGain(xp), 0), c.character, name);
  assert.deepEqual(r.consumed, c.consumed, name);
  assert.deepEqual([r.outcome,r.rounds.length], [c.outcome,c.count], name);
  for (const [number,expected] of Object.entries(c.rows)) {
    const row = r.rounds[number-1];
    assert.deepEqual([row.action,row.player,row.mob,...row.end], expected, name + ' round ' + number);
    assert.equal(row.executed, 1);
    const {name:label, cost:{stamina, mana}} = actions[row.action];
    const cost = stamina ? stamina + ' stamina' : mana ? mana + ' mana' : 'Free';
    assert.equal(label + ' · ' + cost, c.labels[row.action]);
  }
  let after = r.words[3], loot = [];
  if (r.outcome === 1) [after,...loot] = await drops(c.mob, after);
  if (r.outcome === 2) {
    after = next(after);
    assert.deepEqual(calculateFleeResult({evasionLevel:0,mobLevel:mobs[c.mob].level,
      maxHp:125,currentGold:119}, after / 2**32),
    {outcome:'knockout',remainingHp:0,goldLost:35,recoveryCost:125});
  }
  assert.deepEqual([after,...loot], [c.after,...c.loot], name);
  rounds += r.rounds.length;
}
assert.ok(rounds);
console.log(JSON.stringify({revision, cases:Object.keys(cases), rounds}));
