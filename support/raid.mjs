import assert from 'node:assert/strict';
import { BASE_ACTION_DEFINITIONS as defs } from '../measure/combat.mjs';
import { resolveRaidRound } from '../measure/party.mjs';

const stats = {hp:100,maxHp:100,attack:20,accuracy:3,defence:0,magicDefence:0,
  dodge:0,evasion:0,damageMin:1,damageMax:1,speed:0,damageType:'physical'};
const condition = {type:'resource_below',resource:'hp',threshold:95};
const cost = defs.heal_ally.cost.mana;
assert.equal(cost,35);

function member(playerId,hp,mana,slot) {
  return {playerId,stats:{...stats,hp},template:[{...slot,sortOrder:0}],actionDefinitions:defs,
    hp,maxHp:100,stamina:40,maxStamina:100,staminaRegenPerRound:10,mana,maxMana:100,
    manaRegenPerRound:5,templateRound:1,activeEffects:[],healTargetPlayerId:'B',availablePotions:[]};
}

function trial(mode,mana) {
  const slot = {actionId:'heal_ally'};
  if (mode!=='ordinary') Object.assign(slot,{condition,thenActionId:'use_hp_potion'});
  const a = member('A',60,mana,slot);
  if (mode==='available' || mode==='sick') {
    a.availablePotions.push({templateId:'hp',name:'Tonic',healAmount:20,potionType:'hp'});
  }
  if (mode==='sick') {
    a.activeEffects.push({name:'Sick',stat:'potionSickness',modifier:0,roundsRemaining:2});
  }
  const participants = [a,member('B',10,100,{actionId:'defend'})];
  const threatTable = participants.map(p=>({playerId:p.playerId,threat:0,tauntRoundsRemaining:0}));
  const mob = {id:'x',mobTemplateId:'x',name:'Probe',prefix:null,hp:100,maxHp:100,stats:{...stats},
    actionTemplate:[{actionId:'boss_physical_attack',targetMode:'single_target'}],activeEffects:[]};
  let misses = 0;
  const unexpected = () => {throw Error('Unexpected draw on a miss');};
  const out = resolveRaidRound({roundNumber:1,participants,mobs:[mob],threatTable},
    {rollHitChance:()=>{ misses++; return 0.99999; },rollDamage:unexpected,rollCrit:unexpected});
  assert.equal(misses,1);
  const [caster,ally] = out.participantResults;
  assert.equal(caster.damageTaken+ally.damageTaken,0);
  return {mode,mana,action:caster.actionId,after:[caster.hpAfter,ally.hpAfter],
    staminaAfter:caster.staminaAfter,manaAfter:caster.manaAfter,nextRound:caster.templateRoundAfter,
    healed:caster.healingDone,target:out.roundLog.phases.healing[0]?.targetPlayerId??null,
    threat:out.threatTableAfter[0].threat,potions:out.allPotionsConsumed.length};
}

const results = [];
const saved = Math.random;
try {
  Math.random = () => { throw Error('Unexpected ambient random draw'); };
  for (const mana of [34,35,50,100]) {
    const rows = ['ordinary','empty','sick','available'].map(mode=>trial(mode,mana));
    const [normal,empty,sick,available] = rows;
    if (mana>=cost) {
      assert.deepEqual(normal.after,[60,40]);
      assert.equal(normal.target,'B');
      assert.equal(normal.manaAfter,mana-cost+5);
      assert.equal(normal.staminaAfter,50);
      for (const fallback of [empty,sick]) {
        assert.deepEqual(fallback.after,[90,10]);
        assert.equal(fallback.action,'heal_ally');
        assert.equal(fallback.target,'A');
        assert.equal(fallback.healed,30);
        assert.equal(fallback.potions,0);
        assert.equal(fallback.threat,15);
        assert.equal(fallback.staminaAfter,60);
        assert.equal(fallback.manaAfter,Math.max(0,mana-2*cost+10));
      }
    } else {
      assert.equal(normal.action,'defend');
      for (const failed of [empty,sick]) {
        assert.equal(failed.healed,0);
        assert.deepEqual(failed.after,[60,10]);
      }
    }
    assert.deepEqual(available.after,[80,10]);
    assert.equal(available.potions,1);
    assert.ok(rows.every(x=>x.nextRound===2));
    results.push(...rows);
  }
} finally {
  Math.random = saved;
}
console.log(JSON.stringify(results,null,2));
