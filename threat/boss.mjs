// Observe the actual boss resolver with pinned combat actions and deterministic rolls.
import assert from 'node:assert/strict';
import { threat } from './game.mjs';
import { resolveBossRound, BASE_ACTION_DEFINITIONS, BOSS_ACTION_DEFINITIONS } from '../measure/combat.mjs';

const stats = { hp:1000, maxHp:1000, attack:10, accuracy:10, defence:0, magicDefence:0, dodge:0,
  evasion:0, damageMin:1, damageMax:1, speed:0, critChance:0, critDamage:0, damageType:'physical' };
function participant(playerId, actionId) {
  return { playerId, stats:{...stats}, hp:1000, maxHp:1000, stamina:100, maxStamina:100,
    staminaRegenPerRound:10, mana:100, maxMana:100, manaRegenPerRound:5, templateRound:1,
    activeEffects:[], actionDefinitions:BASE_ACTION_DEFINITIONS, template:[{actionId, sortOrder:0}] };
}

function run(table, action, hp=1000) {
  const boss = { hp:1000, maxHp:1000, stats:{...stats}, template:[{actionId:'boss_physical_attack',
    targetMode:'single_target'}], actionDefinitions:BOSS_ACTION_DEFINITIONS, roundNumber:1, activeEffects:[] };
  const a = participant('A', action);
  a.hp = hp;
  const result = resolveBossRound({boss, participants:[a,participant('B','defend')], threatTable:table},
    {rollD20:()=>10, rollHit:()=>0, rollDamage:()=>1, rollCrit:()=>false});
  assert.equal(result.participantResults[0].actionId, action);
  const {threat:score, tauntRoundsRemaining:timer} = result.threatTableAfter[0];
  const turn = {target:result.bossTargetPlayerIds[0], score, timer, healed:result.participantResults[0].healingDone};
  return {turn, next:result.threatTableAfter};
}

export function probes() {
  const fresh = () => threat.initThreatTable(['A','B']);
  function path(rebuild, refresh) {
    let table = fresh();
    table[1].threat = 750;
    const turns = [];
    for (const action of ['taunt', refresh ? 'taunt' : 'defend', 'defend', 'defend']) {
      if (rebuild) {
        // Reproduce the state projection at the service boundary, offline.
        const prior = table;
        table = fresh();
        for (let i=0; i<table.length; i++) table[i].threat = prior[i].threat;
      }
      const {turn, next} = run(table,action);
      turns.push(turn);
      table = next;
    }
    return turns;
  }
  return {retained:path(false,false), rebuilt:path(true,false), refreshed:path(false,true),
    refreshedRebuilt:path(true,true), oddHeal:run(fresh(),'minor_heal',999).turn};
}
