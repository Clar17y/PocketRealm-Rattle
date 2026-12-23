// Build both transcripts from the pinned game before launching any probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {room, roomTrace} from './room-reference.mjs';

const probe = process.argv[2];
if (process.argv.length !== 3) throw Error('usage: node realm/checks/room_replay.mjs PROBE|--reference-only');

const requests = [], responses = [];
const sizes = [0,0,0,0,0], variants = new Set();
const counts = {cleared:0, defeated:0, partialDefeats:0, survivingAtLimit:0, secondStarts:0,
  exhausted:0, defences:0, cascades:0, cascadeHits:0, effectTicks:0, playerHits:0, mobHits:0};
const actions = {};
let rounds = 0, draws = 0;

function replay(hp, stamina, mana, level, seed, party) {
  const row = [1,hp,stamina,mana,level,seed,party.length,...party.flat()].join(' ');
  const {words, rounds:trace} = roomTrace(hp, stamina, mana, level, seed, party);
  const [clear,n,used,,health,energy,magic,killed,xp,playerHits,mobHits] = words;
  const width = 3 + party.length;
  assert.equal(words.length, 11 + n*width, row);
  assert.ok(words.every(x => x === (x >>> 0)) && n >= 1 && n <= 100, row);
  assert.deepEqual(words.slice(-width, -party.length), [health,energy,magic], row);
  assert.ok(clear || !health || n === 100, row);
  assert.equal(clear, Number(killed === (1 << party.length)-1), row);
  assert.equal(clear, Number(xp > 0), row);
  let dead = 0;
  for (const [i, {roundNumber, log}] of trace.entries()) {
    assert.equal(roundNumber, i+1, row);
    const offset = 11 + i*width;
    assert.ok(words[offset] <= hp && words[offset+1] <= 100 + 3*Math.floor((level+2)/3)
      && words[offset+2] <= 53, row);
    for (let slot=0; slot<party.length; slot++) {
      if (!words[offset+3+slot]) dead |= 1 << slot;
      else assert.equal(dead & (1 << slot), 0, row);
    }
    const {playerAttacks, defences, mobActions, effectTicks} = log.phases;
    for (const entry of playerAttacks) {
      if (entry.entryType === 'exhausted') counts.exhausted++;
      if (entry.splashCascade?.length) {
        counts.cascades++;
        if (entry.splashCascade.some(attempt => attempt.hit)) counts.cascadeHits++;
      }
    }
    for (const {actionId} of mobActions) actions[actionId] = (actions[actionId] ?? 0) + 1;
    counts.defences += defences.length;
    counts.effectTicks += effectTicks.length;
  }
  assert.equal(killed, dead, row);
  for (const triple of party) variants.add(triple.join(','));
  sizes[party.length-1]++;
  counts[clear ? 'cleared' : 'defeated']++;
  if (!clear && killed) counts.partialDefeats++;
  if (!clear && health && n === 100) counts.survivingAtLimit++;
  counts.playerHits += playerHits;
  counts.mobHits += mobHits;
  rounds += n;
  draws += used;
  requests.push(row);
  responses.push('OK\t' + words.join('\t'));
  return words;
}

// Every template/prefix/role leads two rooms of each size, including the
// named templates in both roles. Cross Light Attack's cost and skill caps.
const starts = [
  [125,103,53,1,0], [125,202,53,100,0xffffffff],
  [1,0,0,1,1], [125,10,52,100,1782],
  [125,9,0,3,0x7fffffff], [44,106,47,4,0x80000000],
  [85,0,1,50,42], [125,198,52,99,52],
  [125,10,53,1,44], [24,201,0,100,253],
];
for (let mob=0; mob<11; mob++) {
  const base = mob - mob%4, size = Math.min(4, 11-base);
  for (let prefix=0; prefix<11; prefix++) {
    for (const role of [0,1]) {
      const variant = 2*(11*mob + prefix) + role;
      for (const [i, start] of starts.entries()) {
        const party = [[mob,prefix,role]];
        for (let j=1; j<=Math.floor(i/2); j++) {
          party.push([base + (mob-base+j+i)%size, (prefix+3*j+i)%11, (role+j)%2]);
        }
        const [hp,stamina,mana,level,seed] = start;
        const varied = Math.imul(variant*starts.length+i+1, 0x9e3779b1) >>> 0;
        replay(hp,stamina,mana,level,variant === 0 ? seed : varied,party);
      }
    }
  }
}

