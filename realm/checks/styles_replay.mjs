// Node 24. Hunts use integer pools. Ambushes carry the exact doubles between fights.
import assert from 'node:assert/strict';
import {styles, contributions, fast, tank, profiles, unarmed} from './styles-gear.mjs';

const {setup,combat,cases,kit,kits,bare,sampleLevels,smoke,record,finish} = await styles('duels');
const {mobs,trace} = await import('./frontier-reference.mjs?supplied');
const {damage} = await import('../../measure/combat.mjs');
const counts = {foes:mobs.length,weapons:cases.length,hunts:0,trash:0,elite:0,melee:0,ranged:0,magic:0,broken:0,unarmed:0,
  victories:0,defeats:0,draws:0,rounds:0,rngDraws:0,defends:0,criticals:0,physicalHits:0,magicHits:0};
const view = new DataView(new ArrayBuffer(8));
function wire(op, words) {
  if (op === 6) return words;
  return words.map((x,i) => {
    if (i !== 5 && i !== 6) return x;
    view.setFloat64(0,x);
    return view.getBigUint64(0);
  });
}

async function fight(gear, profile, levels, mob, prefix, seed, role, stamina, mana, hp, enemy = 0) {
  const start = setup(gear,profile,levels,hp,stamina,mana);
  const {skills,attributes,maxHp} = start;
  const {attackSkill,attackLevel,perActionScaling,resources,playerTemplate,unlockedActions} =
    await combat.preparePlayerForCombat('player',{maxHp});
  const {equipment,mask} = gear;
  assert.equal(attackSkill,equipment.weaponRequiredSkill ?? 'melee');
  assert.equal(attackLevel,skills[attackSkill]);
  const skill = damage.resolveScalingStat('weapon',perActionScaling.weaponRequiredSkill,skills);
  const playerStats = damage.buildPlayerCombatStats(start.hp,maxHp,
    {attackStyle:attackSkill,skillLevel:attackLevel,attributes},equipment);
  const hero = combat.buildPlayerTemplateCombatant({playerId:'player',username:'Player',
    playerStats,template:playerTemplate,unlockedActions,perActionScaling,...resources});
  const pools = [start.hp,start.stamina,start.mana,skills.melee];
  const args = role === null ? [6,mob,prefix,...pools,enemy,seed] : [7,mob,prefix,role,...pools,seed];
  const {out,log,result} = trace(...args,mask,attributes,equipment,hero);
  const [outcome,n,used] = out;
  assert.equal(out.length,13+8*n);
  assert.equal(outcome,out[7] === 0 ? 1 : out[4] === 0 ? 2 : 3);
  assert.deepEqual(out.slice(-8,-4),[out[4],out[7],Math.floor(out[5]),Math.floor(out[6])]);
  assert.ok(n > 0 && n <= 100 && used >= 2 && used <= 2+8*n);
  assert.equal(out[17],Number(start.stamina < 10));
  const contribution = contributions(result,skill);
  if (outcome === 1) assert.ok(contribution > 0);
  counts[role === null ? 'hunts' : role ? 'elite' : 'trash']++;
  counts[skill]++;
  if (!gear.main) counts.unarmed++;
  else if (!(mask & 8) && !gear.extra[0]) counts.broken++;
  counts[['','victories','defeats','draws'][outcome]]++;
  counts.rounds += n;
  counts.rngDraws += used;
  for (let i=17; i<out.length-2; i+=8) counts.defends += out[i];
  for (const e of log) {
    if (e.actor !== 'combatantA' || !e.damage) continue;
    if (e.isCritical && equipment.critDamage) counts.criticals++;
    assert.equal(e.targetMagicDefence !== undefined,skill === 'magic');
    counts[skill === 'magic' ? 'magicHits' : 'physicalHits']++;
  }
  record([...wire(args[0],args),mask,...profile],wire(args[0],out),gear,seed,skills);
  return {out,log,skill};
}

for (const {working,broken,levels} of cases) {
  for (const gear of [working,broken]) {
    await fight(gear,fast,levels,37,0,22,null,10,0,125,160);
    for (const stamina of [9.999999999999998,10]) {
      await fight(gear,profiles[5],levels,7,8,0,1,stamina,0.875);
    }
  }
}
for (const [m,r,g,expected] of unarmed) {
  for (const role of [null,0,1]) {
    const {skill} = await fight(bare,profiles[5],[m,r,g],37,0,22,role,10,0);
    assert.equal(skill,expected);
  }
}
// The fourth draw is one U32 step below the hit chance, then exactly equal.
for (const id of [41,42,43]) {
  const starter = await kit([id]);
  for (const [seed,hit] of [[3191077019,true],[654160396,false]]) {
    const {log} = await fight(starter,fast,[1,1,1],37,0,seed,null,10,0);
    assert.deepEqual([log[0].actor,log[0].hitChance,log[0].hitRollValue,!!log[0].damage],
      ['combatantA',0.25,0.25-Number(hit)/2**32,hit]);
  }
  await fight(starter,tank,[2,2,2],106,10,0xffffffff,1);
  await fight(starter,tank,[100,100,100],106,10,0xffffffff,null);
}
const ward = await kit([3,7,13,24,27,36]);
assert.equal((await fight(ward,[5,0,0,0,0,99],[1,1,1],35,10,0xffffffff,null,0,0,125,160)).out[1],100);
for (const mob of mobs.keys()) {
  for (const prefix of smoke ? [mob%11] : [0,1+mob%9,10]) {
    const i = 11*mob+prefix, gear = kits[(mob+prefix)%kits.length];
    const levels = sampleLevels(gear,i);
    const profile = profiles[i%profiles.length], seed = Math.imul(i+1,0x9e3779b1) >>> 0;
    await fight(gear,profile,levels,mob,prefix,seed,null,i%2 ? 9 : undefined,0);
    for (const role of smoke ? [mob%2] : [0,1]) {
      await fight(gear,profile,levels,mob,prefix,seed,role,10.25,47.849999999999994,i%17 ? undefined : 1);
    }
  }
}
finish(counts);
