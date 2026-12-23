// Build the entire transcript from the pinned game before starting the probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {database, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
// Load temporary module hooks serially. The kit fixture uses its own database.
const {fight, fightTrace, ambushFight, ambushTrace} = await import('./wild-reference.mjs');
const {room} = await import('./room-reference.mjs');
const {kit} = await import('./kit-reference.mjs');
const source = pinned(fileURLToPath(new URL('../../game/', import.meta.url)), {
  shared,
  durability: ['apps/api/src/services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
}, {
  '@pocketrealm/shared':'shared', '@pocketrealm/database':database,
  './equipmentService':stub('export function invalidateEquipmentCache() { throw Error("Unexpected write"); }'),
});
const {countCombatHits} = await import(source.urls.durability);
source.close();

// kit(1) calls getEquipmentStats on the seeded items and checks all other
// bonuses are zero. Bits from low to high are gloves, belt, boots and mace.
const sets = [];
for (let mask = 0; mask < 16; mask++) {
  const [attack, armor, health, dodge] = await kit(1, mask);
  sets.push({attack, armor, health, dodge, rangedPower:0, magicPower:0, accuracy:0,
    magicDefence:0, critChance:0, critDamage:0, weaponRequiredSkill:mask & 8 ? 'melee' : null});
}

const uint = x => x === (x >>> 0);
function gear(mask, hp, stamina, mana, level, seed) {
  assert.ok(uint(mask) && mask < sets.length);
  assert.ok(uint(level) && level >= (mask & 8 ? 8 : 1) && level <= 100);
  assert.ok(uint(hp) && hp >= 1 && hp <= 125 + sets[mask].health);
  assert.ok(Number.isFinite(stamina) && stamina >= 0 && stamina <= 100 + 3*Math.floor((level+2)/3));
  assert.ok(Number.isFinite(mana) && mana >= 0 && mana <= 53);
  assert.ok(uint(seed));
  return sets[mask];
}

function withHits({out, log}) {
  // Preserve zero damage, evasion and effect entries for the service filter.
  const {playerHitsLanded, mobHitsLanded} = countCombatHits(log);
  out.push(playerHitsLanded, mobHitsLanded);
  return out;
}

// Public transforms use ordinary JS pools. Only the wire format uses bits.
export function armedFight(mob, prefix, hp, stamina, mana, level, enemy, seed, mask) {
  assert.ok(uint(mob) && mob < 11 && uint(prefix) && prefix < 11);
  assert.ok(uint(stamina) && uint(mana) && uint(enemy) && enemy <= 100);
  const equipment = gear(mask, hp, stamina, mana, level, seed);
  return withHits(fightTrace(mob, prefix, hp, stamina, mana, level, enemy, seed, equipment));
}

export function armedAmbush(mob, prefix, elite, hp, stamina, mana, level, seed, mask) {
  assert.ok(uint(mob) && mob < 11 && uint(prefix) && prefix < 11 && uint(elite) && elite <= 1);
  const equipment = gear(mask, hp, stamina, mana, level, seed);
  return withHits(ambushTrace(mob, prefix, elite, hp, stamina, mana, level, seed, equipment));
}

export function armedRoom(hp, stamina, mana, level, seed, party, mask) {
  return room(hp, stamina, mana, level, seed, party, gear(mask, hp, stamina, mana, level, seed));
}

const view = new DataView(new ArrayBuffer(8));
function poolBits(words) {
  // Both the opcode 7 request and the response (excluding OK) use 5 and 6.
  return words.map((value, i) => {
    if (i !== 5 && i !== 6) return value;
    view.setFloat64(0, value);
    return view.getBigUint64(0);
  });
}

function compare(requests, expected, output) {
  const lines = output.split('\n');
  function mismatch(i, field, want, got) {
    const show = value => value === undefined ? '<missing>' : JSON.stringify(value);
    throw Error(`row ${i+1} [${requests[i] ?? 'no input'}] field ${field} expected ${show(want)} observed ${show(got)}`);
  }
  for (const [i, line] of expected.entries()) {
    if (lines[i] === line) continue;
    const want = line.split('\t'), got = lines[i]?.split('\t') ?? [];
    let j = 0;
    while (want[j] === got[j]) j++;
    // Field zero is the first unsigned word after OK.
    mismatch(i, j ? j-1 : 'status', want[j], got[j]);
  }
  if (lines.length === expected.length) mismatch(expected.length-1, 'end', 'LF', 'EOF');
  if (lines.length !== expected.length+1 || lines.at(-1) !== '') {
    mismatch(expected.length, 'status', 'EOF', lines[expected.length]);
  }
}

// The same full-durability campaigns run through HTTP in gear_restart.py.
// Keep their expected wear tied to the pinned hit filters and repair units.
async function checkCampaignWear() {
  const trail = await import('./trail-reference.mjs');
  const [end, , ...events] = trail.tape(5400, 0, 0, 100, 24);
  assert.deepEqual(events.filter(Boolean), [1]);
  assert.equal(events.indexOf(1), 86);
  const opponent = trail.ambush(5400, 1, end);
  assert.deepEqual(opponent, [0, 0, 1, 134593156]); // unprefixed elite
  const ambush = armedAmbush(0, 0, 1, 130, 202, 53, 100, opponent[3], 15);
  const room = armedRoom(130, 202, 53, 100, 9, [[1,0,0],[1,0,0]], 15);
  for (const [hits, enhanced, armor, weapon] of [
    [ambush.slice(-2), 1, 5995, 8995],
    [room.slice(9, 11), 0, 5997, 8994],
  ]) {
    const [given, taken] = hits;
    assert.equal((await kit(4, 6000, 60, taken, enhanced))[0], armor);
    assert.equal((await kit(4, 9000, 90, given, enhanced))[0], weapon);
  }
}

function replay(probe) {
  const requests = [], expected = [];
  const counts = {hunts:0, ambushes:0, rooms:0, rounds:0, rngDraws:0, playerHits:0, mobHits:0,
    draws:0, defends:0, spells:0, manaRegen:0, partialDefeats:0, armorChanges:0, dodgeChanges:0};
  const sizes = [0,0,0,0,0];
  const random = Math.random;

  function record(input, words) {
    const [op] = input;
    const row = (op === 7 ? poolBits(input) : input).join(' ');
    const [outcome, rounds, used] = words;
    assert.ok(uint(rounds) && rounds >= 1 && rounds <= 100, row);
    assert.ok(words.every((x,i) => op === 7 && (i === 5 || i === 6)
      ? Number.isFinite(x) && x >= 0 : uint(x)), row);
    counts.rounds += rounds;
    counts.rngDraws += used;
    if (op === 8) {
      const size = input[6];
      assert.equal(words.length, 11 + rounds*(3+size), row);
      assert.equal(outcome, Number(words[7] === (1 << size)-1), row);
      if (!outcome && words[7]) counts.partialDefeats++;
      counts.rooms++;
      sizes[size-1]++;
      counts.playerHits += words[9];
      counts.mobHits += words[10];
    } else {
      assert.equal(words.length, 13 + (op === 6 ? rounds*8 : 0), row);
      assert.ok(outcome >= 1 && outcome <= 3, row);
      if (outcome === 3) counts.draws++;
      counts.playerHits += words.at(-2);
      counts.mobHits += words.at(-1);
      if (op === 6) {
        counts.hunts++;
        for (let i = 11; i < words.length-2; i += 8) {
          counts.defends += words[i+6];
          counts.spells += words[i+7];
        }
      } else {
        counts.ambushes++;
        if (words[6] > input[6]) counts.manaRegen++;
        words = poolBits(words);
      }
    }
    requests.push(row);
    expected.push(['OK', ...words].join('\t'));
    return outcome;
  }

  function hunt(...args) {
    return record([6, ...args], armedFight(...args));
  }
  function ambush(...args) {
    return record([7, ...args], armedAmbush(...args));
  }
  function raid(hp, stamina, mana, level, seed, party, mask) {
    return record([8, hp, stamina, mana, level, seed, party.length, ...party.flat(), mask],
      armedRoom(hp, stamina, mana, level, seed, party, mask));
  }

  // Pair masks at fixed HP and seed to isolate the boots' physical defense
  // and the belt's dodge. Also test each mask at its own full health cap.
  // These are combat inputs, including synthetic role and prefix rotations,
  // independent of the map generator and exploration tier unlocks.
  const starts = [
    // HP (null = cap), stamina, mana, Melee without a mace.
    [null,0,0,1], [1,10,52,8], [null,202,53,100], [18,199,0,99],
    [30,9,47,8], [125,0,0,8], [45,10,1,7], [null,106,52,4],
    [60,9,53,3], [15,103,50,8],
  ];
  for (let mob = 0; mob < 11; mob++) {
    const base = mob - mob%4, familySize = Math.min(4, 11-base);
    for (let prefix = 0; prefix < 11; prefix++) {
      const id = 11*mob + prefix;
      const seed = Math.imul(id+1, 0x9e3779b1) >>> 0;
      const [start, stamina, mana, melee] = starts[id % starts.length];
      const parties = [0,1].map(role =>
        Array.from({length:1 + (mob+id+role)%5}, (_, j) =>
          [base + (mob-base+j)%familySize, (prefix+3*j)%11, (role+j)%2]));
      const results = [];
      for (const [mask, equipment] of sets.entries()) {
        const level = mask & 8 ? Math.max(8, melee) : melee;
        const hp = start ?? 125 + equipment.health;
        const outcomes = [hunt(mob, prefix, hp, stamina, mana, level, id%13 === 0 ? 1 : 0, seed, mask)];
        for (const [role, party] of parties.entries()) {
          outcomes.push(ambush(mob, prefix, role, hp, stamina, mana, level, seed, mask));
          outcomes.push(raid(hp, stamina, mana, level, seed, party, mask));
        }
        results.push(outcomes);
        if (start !== null) {
          for (const [i, outcome] of outcomes.entries()) {
            if ((mask & 4) && outcome !== results[mask-4][i]) counts.armorChanges++;
            if ((mask & 2) && outcome !== results[mask-2][i]) counts.dodgeChanges++;
          }
        }
      }
    }
  }

  // Matched Light Attack cost boundaries, fractional regen, promoted spells
  // and tied raid targets. Preserve fractional mana through the first turn.
  for (const [mask, equipment] of sets.entries()) {
    const hp = 125 + equipment.health;
    for (const stamina of [9,10]) {
      hunt(7,8,hp,stamina,47,8,0,0xffffffff,mask);
      ambush(7,7,1,hp,stamina === 9 ? 9.999999999999998 : 10,47.849999999999994,8,0,mask);
      raid(hp,stamina,0,8,42,[[3,4,1],[1,0,0],[1,0,0],[2,8,1]],mask);
    }
    ambush(1,0,0,hp,201.99999999999997,52.99999999999999,100,1782,mask);
  }

  // Synthetic persisted 100-HP spectral mouse from wild_fights. Repeat
  // long and short fights, fractional pools and a raid across gear changes.
  const long = [1,10,125,0,0,1,100,0], short = [0,0,125,202,53,100,1,44];
  const fractional = [7,7,1,125,10.25,0.875,8,42];
  const spectral = [125,103,53,1,1770194807,[[0,10,0]]];
  const first = expected.length;
  for (const mask of [0,2,4,6,0]) {
    hunt(...long,mask);
    hunt(...short,15);
    ambush(...fractional,mask);
    raid(...spectral,mask);
  }
  assert.deepEqual(expected.slice(-4), expected.slice(first, first+4));
  assert.deepEqual(armedFight(...long,0).slice(0,-2), fight(...long));
  assert.deepEqual(armedAmbush(...fractional,0).slice(0,-2), ambushFight(...fractional));
  assert.deepEqual(armedRoom(...spectral,0), room(...spectral));
  assert.throws(() => armedFight(...short,16), assert.AssertionError);
  assert.throws(() => armedAmbush(...fractional.with(6,7),8), assert.AssertionError);
  assert.throws(() => armedRoom(...spectral.with(0,128),4), assert.AssertionError);
  assert.equal(Math.random, random);
  assert.ok(sizes.every(n => n > 0));
  for (const [name, count] of Object.entries(counts)) assert.ok(count > 0, 'Missing coverage for ' + name);

  const input = requests.join('\n') + '\n';
  const output = expected.join('\n') + '\n';
  if (probe !== '--reference-only') {
    compare(requests, expected, execFileSync(probe, [], {
      input, env:{}, timeout:60000, maxBuffer:64*1024**2, encoding:'utf8',
    }));
  }
  const sha256 = text => createHash('sha256').update(text).digest('hex');
  console.log(JSON.stringify({revision, rows:requests.length, counts, sizes,
    input_sha256:sha256(input), output_sha256:sha256(output)}, null, 2));
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  if (process.argv.length !== 3) throw Error('usage: node realm/checks/armed_replay.mjs PROBE|--reference-only');
  await checkCampaignWear();
  replay(process.argv[2]);
}
