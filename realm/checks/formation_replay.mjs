// Node 24. One independent pinned service transcript per combat-ordered room.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, smoke:{type:'boolean'}, 'reference-only':{type:'boolean'},
}});
assert.ok(positionals.length <= 1 && !(positionals.length && values['reference-only']));
const probe = positionals[0] ?? 'bazel-bin/realm/formation/probe/probe';
const {groups, inCombatOrder, room, roomTrace} = await import('./arena-reference.mjs');
const requests = [], expected = [], variants = new Set(), masks = new Set(), actions = new Set();
const sizes = [0,0,0,0,0];
const counts = {clears:0, lethalClears:0, partialLosses:0, limit:0, exhausted:0, defended:0,
  critical:0, cascadeHits:0, dodged:0, venomTicks:0};
let rounds = 0, draws = 0;
const random = Math.random;
const row = (stats,hp,stamina,mana,level,seed,party,mask) =>
  [...stats,hp,stamina,mana,level,seed,mask,party.length,...party.flat()].join(' ');

function replay(stats, hp, stamina, mana, level, seed, slots, mask) {
  const party = inCombatOrder(slots);
  const request = row(stats,hp,stamina,mana,level,seed,party,mask);
  const {words, rounds:trace} = roomTrace(hp,stamina,mana,level,seed,party,mask,stats);
  const [clear,n,used,end,health,energy,magic,killed,xp,playerHits,mobHits] = words;
  const width = party.length + 3;
  assert.equal(words.length, 11 + n*width, request);
  assert.ok(words.every(x => x === (x >>> 0)) && n >= 1 && n <= 100, request);
  assert.deepEqual(words.slice(-width, -party.length), [health,energy,magic], request);
  assert.equal(clear, Number(killed === (1 << party.length)-1), request);
  assert.equal(clear, Number(xp > 0), request);
  assert.ok(clear || !health || n === 100, request);
  assert.ok(used <= 18*n && playerHits <= 2*n && mobHits <= party.length*n, request);
  let cursor = seed;
  for (let i=0; i<used; i++) cursor = (Math.imul(cursor,1664525) + 1013904223) >>> 0;
  assert.equal(cursor, end, request);

  let dead = 0;
  for (const [i, {roundNumber, playerState, mobStates, log}] of trace.entries()) {
    assert.equal(roundNumber, i+1, request);
    assert.ok(playerState.hp <= hp && playerState.maxHp >= hp, request);
    for (const {slot, alive} of mobStates) {
      if (!alive) dead |= 1 << slot;
      else assert.equal(dead & (1 << slot), 0, request);
    }
    const {playerAttacks, defences, mobActions, effectTicks} = log.phases;
    counts.defended += defences.length;
    counts.venomTicks += effectTicks.length;
    for (const attack of playerAttacks) {
      if (attack.entryType === 'exhausted') counts.exhausted++;
      if (attack.crit) counts.critical++;
      if (attack.splashCascade?.some(attempt => attempt.hit)) counts.cascadeHits++;
    }
    for (const {actionId, targets} of mobActions) {
      actions.add(actionId);
      for (const target of targets) {
        assert.equal(target.playerAvoidScore, stats[5] + (mask & 3), request);
        if (target.dodged) counts.dodged++;
      }
    }
  }
  assert.equal(dead, killed, request);
  if (clear) counts.clears++;
  if (clear && !health) counts.lethalClears++;
  if (!clear && killed) counts.partialLosses++;
  if (!clear && health) counts.limit++;
  rounds += n;
  draws += used;
  sizes[party.length-1]++;
  masks.add(mask);
  requests.push(request);
  expected.push('OK\t' + words.join('\t'));
  return words;
}

const starter = [5,0,0,0,0,0], tank = [104,0,0,0,0,0], strong = [5,99,0,0,0,0];
const rats = [[0,0,0],[1,7,0],[2,0,1]];
const baseline = [125,10,0,25,42,rats,15];
assert.deepEqual(replay(starter,...baseline), room(...baseline));
assert.deepEqual(replay([5,0,33,33,33,0],...baseline), room(...baseline));

// Same first exhausted Defend, different avoidance rolls either side of speed 1.
for (const [evasion,n,used,end,hp] of [[9,9,35,3467711431,25],[10,8,31,2041658339,48],[11,8,30,1483681172,51]]) {
  const words = replay([5,0,0,0,0,evasion],130,9,52,50,70,rats,15);
  assert.deepEqual(words.slice(0,5), [1,n,used,end,hp]);
}
assert.deepEqual(replay([5,10,0,0,0,10],14,10,0,50,0,[[0,8,2]],0),
  [1,3,11,3421909937,0,20,15,1,14,3,1, 14,13,5,21, 1,16,10,6, 0,20,15,0]);
assert.deepEqual(replay(strong,130,10,0,1,0,[[4,0,1],[5,7,1]],15),
  [1,3,9,2180890343,127,20,15,3,27,2,2, 129,10,5,0,22, 127,20,10,0,22, 127,20,15,0,0]);
assert.deepEqual(replay([5,12,0,0,0,10],130,10,0,20,42,[[15,0,1],[16,0,1],[17,1,2]],15)
  .slice(0,11), [0,10,60,2501058006,0,23,51,2,0,11,18]);
assert.deepEqual(replay(tank,625,10,0,100,0,[[71,0,1],[73,7,1],[72,0,2]],15)
  .slice(0,11), [1,16,84,1818014148,334,118,53,7,236,16,25]);
