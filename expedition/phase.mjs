import assert from 'node:assert/strict';
import { BASE_ACTION_DEFINITIONS } from '../measure/combat.mjs';
import { checkPhaseTransition,resolveRaidRound } from '../measure/party.mjs';
import { build,themes } from './game.mjs';

export function transition(hp,maxHp,current,linked) {
  const actions = [null,[1],[2],[3]];
  const mob = {hp,maxHp,actionTemplate:linked ? actions[current] : [current],
    phaseTemplates:[{hpThreshold:0.25,template:actions[3]},{hpThreshold:0.50,template:actions[2]}]};
  checkPhaseTransition(mob);
  return mob.actionTemplate[0];
}

function participant(round) {
  const stats = {hp:10000,maxHp:10000,defence:100,magicDefence:100,dodge:0,evasion:0,
    attack:10,accuracy:10,speed:0,damageMin:10,damageMax:10,damageType:'physical'};
  return {playerId:'A',stats,template:[{actionId:'defend',sortOrder:0}],actionDefinitions:BASE_ACTION_DEFINITIONS,
    hp:10000,maxHp:10000,stamina:100,maxStamina:100,staminaRegenPerRound:10,mana:100,maxMana:100,
    manaRegenPerRound:5,templateRound:round,activeEffects:[],availablePotions:[]};
}

function path(theme,copy) {
  let boss = build(0,theme,Array(18).fill(0.25)).rooms.at(-1).mobs[0];
  boss.hp = boss.maxHp/4;
  const log = [];
  for (let round=1;round<=4;round++) {
    if (copy) boss = JSON.parse(JSON.stringify(boss));
    const current = boss.actionTemplate;
    const stage = [1,2,3].find(i=>JSON.stringify(current)===JSON.stringify(themes[theme].finalBoss['phase'+i]));
    assert.ok(stage);
    const linked = boss.phaseTemplates.some(p=>p.template===current);
    const start = boss.hp;
    const out = resolveRaidRound({roundNumber:round,participants:[participant(round)],mobs:[boss],
      threatTable:[{playerId:'A',threat:1,tauntRoundsRemaining:0}]},
      {rollHitChance:()=>0.9999,rollDamage:low=>low,rollCrit:()=>false});
    boss = out.mobsAfter[0];
    assert.equal(boss.hp,start);
    const phase = boss.actionTemplate===boss.phaseTemplates[0].template ? 3 :
      boss.actionTemplate===boss.phaseTemplates[1].template ? 2 : 1;
    assert.equal(transition(start,boss.maxHp,stage,linked),phase);
    log.push({round,hp:start,stage,linked:Number(linked),phase,action:out.mobActionResults[0].actionId});
  }
  return log;
}

export function handoffs() {
  const original = Math.random;
  try {
    Math.random = () => { throw Error('Unplanned draw'); };
    return themes.map((t,i)=>{
      const retained = path(i,false), copied = path(i,true);
      assert.deepEqual(retained.map(x=>x.phase),[3,2,3,2]);
      assert.deepEqual(copied.map(x=>x.phase),[3,3,3,3]);
      assert.notEqual(retained[1].action,copied[1].action);
      return {theme:t.id,retained,copied};
    });
  } finally {
    Math.random = original;
  }
}
