// Node 24. Build the original transcript before launching the native probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {revision} from '../../inventory/pinned.mjs';
import {checkRotations, mobs, trace} from './frontier-reference.mjs';

const view = new DataView(new ArrayBuffer(8));
function wire(op, words) {
  return words.map((x,i) => {
    if (op !== 7 || (i !== 5 && i !== 6)) return x;
    view.setFloat64(0, x);
    return view.getBigUint64(0);
  });
}

function compare(probe, requests, answers, input) {
  const lines = execFileSync(probe, [], {
    input, env:{}, encoding:'utf8', timeout:120000, maxBuffer:64*1024**2,
  }).split('\n');
  assert.equal(lines.pop(), '', 'missing final LF');
  assert.equal(lines.length, answers.length, 'wrong row count');
  for (const [i, expected] of answers.entries()) {
    if (expected === lines[i]) continue;
    const want = expected.split('\t'), got = lines[i].split('\t');
    let j = 0;
    while (want[j] === got[j]) j++;
    throw Error(`row ${i+1} [${requests[i]}] column ${j} expected ${want[j]} observed ${got[j]}`);
  }
}

export function replay(probe, focusedOnly = false) {
  const requests = [], answers = [];
  const zones = new Set(), tiers = new Set(), masks = new Set(), ids = new Set();
  const counts = {hunts:0, ambushes:0, bossFixtures:0, elites:0, rounds:0, draws:0, defeats:0,
    victories:0, rngDraws:0, playerHits:0, mobHits:0, playerFirst:0, mobFirst:0, defends:0,
    criticals:0, physicalHits:0, magicHits:0, spells:0, channels:0, heals:0, hpRestored:0,
    buffs:0, debuffs:0, poisonHits:0, drainHits:0, fractionalEnds:0, invalid:0};
  const effects = new Set();
  const random = Math.random;
  function record(...args) {
    const [op, mob] = args;
    const {out, log} = trace(...args);
    const [outcome, rounds, used] = out;
    assert.equal(out.length, 13 + 8*rounds);
    assert.ok(rounds >= 1 && rounds <= 100 && used <= 2 + 8*rounds);
    assert.ok(out.every((x,i) => op === 7 && (i === 5 || i === 6)
      ? Number.isFinite(x) && x >= 0 : x === (x >>> 0)));
    assert.equal(outcome, out[7] === 0 ? 1 : out[4] === 0 ? 2 : 3);
    if (outcome === 3) assert.equal(rounds, 100);
    requests.push(wire(op, args).join(' '));
    answers.push(['OK', ...wire(op, out)].join('\t'));
    ids.add(mob);
    masks.add(args[9]);
    if (mobs[mob].isBoss) counts.bossFixtures++;
    else {
      zones.add(mobs[mob].zoneId);
      tiers.add(mobs[mob].explorationTier);
    }
    counts[op === 6 ? 'hunts' : 'ambushes']++;
    if (op === 7 && args[3]) counts.elites++;
    counts[['','victories','defeats','draws'][outcome]]++;
    counts[out[10] ? 'playerFirst' : 'mobFirst']++;
    counts.rounds += rounds;
    counts.rngDraws += used;
    counts.playerHits += out.at(-2);
    counts.mobHits += out.at(-1);
    if (!Number.isInteger(out[5]) || !Number.isInteger(out[6])) counts.fractionalEnds++;
    for (let i = 11; i < out.length-2; i += 8) {
      counts.defends += out[i+6];
      counts.spells += out[i+7];
    }
    for (const e of log) {
      if (e.isCritical) counts.criticals++;
      if (e.actor !== 'combatantB') continue;
      if (e.interactionResult === 'A channeling bonus') counts.channels++;
      if (e.damage) {
        counts[e.targetMagicDefence === undefined ? 'physicalHits' : 'magicHits']++;
        if (/poison|venom/.test(e.combatantBAction)) counts.poisonHits++;
        if (/life_drain|drain_life/.test(e.combatantBAction)) {
          counts.drainHits++;
          assert.equal(e.healAmount, undefined);
        }
      }
      if (e.healAmount) {
        counts.heals++;
        counts.hpRestored += e.healAmount;
      }
      for (const effect of e.effectsApplied ?? []) {
        counts[effect.modifier > 0 ? 'buffs' : 'debuffs']++;
        effects.add(effect.target + '.' + effect.stat);
      }
    }
    return out;
  }

  // Explicit outcomes at the boundary between the two implementations.
  const first = record(6, 1,10,125,0,0,1,100,0,0);
  const long = record(6, 35,10,125,0,0,1,160,0xffffffff,0);
  assert.deepEqual(long.slice(0,5), [3,100,587,210339260,10]);
  record(6, 106,4,125,202,53,100,448,1782,15);
  record(7, 106,4,1,1,10.5,3.75,1,0,0);
  record(7, 106,4,1,1,-0,-0,1,0,0);
  for (const [mob,seed] of [[14,45],[26,0],[25,1],[25,44],[34,4],[41,2],[57,4],[82,44],
    [106,0],[106,44],[79,0],[37,0],[73,1],[81,0],[98,44],[102,0],[18,0],[62,44],[90,0]]) {
    record(7, mob,0,1,130,10.25,0.875,40,seed,15);
  }
  // Carry exact post-fight pools and cursor through a change of active gear.
  const previous = record(7, 41,0,1,130,10.25,0.875,40,2,15);
  assert.deepEqual(previous.slice(0,7), [1,7,53,6465645,99,17.050000000000004,31.775]);
  record(7, 31,8,0,previous[4],previous[5],previous[6],40,previous[3],0);
  for (let mask = 0; mask < 16; mask++) {
    for (const stamina of [9.999999999999998,10]) {
      record(7, 34,0,0,125,stamina,47.849999999999994,40,4,mask);
    }
    record(7, 25,7,1,125,201.99999999999997,52.99999999999999,100,44,mask);
  }

  if (!focusedOnly) {
    checkRotations();
    for (const [mob,m] of mobs.entries()) {
      for (let prefix = 0; prefix <= 10; prefix++) {
        const id = 11*mob + prefix;
        const seed = Math.imul(id+1, 0x9e3779b1) >>> 0;
        const mask = id % 16;
        const level = [8,18,40,67,99,100][id % 6];
        record(6, mob,prefix,125,id%3 === 0 ? 0 : 103,0,level,id%17 === 0 ? 1 : 0,seed,mask);
        for (const role of [0,1]) {
          record(7, mob,prefix,role,125,10.25,0.875,level,seed,mask);
        }
      }
      // Paired masks at fixed HP and initiative make changes to armour, dodge
      // and channeling damage visible even in otherwise short fights.
      for (let mask = 0; mask < 16; mask++) {
        record(7, mob,0,1,125,10.25,0.875,Math.max(8,m.level),mob%2 ? 0 : 44,mask);
      }
    }
    assert.deepEqual([ids.size,zones.size,tiers.size], [107,9,4]);
  }
  assert.deepEqual(record(6, 1,10,125,0,0,1,100,0,0), first);
  assert.equal(Math.random, random);
  assert.equal(masks.size, 16);

  // Reject hostile requests without terminating the stream or rounding the
  // out-of-range input into a valid value. No original fight is run for these.
  function reject(args, message) {
    counts.invalid++;
    requests.push(wire(args[0], args).join(' '));
    answers.push('ERR\t' + message);
  }
  const valid = [7,106,4,1,130,10.25,0.875,40,44,15];
  for (const [i,value] of [[1,107],[1,0xffffffff],[2,11],[3,2]]) {
    reject(valid.with(i,value), 'invalid encounter');
  }
  reject(valid.with(9,16), 'invalid equipment');
  for (const [i,value] of [[4,0],[4,131],[6,53.125],[6,NaN],[7,0],[7,101]]) {
    reject(valid.with(i,value), 'invalid combat stats');
  }
  for (const stamina of [-0.25,NaN,Infinity,142.125]) reject(valid.with(5,stamina), 'invalid stamina');
  reject([6,10,0,125,0,0,1,161,0,0], 'invalid combat stats');
  reject([6,106,0,125,0,0,1,449,0,0], 'invalid combat stats');
  reject([6,4294967296,0,125,0,0,1,0,0,0], 'bad word');
  record(...valid);
  for (const [key,n] of Object.entries(counts)) assert.ok(n > 0, 'Missing ' + key);
  assert.deepEqual([...effects].sort(), ['combatantA.accuracy','combatantA.attack',
    'combatantA.defence','combatantA.evasion','combatantB.attack','combatantB.defence','combatantB.evasion']);

  const input = requests.join('\n') + '\n';
  const output = answers.join('\n') + '\n';
  if (probe !== '--reference-only') compare(probe, requests, answers, input);
  const sha256 = s => createHash('sha256').update(s).digest('hex');
  return {revision, focusedOnly, compared:probe !== '--reference-only', rows:requests.length,
    templates:ids.size, zones:zones.size, tiers:tiers.size, masks:masks.size, counts,
    effects:[...effects].sort(), input_sha256:sha256(input), output_sha256:sha256(output)};
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  if (process.argv.length !== 3) throw Error('usage: node realm/checks/frontier_replay.mjs PROBE|--reference-only');
  console.log(JSON.stringify(replay(process.argv[2]), null, 2));
}
