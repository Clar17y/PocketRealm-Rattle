// Freeze the original-service transcript before starting the native probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {compare} from './produce_replay.mjs';
import {fixture, source_sha256} from './forge-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const stream = (rows, key) => Buffer.from(rows.map(row => row[key]).join('\n') + '\n');
export function bits(value) {
  const bytes = Buffer.alloc(8);
  bytes.writeDoubleLE(value);
  return bytes.readBigUInt64LE();
}

export function seedFor(word) {
  const seed = Math.imul(word - 1013904223, 4276115653) >>> 0;
  assert.equal((Math.imul(seed, 1664525) + 1013904223) >>> 0, word);
  return seed;
}

// These checks exercise the original admission order outside the numerical
// probe. Only the fixture supplies the bank refusal and delete count.
async function admission(apply) {
  const refusals = [
    [{recovering: true, facility: 0}, 'IS_RECOVERING'],
    [{facility: 0, equipped: 'target'}, 'NO_CRAFTING_FACILITY'],
    [{target: {ownerId: 'other', quantity: 2}}, 'NOT_FOUND'],
    [{target: {template: {itemType: 'resource'}, quantity: 2}}, 'INVALID_ITEM_TYPE'],
    [{target: {quantity: 2}, equipped: 'target'}, 'INVALID_STACK'],
    [{equipped: 'target', same: true}, 'ITEM_EQUIPPED'],
    [{same: true}, 'FORGE_INVALID_SACRIFICE'],
    [{sacrifice: {ownerId: 'other', quantity: 2}}, 'NOT_FOUND'],
    [{sacrifice: {quantity: 2}, equipped: 'sacrifice'}, 'INVALID_STACK'],
    [{equipped: 'sacrifice', otherRarity: 3}, 'ITEM_EQUIPPED'],
    [{otherRarity: 3}, 'FORGE_INVALID_SACRIFICE'],
    [{otherKind: 1}, 'FORGE_INVALID_SACRIFICE'],
    [{lost: true}, 'FORGE_SACRIFICE_UNAVAILABLE'],
  ];
  for (const reroll of [false, true]) {
    const input = {kind: 37, rarity: 2, reroll, seed: 1};
    for (const [options, error] of refusals) assert.equal((await apply(input, options)).error, error);
    const {cost} = await apply(input);
    assert.equal((await apply(input, {turns: cost})).cost, cost);
    assert.equal((await apply(input, {turns: cost - 1})).error, 'FIXTURE_SHORT');
    const different = await apply(input, {otherKind: 38});
    if (reroll) assert.equal(different.error, 'FORGE_INVALID_SACRIFICE');
    else assert.equal(different.cost, cost);
  }
  return 2 * (refusals.length + 3);
}

