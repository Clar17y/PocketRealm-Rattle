// Node 24. Keep the formation probe's combat order and variable-length party.
import assert from 'node:assert/strict';
import {replay} from './working-gear.mjs';

const {smoke,mixed,swap,broken,critical,ward,healthy,kits,singles,record,finish} = await replay('formation');
const {groups,inCombatOrder,roomTrace} = await import('./arena-reference.mjs');
const counts = {clears:0, lethalClears:0, partialLosses:0, limit:0, rounds:0, rngDraws:0,
  defended:0, criticals:0, cascadeHits:0, dodged:0, venomTicks:0, wither:0, magic:0};
const sizes = new Set();
function battle(gear, stats, hp, stamina, mana, level, seed, slots) {
  const party = inCombatOrder(slots);
  const {mask,equipment} = gear;
  assert.ok(level >= gear.minimum);
  const {words,rounds} = roomTrace(hp,stamina,mana,level,seed,party,mask,stats,equipment);
  const [clear,n,used,,health,energy,magic,killed,xp,playerHits,mobHits] = words;
  const width = party.length+3;
  assert.equal(words.length, 11 + n*width);
  assert.ok(words.every(x => x === (x >>> 0)) && n >= 1 && n <= 100);
  assert.deepEqual(words.slice(-width,-party.length), [health,energy,magic]);
  assert.equal(clear, Number(killed === (1 << party.length)-1));
  assert.equal(clear, Number(xp > 0));
  assert.ok(clear || !health || n === 100);
  assert.ok(used <= 18*n && playerHits <= 2*n && mobHits <= party.length*n);
  let dead = 0;
  for (const [i,{roundNumber,playerState,mobStates,log}] of rounds.entries()) {
    assert.equal(roundNumber, i+1);
    assert.ok(playerState.hp <= hp && hp <= playerState.maxHp);
    for (const {slot,alive} of mobStates) {
      if (!alive) dead |= 1 << slot;
      else assert.equal(dead & (1 << slot), 0);
    }
    const {playerAttacks,defences,mobActions,effectTicks} = log.phases;
    counts.defended += defences.length;
    counts.venomTicks += effectTicks.length;
    for (const attack of playerAttacks) {
      if (attack.crit && equipment.critDamage) counts.criticals++;
      if (attack.splashCascade?.some(a => a.hit)) counts.cascadeHits++;
    }
    for (const {actionId,targets} of mobActions) {
      if (actionId.endsWith('_wither')) counts.wither++;
      for (const target of targets) {
        assert.equal(target.playerAvoidScore, stats[5]+equipment.dodge);
        if (target.dodged) counts.dodged++;
        if (actionId === 'boss_magic_attack' && equipment.magicDefence && target.damageTaken) counts.magic++;
      }
    }
  }
  assert.equal(dead, killed);
  if (clear) counts.clears++;
  if (clear && !health) counts.lethalClears++;
  if (!clear && killed) counts.partialLosses++;
  if (!clear && health) counts.limit++;
  counts.rounds += n;
  counts.rngDraws += used;
  sizes.add(party.length);
  record([...stats,hp,stamina,mana,level,seed,mask,party.length,...party.flat()],words,gear,seed);
  return words;
}

const tank = [104,0,0,0,0,0], fast = [5,0,0,0,0,10];
battle(healthy,tank,652,202,53,100,0xffffffff,[[106,10,2]]);
const bandits = [[15,0,1],[16,0,1],[17,1,2]];
for (const [gear,hp] of [[mixed,18],[swap,23],[broken,18]]) {
  assert.deepEqual(battle(gear,fast,135,10,0,40,42,bandits).slice(0,11),
    [1,12,62,1350026104,hp,43,53,7,82,14,15]);
}
assert.deepEqual(battle(critical,fast,135,10,0,40,42,bandits).slice(0,11),
  [1,10,47,3301820007,70,38,51,7,82,9,12]);
// Last enemy dies before the player's end-of-round damage.
assert.deepEqual(battle(ward,[5,10,0,0,0,10],10,10,0,50,0,[[0,8,2]]),
  [1,3,11,3421909937,0,20,15,1,14,3,1, 10,13,5,21, 1,16,10,6, 0,20,15,0]);
for (const mob of [4,23,71]) {
  for (const role of [1,2]) battle(ward,tank,640,9,0,1,42,[[mob,0,role]]);
}
for (const gear of singles) battle(gear,fast,125,10,0,40,42,bandits);

const builds = [tank,fast,[5,0,0,0,0,99],[5,99,0,0,0,0],[5,0,0,0,0,9],
  [5,0,0,0,0,11],[17,21,12,14,19,20]];
for (const [mob,group] of groups.entries()) {
  const peers = groups.flatMap((g,i) => g === group ? [i] : []);
  for (const role of smoke ? [mob%3] : [0,1,2]) {
    const i = 3*mob + role;
    const prefix = [0,1+mob%9,10][(mob+role)%3];
    const party = [[mob,prefix,role]];
    for (let j=1; j<=1+i%4; j++) {
      party.push([peers[(mob+j)%peers.length],(prefix+3*j)%11,(role+j)%3]);
    }
    const gear = kits[(mob+role)%kits.length];
    const stats = builds[i%builds.length];
    const hp = 100 + 5*stats[0] + gear.equipment.health;
    const level = Math.max(gear.minimum,[1,8,16,25,40,99,100][(mob+role)%7]);
    battle(gear,stats,i%17 ? hp : 1,[0,9,10,103,11][i%5],i%54,level,
      Math.imul(i+1,0x9e3779b1) >>> 0,party);
  }
}
assert.equal(sizes.size, 5);
finish(counts);
