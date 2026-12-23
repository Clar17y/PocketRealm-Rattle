// Node 24. Generate the reference transcript before running the native probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {checkRotations, mobs, trace} from './frontier-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  'reference-only':{type:'boolean'}, smoke:{type:'boolean'},
}});
assert.ok(positionals.length <= 1 && !(positionals.length && values['reference-only']));
const probe = positionals[0] ?? 'bazel-bin/realm/duels/probe/probe';
const starter = {vitality:5, strength:0, dexterity:0, intelligence:0, luck:0, evasion:0};
const words = s => [s.vitality, s.strength, s.dexterity, s.intelligence, s.luck, s.evasion];
const view = new DataView(new ArrayBuffer(8));
function wire(op, row) {
  return row.map((x,i) => {
    if (op !== 7 || (i !== 5 && i !== 6)) return x;
    view.setFloat64(0, x);
    return view.getBigUint64(0);
  });
}

const requests = [], answers = [];
const ids = new Set(), masks = new Set(), prefixes = new Set();
const counts = {hunts:0, trash:0, elite:0, victories:0, defeats:0, draws:0, rounds:0,
  rngDraws:0, physical:0, magic:0, criticals:0, defends:0, invalid:0};
const random = Math.random;
function record(changes, ...args) {
  const s = {...starter, ...changes};
  const [op,mob,prefix,role] = args;
  assert.ok(words(s).every(n => n === (n >>> 0)));
  assert.ok(s.vitality >= 5 && words(s).reduce((a,b) => a+b) <= 104);
  const {out,log} = trace(...args, s);
  const [outcome,rounds,used] = out;
  assert.equal(out.length, 13 + rounds*8);
  assert.equal(outcome, out[7] === 0 ? 1 : out[4] === 0 ? 2 : 3);
  assert.ok(used >= 2 && used <= 2 + 8*rounds);
  requests.push([...wire(op,args), ...words(s)].join(' '));
  answers.push(['OK', ...wire(op,out)].join('\t'));
  ids.add(mob);
  masks.add(args[9]);
  prefixes.add(prefix);
  counts[op === 6 ? 'hunts' : role ? 'elite' : 'trash']++;
  counts[['','victories','defeats','draws'][outcome]]++;
  counts.rounds += rounds;
  counts.rngDraws += used;
  for (let i = 11; i < out.length-2; i += 8) counts.defends += out[i+6];
  for (const e of log) {
    if (e.isCritical) counts.criticals++;
    if (e.actor === 'combatantB' && e.damage) {
      counts[e.targetMagicDefence === undefined ? 'physical' : 'magic']++;
    }
  }
  return {out,log};
}

// Revisit a saved enemy at the speed threshold, then replay the old profile.
const hunt = [6,7,8,125,103,0,24,160,0,15];
const old = record(starter, ...hunt).out;
assert.deepEqual(old, trace(...hunt).out);
for (const evasion of [9,10,11]) {
  const {out,log} = record({evasion}, ...hunt);
  assert.equal(out[10], Number(evasion >= 10));
  assert.equal(log.find(e => e.actor === 'combatantB').defenderAvoidScore, evasion + 3);
}
assert.deepEqual(record({dexterity:31,intelligence:32,luck:36}, ...hunt).out, old);
const strong = record({strength:99}, 6,10,0,125,103,0,100,160,44,15);
assert.equal(strong.log[0].attackerHitScore, 149);
assert.deepEqual(strong.out.slice(11,15), [48,0,125,112]);
const long = record({evasion:99}, 6,35,10,125,0,0,1,160,0xffffffff,0);
assert.deepEqual(long.out.slice(0,5), [3,100,500,3128633491,83]);

// Web Trap affects round four only. Seed 0 distinguishes unchanged evasion
// and seed 21 distinguishes subtracting the excess from equipment dodge.
const web = seed => record({evasion:1}, 7,37,0,1,130,10.25,0.875,40,seed,15);
const previous = web(0);
const attacks = previous.log.filter(e => e.actor === 'combatantB' && e.roll);
assert.deepEqual(attacks.map(e => e.defenderAvoidScore), [4,4,3,4,3,4]);
assert.equal(attacks[2].damage, 3);
assert.equal(web(21).out.at(-1), 0);
const [, , ,seed,hp,stamina,mana] = previous.out;
assert.deepEqual([hp,stamina,mana], [108,19.850000000000005,36.925]);
for (const elite of [0,1]) {
  const {out,log} = record({evasion:1}, 7,7,8,elite,hp,stamina,mana,40,seed,0);
  assert.deepEqual(out.slice(8,10), elite ? [78,63] : [49,45]);
  const crit = log.find(e => e.isCritical);
  assert.deepEqual([crit.round,crit.targetMagicDefence,crit.damage], [2,0,elite ? 9 : 7]);
}
const blind = record({strength:2,evasion:3}, 7,31,0,1,130,10.25,0.875,40,0,15);
assert.deepEqual(blind.log.filter(e => e.actor === 'combatantA' && e.roll)
  .slice(0,3).map(e => e.attackerHitScore), [22,19,19]);
