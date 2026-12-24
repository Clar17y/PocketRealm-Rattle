// Node 24. As in duels_replay, only the ambush pools travel as binary64 words.
import assert from 'node:assert/strict';
import {replay} from './working-gear.mjs';

const {smoke,mixed,swap,broken,critical,ward,healthy,kits,singles,record,finish} = await replay('duels');
const {mobs,trace} = await import('./frontier-reference.mjs?supplied');
const counts = {hunts:0, trash:0, elite:0, victories:0, defeats:0, draws:0, rounds:0,
  rngDraws:0, physical:0, magic:0, criticals:0, defends:0};
const view = new DataView(new ArrayBuffer(8));
function wire(op, words) {
  if (op === 6) return words;
  return words.map((x,i) => {
    if (i !== 5 && i !== 6) return x;
    view.setFloat64(0,x);
    return view.getBigUint64(0);
  });
}

function fight(gear, stats, ...args) {
  const [vitality,strength,dexterity,intelligence,luck,evasion] = stats;
  const attributes = {vitality,strength,dexterity,intelligence,luck,evasion};
  const [op,,,role] = args;
  assert.ok(vitality >= 5 && stats.reduce((a,b) => a+b) <= 104);
  assert.ok(args[op === 6 ? 6 : 7] >= gear.minimum);
  const {out,log} = trace(...args, gear.mask, attributes, gear.equipment);
  const [outcome,n,used] = out;
  assert.equal(out.length, 13 + 8*n);
  assert.equal(outcome, out[7] === 0 ? 1 : out[4] === 0 ? 2 : 3);
  assert.ok(n >= 1 && n <= 100 && used >= 2 && used <= 2+8*n);
  assert.deepEqual(out.slice(-8,-4), [out[4],out[7],Math.floor(out[5]),Math.floor(out[6])]);
  record([...wire(op,args),gear.mask,...stats], wire(op,out), gear, args[8]);
  counts[op === 6 ? 'hunts' : role ? 'elite' : 'trash']++;
  counts[['','victories','defeats','draws'][outcome]]++;
  counts.rounds += n;
  counts.rngDraws += used;
  for (let i=17; i<out.length-2; i+=8) counts.defends += out[i];
  for (const e of log) {
    if (e.actor === 'combatantA' && e.isCritical && gear.equipment.critDamage) counts.criticals++;
    if (e.actor === 'combatantB' && e.damage) {
      if (e.targetMagicDefence === undefined) counts.physical++;
      else if (e.targetMagicDefence > 0) counts.magic++;
    }
  }
  return {out,log};
}

const fast = [5,0,0,0,0,10];
fight(healthy,[104,0,0,0,0,0],7,106,10,1,652,202,53,100,0xffffffff);
const hit = fight(critical,fast,6,37,0,135,103,53,40,160,22);
assert.deepEqual(hit.out.slice(0,15), [1,9,52,324430362,124,115,53,0,30,26,1,13,0,135,147]);
assert.deepEqual([hit.log[0].attackerHitScore,hit.log[0].critMultiplier], [24,1.75]);
assert.deepEqual(fight(ward,[5,0,0,0,0,99],6,35,10,125,0,0,1,160,0xffffffff).out.slice(0,8),
  [3,100,500,3128633491,97,19,53,120]);
for (const [gear,hp] of [[mixed,122],[swap,123],[broken,122]]) {
  const {out} = fight(gear,fast,7,7,8,1,135,10.25,0.875,40,0);
  assert.deepEqual(out.slice(0,7), [1,10,61,698505787,hp,25.450000000000003,47.224999999999994]);
}
for (const gear of singles) {
  fight(gear,fast,6,37,0,125,103,53,gear.minimum,160,22);
  for (const stamina of [9.999999999999998,10]) {
    const {out} = fight(gear,fast,7,7,8,1,125,stamina,47.849999999999994,40,0);
    assert.equal(out[17], Number(stamina < 10));
  }
}

const builds = [[104,0,0,0,0,0],[5,99,0,0,0,0],[5,0,0,0,0,9],fast,
  [5,0,0,0,0,11],[17,21,12,14,19,20],[5,0,0,0,0,99]];
for (const mob of mobs.keys()) {
  // Sample an interior prefix and both extremes without repeating the old full grid.
  for (const prefix of smoke ? [mob%11] : [0,1+mob%9,10]) {
    const i = 11*mob + prefix;
    const gear = kits[(mob+prefix)%kits.length];
    const stats = builds[i%builds.length];
    const level = Math.max(gear.minimum,[1,8,16,25,40,99,100][(mob+prefix)%7]);
    const hp = 100 + 5*stats[0] + gear.equipment.health;
    const seed = Math.imul(i+1,0x9e3779b1) >>> 0;
    fight(gear,stats,6,mob,prefix,hp,103,0,level,i%3 ? 0 : mob < 11 ? 160 : 448,seed);
    for (const role of smoke ? [mob%2] : [0,1]) {
      fight(gear,stats,7,mob,prefix,role,i%17 ? hp : 1,10.25,0.875,level,seed);
    }
  }
}
finish(counts);
