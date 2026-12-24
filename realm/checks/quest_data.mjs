// Node 24. Compare the hand-coded catalogue with the archived TypeScript object.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision, shared} from '../../inventory/pinned.mjs';

const {values} = parseArgs({options: {game: {type: 'string'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {urls, close} = pinned(game, {shared}, {});
const {QUEST_TEMPLATE_DEFINITIONS: defs, QUEST_CONSTANTS: rules, PVP_CONSTANTS: pvp} =
  await import(urls.shared).finally(close);

assert.deepEqual([rules.DAILY_COUNT, rules.MIN_DAILY_CATEGORIES, rules.REROLLS_PER_DAY,
  rules.DAILY_BONUS_BASE, rules.DAILY_BONUS_PER_LEVEL, pvp.MIN_CHARACTER_LEVEL], [3, 2, 1, 5, 0.5, 10]);
const catalogue = readFileSync(new URL('../quests/src/data.rt', import.meta.url), 'utf8');
const labels = [...catalogue.matchAll(/^\s*(\d+) => \((".*")\),$/gm)];
const terms = [...catalogue.matchAll(/^\s*(\d+) => \((\([\d, ()]+\))\),$/gm)];
assert.equal(defs.length, 15);
assert.equal(labels.length, defs.length);
assert.equal(terms.length, defs.length);
const progress = ['kill_count', 'kill_prefix', 'exploration_turns', 'chest_open', 'zone_travel',
  'gather_actions', 'craft_items', 'pvp_wins', 'pvp_damage', 'casino_wagers', 'casino_bets',
  'kill_count', 'gather_actions', 'exploration_turns', 'craft_rare'];
const unlock = {1: 'has_prefix_kills', 4: 'multi_zone', 7: 'pvp_unlocked', 8: 'pvp_unlocked',
  9: 'casino_accessible', 10: 'casino_accessible'};
for (const [i, d] of defs.entries()) {
  assert.equal(Number(labels[i][1]), i);
  assert.equal(Number(terms[i][1]), i);
  assert.deepEqual(JSON.parse('[' + labels[i][2] + ']'), [d.key, d.name, d.description, d.category]);
  const triples = terms[i][2].replaceAll('(', '[').replaceAll(')', ']');
  assert.deepEqual(JSON.parse('[' + triples + ']'),
    ['low', 'mid', 'high'].map(b => [d.targets[b], ...d.rewards[b]]), d.key);
  assert.equal(d.cadence, i < 11 ? 'daily' : 'weekly');
  assert.equal(d.progressType, progress[i]);
  assert.equal(d.filter, i === 1 ? 'prefix' : undefined);
  assert.equal(d.unlockCondition, unlock[i]);
}
console.log(revision, '15 templates, 45 target/reward brackets and quest constants match');