// Exact low/high first hit rolls, including misses that cascade in slot
// order. Removing leading occupants models the input after decay, with
// fresh local slot numbers. Keep tied mice and non-leading weakest targets.
const before = word => Math.imul(word - 1013904223, 4276115653) >>> 0;
for (const party of [
  [[3,4,1],[1,0,0],[0,0,0],[1,0,0],[2,8,1]],
  [[7,0,1],[4,1,0],[5,7,1],[6,5,0]],
  [[10,7,1],[8,0,0],[9,10,1],[10,0,1]],
]) {
  for (const seed of [before(0), before(0xffffffff), 0xffffffff, 42]) {
    for (const slots of [party, [...party].reverse(), party.slice(1), party.slice(2)]) {
      replay(125,10,0,20,seed,slots);
    }
  }
}

// Low-hit streams targeting a surviving round-limit loss against a spectral rat.
for (const seed of [1770194807,4104166196]) replay(125,103,53,1,seed,[[0,10,0]]);

// Carry only the numeric pools and next draw across a room boundary.
for (const seed of [0,42,1782,0xffffffff]) {
  for (const stamina of [0,9,10,201,202]) {
    const [clear,,,next,hp,energy,mana] = replay(125,stamina,0,100,seed,[[1,0,0],[0,1,0],[1,2,0]]);
    assert.equal(clear, 1);
    replay(hp,energy,mana,100,next,[[3,4,1],[2,7,1],[0,0,0]]);
    counts.secondStarts++;
  }
}

// A later replay through the public API must not inherit effects or RNG state.
const random = Math.random;
assert.equal('OK\t' + room(...starts[0], [[0,0,0]]).join('\t'), responses[0]);
assert.equal(Math.random, random);
for (const invalid of [[], [[0,0,0],[4,0,1]], [[11,0,0]], [[0,11,0]], [[0,0,2]],
  [[0,0]], Array(6).fill([0,0,0])]) {
  assert.throws(() => room(...starts[0], invalid), assert.AssertionError);
}
for (const [i, value] of [[0,0],[0,126],[1,104],[2,54],[3,0],[3,101],[4,-1],[4,2**32],[1,9.5]]) {
  assert.throws(() => room(...starts[0].with(i, value), [[0,0,0]]), assert.AssertionError);
}
assert.equal(variants.size, 11*11*2);
assert.ok(sizes.every(n => n > 0));
for (const name of ['cleared','partialDefeats','survivingAtLimit','exhausted','defences','cascadeHits','effectTicks']) {
  assert.ok(counts[name] > 0, 'Missing coverage for ' + name);
}

// Numeric fields are zero-based after OK. Compare the actual text too, so
// leading zeros, extra words, CRLF, missing rows and missing LF all fail.
function compare(output) {
  const lines = output.split('\n');
  for (const [i, expected] of responses.entries()) {
    if (lines[i] === expected) continue;
    const want = expected.split('\t'), got = lines[i]?.split('\t') ?? [];
    let j = 0;
    while (want[j] === got[j]) j++;
    return mismatch(i, j ? j-1 : 'status', want[j], got[j]);
  }
  if (lines.length === responses.length) return mismatch(responses.length-1, 'end', 'LF', 'EOF');
  if (lines.length !== responses.length+1 || lines.at(-1) !== '') {
    return mismatch(responses.length, 'status', 'EOF', lines[responses.length]);
  }
}

function mismatch(i, field, expected, actual) {
  const show = value => value === undefined ? '<missing>' : JSON.stringify(value.slice(0,100));
  return `row ${i+1} field ${field} input [${requests[i] ?? 'no input'}] expected ${show(expected)} actual ${show(actual)}`;
}

const input = requests.join('\n') + '\n';
const output = responses.join('\n') + '\n';
const sha256 = text => createHash('sha256').update(text).digest('hex');
if (probe !== '--reference-only') {
  const failure = compare(execFileSync(probe, [], {
    input, env:{}, encoding:'utf8', timeout:60000, maxBuffer:32*1024**2,
  }));
  if (failure) {
    console.error(failure);
    process.exit(1);
  }
}
console.log(JSON.stringify({revision, rooms:requests.length, rounds, draws, counts, actions,
  sizes, variants:variants.size, input_sha256:sha256(input), output_sha256:sha256(output)}, null, 2));
