import assert from 'node:assert/strict';
import { BASE_ACTION_DEFINITIONS as defs } from '../measure/combat.mjs';
import { resolveRaidRound } from '../measure/party.mjs';

const stats = {hp:100,maxHp:100,attack:20,accuracy:3,defence:0,magicDefence:0,dodge:0,
  evasion:0,damageMin:1,damageMax:1,speed:0,damageType:'physical'};

function member(playerId,hp,actionId,target=null) {
  return {playerId,hp,maxHp:100,stats:{...stats,hp},template:[{actionId,sortOrder:0}],
    actionDefinitions:defs,stamina:40,maxStamina:100,staminaRegenPerRound:10,
    mana:100,maxMana:100,manaRegenPerRound:5,templateRound:1,activeEffects:[],
    healTargetPlayerId:target,availablePotions:[]};
}

// Keep player identities, threat table, the two potential recipients and enemy
// draws fixed. Change only the order of the two casters in the participant list.
export function trial(manualFirst,left,right) {
  const participants = [member('A',100,'heal_ally','C'),member('B',100,'heal_ally'),
    member('C',left,'defend'),member('D',right,'defend')];
  const threatTable = participants.map(p=>({playerId:p.playerId,threat:0,tauntRoundsRemaining:0}));
  if (!manualFirst) [participants[0],participants[1]]=[participants[1],participants[0]];
  const mob = {id:'x',mobTemplateId:'x',name:'Probe',prefix:null,hp:100,maxHp:100,stats:{...stats},
    actionTemplate:[{actionId:'boss_physical_attack',targetMode:'single_target'}],activeEffects:[]};
  let draws = 0;
  const unexpected = () => {throw Error('Unexpected damage or critical draw on a miss');};
  const out = resolveRaidRound({roundNumber:1,participants,mobs:[mob],threatTable},
    {rollHitChance:()=>{ draws++; return 0.99999; },rollDamage:unexpected,rollCrit:unexpected});
  assert.equal(draws,1);
  const result = {};
  for (const p of out.participantResults) {
    assert.equal(p.damageTaken,0);
    const threat = out.threatTableAfter.find(e=>e.playerId===p.playerId).threat;
    result[p.playerId] = [p.hpAfter,p.healingDone,p.manaAfter,threat];
  }
  const log = out.roundLog.phases.healing.map(p=>[p.playerId,p.targetPlayerId,p.amountHealed]);
  return {draws,result,log};
}