// With shields, only the cases of each kind and only for Vex's two shields.
export async function corpus(game, shields = false) {
  const {gear: all, roll, apply, matches, decode} = await fixture(game, shields);
  const gear = shields ? new Map([137,138].map(kind => [kind, all.get(kind)])) : all;
  const rows = [], observations = createHash('sha256');
  const counts = {upgrade: 0, protected: 0, destroyed: 0, reroll: 0, refused: 0, match: 0};
  let free = 0, exact = 0, nonRounded = 0, pairs = 0, threePick = 0, high = 0;
  function record(result) {
    const {wire, error, cost, chance, status, rarity, code, next, draws, consumed, reported, picks, bonusStats} = result;
    const input = wire.join('\t');
    if (error) {
      assert.equal(error, wire[0] ? 'MIN_RARITY_REQUIRED' : 'MAX_RARITY');
      assert.equal(wire[2], wire[0] ? 1 : 5);
      counts.refused++;
      rows.push({input, expected: 'ERR\t' + error});
      return;
    }
    counts[['', 'upgrade', 'protected', 'destroyed', 'reroll'][status]]++;
    if (!cost) free++;
    if (code >= 2 ** 31) high++;
    for (const stat of ['critChance','critDamage']) {
      const value = bonusStats?.[stat] ?? 0;
      if (Math.round(value * 100) / 100 !== value) nonRounded++;
    }
    observations.update(JSON.stringify(bonusStats) + '\n');
    const padded = picks.flat();
    while (padded.length < 8) padded.push(0);
    const expected = ['OK', cost, bits(chance), status, rarity, code, next, draws, consumed, reported,
      ...padded].join('\t');
    rows.push({input, expected});
  }
  async function send(input, options) {
    const result = await apply(input, options);
    record(result);
    return result;
  }

  const slots = new Set();
  for (const [kind, piece] of gear) {
    const {template, recipe} = piece;
    slots.add(template.slot);
    for (const reroll of [0, 1]) {
      for (let rarity = 1; rarity <= 5; rarity++) {
        // Include unrolled non-common drops and feed the resulting sparse
        // upgraded codes back as prior gear, even for durability-free packs.
        const seed = reroll ? (0xffffffff - kind * rarity) : seedFor(kind * 1009 + rarity);
        const item = await send({kind, rarity, reroll, seed});
        if (rarity === (reroll ? 1 : 5)) {
          assert.ok(item.error);
        } else if (reroll) {
          assert.equal(item.status, 4);
        } else {
          assert.equal(item.status, 1);
          assert.equal(item.picks.length, 1);
          const fresh = await send({...item, reroll: true, seed: item.next});
          assert.equal(fresh.picks.length, rarity);
        }
      }
      const sameType = [...all.values()].find(t =>
        t.kind !== kind && t.template.itemType === template.itemType).kind;
      const otherType = template.itemType === 'weapon' ? 1 : 37;
      for (const [other, tier, valid] of [[kind,3,true], [sameType,3,!reroll], [otherType,3,false], [kind,4,false]]) {
        const args = [reroll, kind, 3, other, tier];
        const match = await matches(...args);
        assert.equal(match, valid);
        rows.push({input: ['MATCH', ...args].join('\t'), expected: 'OK\t' + Number(match)});
        counts.match++;
      }
    }

    if (recipe) {
      // Actual PR19 service rolls, including its discarded first pick.
      const craft = seed => roll(recipe.id, recipe.requiredLevel, 0, false, seed);
      const epic = await craft(seedFor(10000 + kind));
      assert.equal(epic.rarity, 4);
      assert.deepEqual(decode(kind, 4, epic.code), epic.picks);
      const item = {kind, rarity: 4, code: epic.code};
      const upgraded = await send({...item, seed: seedFor(kind)});
      assert.deepEqual(upgraded.picks.slice(0, 3), epic.picks);
      assert.equal(upgraded.picks.length, 4);
      const kept = await send({...item, seed: seedFor(0xffffffff), protection: true});
      assert.equal(kept.code, epic.code);
      assert.deepEqual(kept.bonusStats, epic.bonusStats);
      threePick++;
      if (kind === 37) {
        await send({...item, reroll: true, seed: epic.next});
        await send({...upgraded, seed: upgraded.next});
        const {initial} = epic;
        for (const [i, chance] of [initial.critChance, initial.rareCraftChance, initial.epicCraftChance].entries()) {
          const prior = await craft(seedFor(Math.ceil(chance * 2 ** 32)));
          assert.equal(prior.rarity, i + 1);
          assert.deepEqual(decode(kind, i + 1, prior.code), prior.picks.slice(0, i));
          const next = await send({...prior, seed: seedFor(44)});
          assert.deepEqual(next.picks.slice(0, i), prior.picks.slice(0, i));
        }
      }
    }

    // Retain just the legendary rolls contributing new pairs for this kind.
    // Coverage is measured from replayed service picks, never inferred from
    // the number of trials or from the probe's own decoder.
    const missing = new Set(piece.pairs.slice(1).map(String));
    pairs += missing.size;
    let seed = kind;
    for (let n = 0; missing.size && n < 1024; n++) {
      const result = await apply({kind, rarity: 5, seed, reroll: true});
      const size = missing.size;
      for (const p of result.picks) missing.delete(String(p));
      if (size !== missing.size) record(result);
      seed = result.next;
    }
    assert.equal(missing.size, 0, template.id + ' ' + [...missing]);
  }
  if (shields) {
    for (const kind of gear.keys()) for (const protection of [false,true]) {
      const item = await send({kind, rarity: 3, protection, seed: seedFor(0xffffffff)});
      assert.equal(item.status, protection ? 2 : 3);
    }
    assert.equal(new Set(rows.map(r => r.input)).size, rows.length);
    return {rows, summary: {kinds: gear.size, pairs, counts, high, source_sha256}};
  }
  assert.deepEqual([gear.size, slots.size, threePick], [141,12,137]);

  // Keep the same draws across discount, luck, doubling and protection
  // variants. Bracket the actual route chance by adjacent generator words.
  for (let rarity = 1; rarity <= 4; rarity++) {
    for (const kind of [4, 44]) {
      const need = gear.get(kind).recipe.requiredLevel;
      for (const known of kind === 4 ? [false,true] : [true]) {
        for (let delta = -1; delta <= 6; delta++) {
          const skill = need + delta;
          const zero = known && delta >= 5;
          const result = await send({kind, rarity, skill, known, seed: 0}, zero ? {turns: 0} : {});
          assert.equal(result.cost === 0, zero);
        }
      }
    }
    for (const luck of [0,1,75,99,100,101,1000000]) {
      for (const buff of [0,200]) {
        const input = {kind: 136, rarity, luck, buff};
        const {chance} = await apply(input);
        const word = Math.ceil(chance * 2 ** 32);
        const words = new Set([word - 1, 0x40000000, 0xffffffff]);
        if (word < 2 ** 32) words.add(word);
        for (const w of words) {
          if (w / 2 ** 32 === chance) exact++;
          for (const protection of [false,true]) {
            const result = await send({...input, protection, seed: seedFor(w)}, {equipmentLuck: Math.min(1, luck)});
            assert.equal(result.chance, chance);
            assert.equal(result.status, w / 2 ** 32 < chance ? 1 : protection ? 2 : 3);
          }
        }
      }
    }
  }
  assert.ok(exact > 0);

  // Keep both the cursor and the item continuous. Include four straight
  // upgrades and a drop with fewer prior picks than its tier permits.
  for (const [kind, rarity, word, steps] of [
    [37, 1, 0, [1,4,4,1]], [143, 1, 573, [1,1,1,1]], [41, 3, 12, [1,1,4]],
  ]) {
    let item = {kind, rarity, next: seedFor(word)};
    for (const status of steps) {
      item = await send({...item, seed: item.next, reroll: status === 4});
      assert.equal(item.status, status);
    }
  }
  for (const [key, seed, word] of [[7,30,0], [10,4579,2100], [11,629,500]]) {
    const input = {kind: 1, rarity: 5, reroll: true, seed};
    const rolled = await send(input);
    assert.deepEqual(rolled.picks.map(p => p[0]), [key,key,key,key]);
    const replaced = await send({...input, code: rolled.code, known: true, skill: 100,
      luck: 100, buff: 200, protection: true});
    assert.deepEqual(replaced.picks, rolled.picks);
    assert.deepEqual([replaced.cost, replaced.consumed, replaced.reported], [rolled.cost,0,0]);
    const prior = await send({...input, rarity: 4});
    for (const protection of [false,true]) {
      const fail = await send({...prior, seed: seedFor(0xfffffffe), buff: 200, protection});
      assert.equal(fail.code, protection ? prior.code : 0);
    }
    const added = await send({...prior, seed: seedFor(word)});
    assert.deepEqual(added.picks.slice(0, 3), prior.picks);
    assert.equal(added.picks[3][0], key);
  }
  assert.ok(nonRounded && high && free);
  assert.equal(new Set(rows.map(r => r.input)).size, rows.length);
  const summary = {kinds: gear.size, slots: slots.size, pairs, threePick, counts, exact, free,
    nonRounded, high, admissionChecks: await admission(apply), source_sha256,
    gear_sha256: hash(JSON.stringify([...gear.values()])), observations_sha256: observations.digest('hex')};
  return {rows, summary};
}