const armoured = record({evasion:9}, 7,37,0,1,130,10.25,0.875,40,0,15);
const crit = armoured.log.find(e => e.isCritical);
assert.deepEqual([crit.rawDamage,crit.targetDefence,crit.damage], [4,3,5]);

for (const vitality of [99,100,101,104]) {
  const maximum = 105 + 5*vitality;
  record({vitality}, 7,106,4,1,maximum,10.25,0.875,40,0,15);
  record({vitality}, 6,10,4,maximum-1,0,53,1,160,44,15);
}
const lethal = record({strength:9}, 7,106,4,1,1,10.5,3.75,1,0,0);
assert.deepEqual(lethal.out.slice(0,7), [2,1,6,2670642822,0,0.5,3.75]);
record({strength:9}, 7,106,4,1,1,-0,-0,1,0,0);
const mixed = {vitality:17,strength:21,dexterity:12,intelligence:14,luck:19,evasion:20};
for (let mask = 0; mask < 16; mask++) {
  for (const energy of [9.999999999999998,10]) {
    const {out} = record(mixed, 7,34,0,1,120,energy,47.849999999999994,40,4,mask);
    assert.equal(out[17], Number(energy < 10));
  }
}

if (!values.smoke) {
  checkRotations();
  const builds = [mixed, {strength:99}, {evasion:99}, {evasion:9}, {evasion:10},
    {evasion:11}, {vitality:104}, {strength:3,evasion:1}];
  for (const mob of mobs.keys()) {
    for (let prefix = 0; prefix <= 10; prefix++) {
      const i = 11*mob + prefix;
      const seed = Math.imul(i+1, 0x9e3779b1) >>> 0;
      const level = [1,8,20,40,67,99,100][i%7];
      const mask = i%16;
      const s = builds[(mob+prefix)%builds.length];
      const hp = 100 + 5*(s.vitality ?? 5);
      record(s, 6,mob,prefix,hp-1,103,0,level,i%3 ? 0 : mob <= 10 ? 160 : 448,seed,mask);
      for (const role of [0,1]) {
        record(s, 7,mob,prefix,role,hp,10.25,0.875,level,seed,mask);
      }
    }
  }
  assert.deepEqual([ids.size,prefixes.size], [107,11]);
}

// Invalid requests go to the native parser and validators only.
const valid = [7,37,0,1,130,10.25,0.875,40,0,15, ...words({...starter,evasion:1})];
function reject(row, reason) {
  requests.push(wire(row[0],row).join(' '));
  answers.push('ERR\t' + reason);
  counts.invalid++;
}
for (const [index,value] of [[10,4],[10,104],[11,99],[12,99],[13,99],[14,99],[15,0xffffffff]]) {
  reject(valid.with(index,value), 'INVALID_STATE');
}
for (const [index,value] of [[1,107],[2,11],[3,2]]) reject(valid.with(index,value), 'invalid encounter');
for (const [index,value] of [[4,0],[4,131],[6,53.01],[6,NaN],[7,0],[7,101]]) {
  reject(valid.with(index,value), 'invalid combat stats');
}
for (const value of [-0.1,Infinity,NaN,142.125]) reject(valid.with(5,value), 'invalid stamina');
reject(valid.with(9,16), 'invalid equipment');
reject([...hunt.with(7,161), ...words(mixed)], 'invalid combat stats');
reject([...hunt.with(1,106).with(7,449), ...words(mixed)], 'invalid combat stats');
reject(valid.slice(0,-1), 'missing fields');
reject([...valid,0], 'extra fields');
reject(valid.with(15,2**32), 'bad word');
assert.deepEqual(record(starter, ...hunt).out, old);
assert.equal(Math.random, random);
assert.equal(masks.size, 16);
for (const [key,value] of Object.entries(counts)) assert.ok(value > 0, 'Missing ' + key);

const input = requests.join('\n') + '\n';
const expected = answers.join('\n') + '\n';
if (!values['reference-only']) {
  const output = execFileSync(probe, [], {
    input, env:{}, encoding:'utf8', timeout:120000, maxBuffer:64*1024**2,
  }).split('\n');
  assert.equal(output.pop(), '', 'missing final LF');
  assert.equal(output.length, answers.length);
  for (const [i,answer] of answers.entries()) {
    assert.equal(output[i], answer, 'row ' + (i+1) + ' [' + requests[i] + ']');
  }
}
const hash = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({revision, compared:!values['reference-only'], smoke:!!values.smoke,
  rows:requests.length, templates:ids.size, masks:masks.size, prefixes:prefixes.size, counts,
  input_sha256:hash(input), output_sha256:hash(expected)}, null, 2));
