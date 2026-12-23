// Observe the actual boss resolver with pinned combat actions and deterministic rolls.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { pinned, shared, stub } from '../inventory/pinned.mjs';
import { threat, threatSource } from './game.mjs';

const base = 'packages/game-engine/src/combat/';
// The built-in type stripper preserves two unmarked type-only imports.
const constants = stub('export * from ' + JSON.stringify(new URL('../game/' + shared[0], import.meta.url).href)
  + '; export const CombatantStats = undefined, MobTemplate = undefined;');
const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared, threat: threatSource,
  boss: [base+'bossRoundResolver.ts','306b8d2e5de9c7e6b9d8a1d35bd5ef9dbf07abb67e824d307d810a88e8ce7962'],
  helpers: [base+'combatHelpers.ts','8635830e897110f02d8affeb29e894fcd3c5c09f58c3fd947379d5b9a5e3798f'],
  actions: [base+'actionResolver.ts','8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  damage: [base+'damageCalculator.ts','c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  conditions: [base+'conditionEvaluator.ts','b0753b67850dc425ced9f581c23771eee95ccd0fca18a6934b69a35bfa94309b'],
  math: ['packages/game-engine/src/utils/math.ts','24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  effects: [base+'templateEffects.ts','7eaf846d9ba946aad2d4b4f0bcaa22388e392eb5cc018886d85ce29248842ee7'],
  types: [base+'templateCombatTypes.ts','50c3c1198454383201cc6393df3f3fecffbe175ede5819c985e65b0fb7081fd7'],
  playerDefs: ['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  bossDefs: ['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
}, {
  '@pocketrealm/shared': constants, './gameConstants':'shared', './threatSystem':'threat',
  '@pocketrealm/shared/constants/combatActionDefinitions':'playerDefs', './conditionEvaluator':'conditions',
  './combatHelpers':'helpers', './actionResolver':'actions', './damageCalculator':'damage', '../utils/math':'math',
  // The evaluator only needs the two predicates re-exported from templateEffects.
  './templateCombatEngine':'effects', './templateCombatTypes':'types',
});
const {resolveBossRound} = await import(source.urls.boss);
const {BASE_ACTION_DEFINITIONS} = await import(source.urls.playerDefs);
const {BOSS_ACTION_DEFINITIONS} = await import(source.urls.bossDefs);
source.close();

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