// Also used by the later comparisons with Vex's goods.
export async function replay(name, corpus, modeled, frozen) {
  const {values, positionals} = parseArgs({allowPositionals: true,
    options: {game: {type: 'string'}, 'reference-only': {type: 'boolean'}}});
  const referenceOnly = values['reference-only'] ?? false;
  if (positionals.length !== (referenceOnly ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/' + name + '.mjs BINARY|--reference-only [--game PATH]');
  }
  const {rows, summary} = await corpus(values.game);
  const input = stream(rows, 'input'), expected = stream(rows, 'expected');
  const input_sha256 = hash(input), output_sha256 = hash(expected);
  // Pin the catalogue, full-precision service totals, and both byte streams
  // (including the last newline) before running a candidate.
  for (const [key, value] of Object.entries(frozen)) {
    assert.equal({...summary, input_sha256, output_sha256}[key], value, key);
  }
  if (!referenceOnly) {
    const actual = execFileSync(positionals[0], [], {input, env: {}, timeout: 90000, maxBuffer: 8 * 1024 ** 2});
    compare(rows, actual);
    // A comparison that accepts a wrong or missing byte proves nothing.
    const wrong = Buffer.from(actual);
    wrong[wrong.length - 2] ^= 1;
    for (const bad of [wrong, actual.subarray(0, -1)]) assert.throws(() => compare(rows, bad), /Probe mismatch/);
  }
  console.log(JSON.stringify({revision, referenceOnly, rows: rows.length, ...summary, input_sha256,
    output_sha256, modeled}));
}

export const MODELED = 'Synthetic items, luck, skill, buffs, bank and transaction. Local LCG and codes. No HTTP, DB, tax or locks.';

if (import.meta.main) await replay('forge_replay', corpus, MODELED, {
  gear_sha256: '50dda2edef64d720ac01927a0141a553d39673033a7591b7d0265f22156aa6fb',
  observations_sha256: 'ca5673dabbc7dbf29ab6ea4634db1357baa3730a3a265dae31b56a5fad4d4be4',
  input_sha256: 'fec616b3630c191e31972ff4feb7da205d06ca3d20cc68ed8e5d4a3b4b25c5bd',
  output_sha256: 'c3f5fd122cbbf48eaa3d66bfad3e12afa39d63e7a43cef54c959f38a87701796',
});