assert.deepEqual(replay(tank,620,103,53,1,1770194807,[[0,10,0]],0)
  .slice(0,11), [0,100,286,3983025757,503,103,53,0,0,4,78]);
replay([5,0,0,0,0,99],130,10,0,100,0,[[105,7,2]],15);
replay([25,30,0,0,0,20],225,10,0,100,0,[[35,8,2],[37,0,1]],0);

// Give each setup and special time to fire against a high-HP, low-Melee build.
for (const mob of [0,4,11,15,19,23,71]) {
  for (const role of [1,2]) replay(tank,620,10,0,1,42,[[mob,0,role]],0);
}
for (const vitality of [99,100,101,104]) {
  for (let mask=0; mask<16; mask++) {
    const cap = 100 + 5*vitality + (mask & 2 ? 3 : 0) + (mask & 4 ? 2 : 0);
    replay([vitality,104-vitality,0,0,0,0],cap,202,53,100,0xffffffff,rats,mask);
  }
}

// Every variant is an anchor in a multi-slot room. Smoke samples one per
// template. Peers always belong to the same zone and family as the anchor.
const builds = [strong,[5,0,0,0,0,99],[5,1,0,0,0,9],[10,2,0,0,0,10],[15,20,13,23,13,20],
  [5,40,0,0,0,11],tank,[50,0,0,0,0,40]];
const levels = [1,8,19,50,99,100];
assert.equal(new Set(groups).size, 27);
for (const [mob,group] of groups.entries()) {
  const peers = groups.flatMap((g,i) => g === group ? [i] : []);
  for (let p=0; p<33; p++) {
    if (values.smoke && p !== mob%33) continue;
    const prefix = Math.floor(p/3), role = p%3, v = 33*mob + p;
    const slots = [[mob,prefix,role]];
    variants.add(slots[0].join(','));
    for (let j=1; j<=1+v%4; j++) {
      slots.push([peers[(mob+j)%peers.length],(prefix+3*j)%11,(role+j)%3]);
    }
    const stats = builds[(v+mob)%builds.length];
    const hp = v%17 === 0 ? 1 : 100 + 5*stats[0];
    replay(stats,hp,[0,9,10,103,11][v%5],v%54,levels[(v+mob)%levels.length],
      Math.imul(v+1,0x9e3779b1) >>> 0,slots,Math.floor(v/11)%16);
  }
}
assert.equal(variants.size, 107*(values.smoke ? 1 : 33));
assert.equal(masks.size, 16);
assert.ok(sizes.every(n => n > 0));
for (const [name,n] of Object.entries(counts)) assert.ok(n > 0, 'Missing ' + name);
for (const id of ['boss_physical_attack','boss_magic_attack','boss_enrage','boss_frenzy',
  'mini_boss_execution_strike','mini_boss_arcane_spike',
  ...['root','smoke_bomb','wither','weaken'].flatMap(x => ['boss_'+x,'mini_boss_'+x]),
  ...['venom_strike','maul','backstab','crushing_blow','arcane_lance','draining_strike']
    .flatMap(x => ['elite_'+x,'mini_boss_'+x])]) assert.ok(actions.has(id), id);
assert.equal(Math.random, random);

const rooms = requests.length;
const valid = [starter,125,103,53,1,0,[[0,0,0]],0];
function reject(args, reason) {
  const [stats,...rest] = args;
  assert.throws(() => room(...rest,stats), assert.AssertionError);
  requests.push(row(...args));
  expected.push('ERR\t' + reason);
}
for (const stats of [[4,0,0,0,0,1],[105,0,0,0,0,0],[5,1,0,0,0,99],[5,0,0,0,0xffffffff,0]]) {
  reject(valid.with(0,stats), 'INVALID_STATE');
}
for (const [i,n,reason] of [[1,0],[1,126],[2,104,'invalid stamina'],[3,54],[4,0],[4,101],
  [5,2**32,'bad word'],[7,16,'invalid equipment']]) {
  reject(valid.with(i,n), reason ?? 'invalid combat stats');
}
reject([tank,626,10,0,1,0,rats,15], 'invalid combat stats');
for (const slots of [[],Array(6).fill([0,0,0]),[[0,0]]]) reject(valid.with(6,slots), 'invalid room');
for (const slots of [[[107,0,0]],[[0,11,0]],[[0,0,3]],[[0,0,0],[4,0,1]],[[0,0,0],[35,0,1]]]) {
  reject(valid.with(6,slots), 'invalid room occupant');
}

const input = requests.join('\n') + '\n', output = expected.join('\n') + '\n';
if (!values['reference-only']) {
  const actual = execFileSync(probe, [], {input, encoding:'utf8', env:{},
    timeout:90000, maxBuffer:32*1024**2}).split('\n');
  for (const [i,line] of expected.entries()) {
    assert.equal(actual[i], line, 'Mismatch at row ' + (i+1) + ' [' + requests[i] + ']');
  }
  assert.equal(actual.length, expected.length+1);
  assert.equal(actual.at(-1), '');
}
const hash = text => createHash('sha256').update(text).digest('hex');
console.log(JSON.stringify({revision, smoke:!!values.smoke, compared:!values['reference-only'],
  rooms, rejected:requests.length-rooms, variants:variants.size, masks:masks.size, sizes, rounds, draws, counts,
  actions:actions.size, input_sha256:hash(input), output_sha256:hash(output)}));
