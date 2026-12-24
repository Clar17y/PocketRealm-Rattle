// Freeze the complete original-service transcript before starting the probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {compare} from './produce_replay.mjs';
import {fixture, stats} from './smith-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const stream = (rows, key) => Buffer.from(rows.map(row => row[key]).join('\n') + '\n');

// Choose an initial seed whose first LCG word is exactly w. The service
// always draws from the generator, including at strict chance boundaries.
function seedFor(w) {
  const seed = Math.imul(w - 1013904223, 4276115653) >>> 0;
  assert.equal((Math.imul(seed, 1664525) + 1013904223) >>> 0, w);
  return seed;
}

export async function corpus(game) {
  const {recipes, batch, roll} = await fixture(game);
  const rows = [], observations = createHash('sha256');
  const counts = {common: 0, uncommon: 0, rare: 0, epic: 0};
  const slots = {}, picked = new Set(), fractional = new Set();
  let discarded = 0, repeats = 0, repeatedFractions = 0, nonRounded = 0;
  let championChanges = 0, adjacent = 0, belowInteger = 0, boundaries = 0;
  let boss = 0, hybrid = 0, maxPoints = 0;
  for (const r of recipes) {
    const {id, requiredLevel: required, resultTemplate: t} = r;
    slots[t.slot] = (slots[t.slot] ?? 0) + 1;
    if (t.id.startsWith('bossGear.')) boss++;
    if (t.itemType === 'weapon' && r.pool.filter(s => stats.indexOf(s) < 3).length > 1) hybrid++;
    const covered = new Set();
    function record(level, luck, champion, item) {
      const {kind, rarity, maximum, next, draws, code, picks, seed, initial, bonusStats} = item;
      const input = [id, level, luck, champion, seed].join('\t');
      const expected = ['OK', kind, rarity, maximum, next, draws, code, ...picks.flat()].join('\t');
      rows.push({input, expected});
      observations.update(JSON.stringify([initial, bonusStats]) + '\n');
      counts[initial.rarity]++;
      if (initial.isCrit) discarded++;
      const seen = new Set();
      for (const [key, points] of picks.slice(0, rarity - 1)) {
        const stat = stats[key - 1];
        covered.add(stat);
        picked.add(stat);
        if (key === 10 || key === 11) fractional.add(key + '.' + points);
        else maxPoints = Math.max(maxPoints, points);
        if (seen.has(key)) {
          repeats++;
          if (key === 10 || key === 11) repeatedFractions++;
        }
        seen.add(key);
      }
      for (const key of ['critChance', 'critDamage']) {
        const value = bonusStats?.[key] ?? 0;
        if (Math.round(value * 100) / 100 !== value) nonRounded++;
      }
    }
    async function single(level, luck, champion, seed) {
      const item = await roll(id, level, luck, champion, seed);
      record(level, luck, champion, item);
      return item;
    }

    // Bracket each original chance to within one generator step, before and
    // after Champion, with nonzero skill delta and luck, and at the cap.
    for (const [level, luck] of [[required, 0], [required + 9, 17], [required, 1_000_000]]) {
      for (const champion of [0, 1]) {
        const {initial} = await single(level, luck, champion, champion ? 0xffffffff : 0);
        const chances = [initial.critChance, initial.rareCraftChance, initial.epicCraftChance];
        for (const [i, chance] of chances.entries()) {
          const word = Math.ceil(chance * 2 ** 32);
          const hit = await single(level, luck, champion, seedFor(word - 1));
          const miss = await single(level, luck, champion, seedFor(word));
          assert.deepEqual([hit.rarity, miss.rarity], [i + 2, i + 1]);
          if (!champion && luck < 1_000_000) {
            const paid = await single(level, luck, 1, miss.seed);
            assert.equal(paid.rarity, hit.rarity);
            championChanges++;
          }
        }
      }
    }

    // Every reachable ten-level boundary, including floors just below the
    // corresponding exact integer. The integer expression only counts these.
    for (let level = required + 10; level <= 100; level += 10) {
      const seed = seedFor((id * 7919 + level) * 97);
      await single(level - 1, 17, 0, seed);
      const {maximum} = await single(level, 17, 0, seed);
      boundaries++;
      if (maximum < Math.floor(t.maxDurability * (100 + (level - required) / 2) / 100)) belowInteger++;
    }
    // Vary later draws independently of the rarity cutoffs. Exercise all
    // eligible stats on every item, including both Wraith Bow attack types.
    for (let i = 0; i < 16; i++) {
      const epic = await single(required, 0, i % 2, seedFor(i * 123457 + id));
      assert.equal(epic.rarity, 4);
    }
    assert.deepEqual(covered, new Set(r.pool), t.id);

    // One real quantity loop per recipe. Send each item with its own start
    // cursor, so even a discarded pick affects the next comparison.
    const group = await batch(id, 100, 1_000_000, 1, seedFor(id * 8123), 8);
    for (const [i, item] of group.entries()) {
      if (i) {
        assert.equal(item.seed, group[i - 1].next);
        adjacent++;
      }
      record(100, 1_000_000, 1, item);
    }
  }
  assert.equal(new Set(rows.map(row => row.input)).size, rows.length);
  assert.deepEqual(picked, new Set(stats));
  assert.deepEqual([Object.keys(slots).length, boss, hybrid, adjacent], [12, 4, 1, 137 * 7]);
  assert.deepEqual([fractional.size, maxPoints, belowInteger], [14, 12, 26]);
  assert.ok(repeatedFractions && nonRounded);
  const summary = {recipes: recipes.length, slots, boss, hybrid, counts, discarded, repeats,
    repeatedFractions, nonRounded, fractionalAmounts: fractional.size, maxPoints,
    championChanges, adjacent, boundaries, belowInteger,
    recipes_sha256: hash(JSON.stringify(recipes)), observations_sha256: observations.digest('hex')};
  return {rows, summary};
}

async function replay() {
  const {values, positionals} = parseArgs({allowPositionals: true,
    options: {game: {type: 'string'}, 'reference-only': {type: 'boolean'}}});
  const referenceOnly = values['reference-only'] ?? false;
  if (positionals.length !== (referenceOnly ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/smith_replay.mjs BINARY|--reference-only [--game PATH]');
  }
  const {rows, summary} = await corpus(values.game);
  const input = stream(rows, 'input'), expected = stream(rows, 'expected');
  const input_sha256 = hash(input), output_sha256 = hash(expected);
  // Bind the stable seed projection, discarded results and full-precision
  // totals as well as both wire streams (including their final LF).
  assert.equal(summary.recipes_sha256, 'ce1f5b56052eb3e7492aad9d74d3171fe39e0f0b77d216e0e7c496a4627e5e96');
  assert.equal(summary.observations_sha256, '372df682454cb6e6f242e3763bdfd1b512d5bc0f44cea85d4441a7cad624b55d');
  assert.equal(input_sha256, 'ac5d30fe13d6d7a98937b1241d6d4085538f00f3b80cc757d33529d4c27f27af');
  assert.equal(output_sha256, '0a63d8dc340bfff9f630ee19b49458354c3b2f1c0ecc754b4436feff6e487bb5');
  if (!referenceOnly) {
    const actual = execFileSync(positionals[0], [], {input, env: {}, timeout: 90000, maxBuffer: 8 * 1024 ** 2});
    compare(rows, actual);
  }
  console.log(JSON.stringify({revision, referenceOnly, rows: rows.length, ...summary,
    input_sha256, output_sha256, modeled: 'Synthetic admitted orders, levels, luck and entitlement. No transaction.'}));
}

if (import.meta.main) await replay();
