// Node 24. The encounter service builds a RaidParticipant without per-action scaling.
import assert from 'node:assert/strict';
import {styles, contributions, tank, profiles, unarmed} from './styles-gear.mjs';

const {setup,cases,kit,kits,bare,sampleLevels,smoke,record,finish} = await styles('formation');
const {groups,inCombatOrder,buildParticipantForEncounterSite,roomTrace} =
  await import('./arena-reference.mjs?styles');
const counts = {foes:groups.length,weapons:cases.length,melee:0,ranged:0,magic:0,broken:0,unarmed:0,clears:0,lethalClears:0,
  partialLosses:0,limit:0,rounds:0,rngDraws:0,exhausted:0,criticals:0,cascadeHits:0,
  effectTicks:0,wither:0,magicHits:0};
const sizes = new Set();

async function battle(gear, profile, levels, slots, seed, stamina, mana, hp) {
  const start = setup(gear,profile,levels,hp,stamina,mana);
  const {skills,maxHp} = start;
  const prepared = await buildParticipantForEncounterSite('player','Player',start.hp,maxHp);
  const {attackSkill,participant} = prepared;
  const {equipment,mask} = gear;
  assert.equal(attackSkill,equipment.weaponRequiredSkill ?? 'melee');
  assert.equal(participant.perActionScaling,undefined);
  assert.equal(participant.stats.damageType,attackSkill === 'magic' ? 'magic' : 'physical');
  const party = inCombatOrder(slots);
  const args = [start.hp,start.stamina,start.mana,skills.melee,seed];
  const {words,rounds,result} = roomTrace(...args,party,mask,profile,equipment,prepared);
  const [clear,n,used,,health,energy,magic,killed,xp,playerHits,mobHits] = words;
  const width = party.length+3;
  assert.equal(words.length,11+n*width);
  assert.ok(words.every(x => x === (x >>> 0)) && n >= 1 && n <= 100);
  assert.deepEqual(words.slice(-width,-party.length),[health,energy,magic]);
  assert.equal(clear,Number(killed === (1 << party.length)-1));
  assert.equal(clear,Number(xp > 0));
  assert.ok(clear || !health || n === 100);
  assert.ok(used <= 18*n && playerHits <= 2*n && mobHits <= party.length*n);
  const contribution = contributions(result,attackSkill);
  if (clear) assert.ok(contribution > 0);
  let dead = 0;
  for (const [i,{roundNumber,mobStates,log}] of rounds.entries()) {
    assert.equal(roundNumber,i+1);
    for (const {slot,alive} of mobStates) {
      if (!alive) dead |= 1 << slot;
      else assert.equal(dead & (1 << slot),0);
    }
    const {playerAttacks,mobActions,effectTicks} = log.phases;
    counts.effectTicks += effectTicks.length;
    for (const attack of playerAttacks) {
      if (attack.entryType === 'exhausted') counts.exhausted++;
      if (attack.crit && equipment.critDamage) counts.criticals++;
      if (attack.splashCascade?.some(a => a.hit)) counts.cascadeHits++;
    }
    for (const {actionId,targets} of mobActions) {
      if (actionId.endsWith('_wither')) counts.wither++;
      if (actionId === 'boss_magic_attack' && equipment.magicDefence && targets.some(t => t.damageTaken)) {
        counts.magicHits++;
      }
    }
  }
  assert.equal(dead,killed);
  counts[attackSkill]++;
  if (!gear.main) counts.unarmed++;
  else if (!(mask & 8) && !gear.extra[0]) counts.broken++;
  if (clear) counts.clears++;
  if (clear && !health) counts.lethalClears++;
  if (!clear && killed) counts.partialLosses++;
  if (!clear && health) counts.limit++;
  counts.rounds += n;
  counts.rngDraws += used;
  sizes.add(party.length);
  record([...profile,...args,mask,party.length,...party.flat()],words,gear,seed,skills);
  return {words,first:rounds[0].log.phases.playerAttacks[0]};
}

const bandits = [[15,0,1],[16,0,1],[17,1,2]];
for (const {working,broken,levels} of cases) {
  for (const gear of [working,broken]) {
    for (const stamina of [9,10]) {
      const {first} = await battle(gear,profiles[5],levels,bandits,42,stamina,0);
      assert.equal(first.entryType === 'exhausted',stamina < 10);
      if (stamina === 10) assert.deepEqual([first.staminaCost,first.manaCost],[10,0]);
    }
  }
}
const firstByMelee = new Map();
for (const [m,r,g] of unarmed) {
  const {first} = await battle(bare,profiles[5],[m,r,g],bandits,42,10,0);
  // The pools can change but the first hit must match the melee-only baseline.
  assert.ok(first.hit);
  if (r === 1 && g === 1) firstByMelee.set(m,first);
  else assert.deepEqual(first,firstByMelee.get(m));
}
for (const id of [41,42,43]) {
  const starter = await kit([id]);
  for (const level of [1,2,100]) await battle(starter,tank,[level,level,level],[[106,10,2]],0xffffffff);
}
const ward = await kit([3,7,13,24,27,36]);
assert.deepEqual((await battle(ward,[5,10,0,0,0,10],[50,1,1],[[0,8,2]],0,10,0,10)).words,
  [1,3,11,3421909937,0,20,15,1,14,3,1, 10,13,5,21, 1,16,10,6, 0,20,15,0]);
for (const mob of [4,23,71]) {
  for (const role of [1,2]) await battle(ward,tank,[1,1,1],[[mob,0,role]],42,9,0);
}
for (const [mob,group] of groups.entries()) {
  const peers = groups.flatMap((g,i) => g === group ? [i] : []);
  for (const role of smoke ? [mob%3] : [0,1,2]) {
    const i = 3*mob+role, prefix = [0,1+mob%9,10][(mob+role)%3];
    const party = [[mob,prefix,role]];
    for (let j=1; j<=1+i%4; j++) {
      party.push([peers[(mob+j)%peers.length],(prefix+3*j)%11,(role+j)%3]);
    }
    const gear = kits[(mob+role)%kits.length];
    const levels = sampleLevels(gear,i);
    await battle(gear,profiles[i%profiles.length],levels,party,Math.imul(i+1,0x9e3779b1) >>> 0,
      [0,9,10,103,11][i%5],i%54,i%17 ? undefined : 1);
  }
}
assert.equal(sizes.size,5);
finish(counts);
