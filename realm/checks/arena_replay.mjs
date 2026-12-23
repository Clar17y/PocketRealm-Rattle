// Build both transcripts from the pinned game before launching any probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';

const probe = process.argv[2];
if (!probe || (process.argv.length !== 3 && !(process.argv.length === 5 && process.argv[3] === '--game'))) {
  throw Error('usage: node realm/checks/arena_replay.mjs PROBE|--reference-only [--game PATH]');
}
const {groups, inCombatOrder, room, roomTrace} = await import('./arena-reference.mjs');

const requests = [], responses = [];
const sizes = [0,0,0,0,0], variants = new Set(), masks = new Set();
const counts = {cleared:0, defeated:0, partialDefeats:0, survivingAtLimit:0, zeroHpWins:0,
  exhausted:0, defences:0, cascades:0, cascadeHits:0, effectTicks:0, playerHits:0, mobHits:0};
const actions = {};
let rounds = 0, draws = 0;

function replay(hp, stamina, mana, level, seed, slots, mask = 0) {
  const party = inCombatOrder(slots);
  const row = [hp,stamina,mana,level,seed,mask,party.length,...party.flat()].join(' ');
  const {words, rounds:trace} = roomTrace(hp, stamina, mana, level, seed, party, mask);
  const [clear,n,used,,health,energy,magic,killed,xp,playerHits,mobHits] = words;
  const width = 3 + party.length;
  assert.equal(words.length, 11 + n*width, row);
  assert.ok(words.every(x => x === (x >>> 0)) && n >= 1 && n <= 100, row);
  assert.deepEqual(words.slice(-width, -party.length), [health,energy,magic], row);
  assert.ok(clear || !health || n === 100, row);
  assert.equal(clear, Number(killed === (1 << party.length)-1), row);
  assert.equal(clear, Number(xp > 0), row);
  let end = seed;
  for (let i=0; i<used; i++) end = (Math.imul(end, 1664525) + 1013904223) >>> 0;
  assert.equal(end, words[3], row);
  assert.ok(used <= 18*n && playerHits <= 2*n && mobHits <= party.length*n, row);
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
  masks.add(mask);
  sizes[party.length-1]++;
  counts[clear ? 'cleared' : 'defeated']++;
  if (clear && !health) counts.zeroHpWins++;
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

// Keep small independent checkpoints even when running without a probe.
const random = Math.random;
const first = [14,10,0,50,0,[[0,8,2]]];
assert.deepEqual(replay(...first), [
  1,3,12,3167820124,0,20,15,1,14,3,2, 12,13,5,23, 1,16,10,14, 0,20,15,0,
]);
assert.deepEqual(replay(125,103,53,1,1770194807,[[0,10,0]]).slice(0,11),
  [0,100,286,3983025757,8,103,53,0,0,4,78]);
assert.deepEqual(replay(130,10,0,100,0,[[35,8,2],[37,0,1]],15).slice(0,11),
  [1,7,27,4224358465,75,77,36,3,62,5,8]);
assert.deepEqual(replay(125,10,0,20,42,[[17,1,2],[15,0,1],[16,0,1]],15).slice(0,11),
  [0,7,48,2550010010,0,19,36,2,0,7,17]);
assert.deepEqual(replay(125,10,0,20,42,[[71,0,1],[72,0,2]],15).slice(-5),
  [0,19,36,40,132]);

// Extreme hit draws, ties, and partially populated rooms after removals.
const before = word => Math.imul(word - 1013904223, 4276115653) >>> 0;
const ties = [[62,7,2],[60,1,0],[61,8,1],[60,1,0],[59,0,1]];
for (const seed of [before(0),before(0xffffffff),0xffffffff,0]) {
  for (let i=0; i<ties.length; i++) replay(125,10,52,100,seed,ties.slice(i),15);
}

// Every variant fights alone and with others from its actual zone-family.
// Keep the singles alive long enough to exercise both role rotations.
const starts = [[1,0,0,1],[125,9,53,3],[125,10,0,4],[125,106,47,4],
  [85,0,1,50],[125,198,52,99],[125,201,0,100],[125,202,53,100]];
assert.equal(new Set(groups).size, 27);
for (const [mob, group] of groups.entries()) {
  const peers = groups.flatMap((g,i) => g === group ? [i] : []);
  for (let prefix=0; prefix<=10; prefix++) {
    for (let role=0; role<=2; role++) {
      const v = (11*mob + prefix)*3 + role;
      const seed = Math.imul(v+1, 0x9e3779b1) >>> 0;
      const party = [[mob,prefix,role]];
      replay(125,103,53,1,seed,party,v%16);
      for (let j=1; j<=1+v%4; j++) {
        party.push([peers[(mob+j)%peers.length],(prefix+3*j)%11,(role+j)%3]);
      }
      replay(...starts[v%starts.length],~seed >>> 0,party,15-v%16);
    }
  }
}
assert.equal(variants.size, 107*11*3);
assert.equal(masks.size, 16);
assert.equal(requests.length, 25 + 2*107*11*3);
assert.ok(sizes.every(n => n > 0));
for (const name of Object.keys(counts)) assert.ok(counts[name] > 0, 'Missing coverage for ' + name);
for (const action of ['boss_physical_attack','boss_magic_attack','boss_root','boss_wither','boss_enrage',
  'boss_frenzy','boss_weaken','boss_smoke_bomb','mini_boss_execution_strike','mini_boss_arcane_spike',
  'mini_boss_root','mini_boss_wither','mini_boss_weaken','mini_boss_smoke_bomb',
  ...['venom_strike','maul','backstab','crushing_blow','arcane_lance','draining_strike']
    .flatMap(name => ['elite_'+name,'mini_boss_'+name])]) {
  assert.ok(actions[action] > 0, 'Missing action ' + action);
}
assert.equal('OK\t' + room(...first).join('\t'), responses[0]);
assert.equal(Math.random, random);

// Reject malformed native inputs as well as out-of-domain service fixtures.
const rooms = requests.length;
function invalid(args, code) {
  const [hp,stamina,mana,level,seed,party,mask] = args;
  assert.throws(() => room(...args), assert.AssertionError);
  requests.push([hp,stamina,mana,level,seed,mask,party.length,...party.flat()].join(' '));
  responses.push(code === 'word' ? 'ERR\tbad word' : 'ERR\tinvalid ' + code);
}
const valid = [125,103,53,1,0,[[11,0,2]],0];
for (const party of [[], Array(6).fill([11,0,0]), [[11,0]]]) invalid(valid.with(5,party), 'room');
for (const party of [[[107,0,0]],[[11,11,1]],[[11,0,3]],[[11,0,1],[59,0,2]],[[11,0,0],[15,0,1]]]) {
  invalid(valid.with(5,party), 'room occupant');
}
for (const [i,n,code] of [[0,0],[0,126],[1,104,'stamina'],[2,54],[3,0],[3,101],
  [4,-1,'word'],[4,2**32,'word'],[1,9.5,'word'],[6,16,'equipment']]) {
  invalid(valid.with(i,n),code ?? 'combat stats');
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
console.log(JSON.stringify({revision, rooms, rejected:requests.length-rooms, rounds, draws, counts, actions,
  sizes, masks:masks.size, variants:variants.size, input_sha256:sha256(input), output_sha256:sha256(output)}, null, 2));
