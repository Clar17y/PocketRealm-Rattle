// Import only pinned engine modules. No game workspace code is resolved from the network.
import { fileURLToPath } from 'node:url';
import { pinned, shared, stub } from '../inventory/pinned.mjs';
import { threatSource } from '../threat/game.mjs';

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
  converter: [base+'mobTemplateConverter.ts','307df903116144d9978986e6eb2c55ed14c9e0598963ab90559d6e9152cffcdb'],
  engine: [base+'templateCombatEngine.ts','bdae6d8f986f708ef7101d77851ba014dce910294bc805799a6b3f5be89e6a3a'],
  executor: [base+'templateActions.ts','c451547aa2dd32b3de039529705f42d4f064b8a1d2540cf344fc71a311e47490'],
  dispatch: [base+'templateActions/dispatch.ts','a3bf0946acb4006fcda1482bde28ab62a65dd0665164e9e39c7152dd1ce3c653'],
  attack: [base+'templateActions/offensive.ts','283902710d9ec3ab99bb3a7198d09b7a40d1eb68b9b2c2da17f669eeb4ac5b6f'],
  potions: [base+'templateActions/potions.ts','bd48069e34bd071a21195c10d22958b9e0d0b6abce728b1de2843ba06c23dc07'],
  support: [base+'templateActions/supportive.ts','a48697876f71e13d5b9c8d78558671b89ca8c748f85121a55067f876964a8b26'],
  common: [base+'templateActions/shared.ts','9aa786996275cbc8f760308aaf0503aa41b0a714e5bc98fed2957de2a2029cec'],
  selection: [base+'potionSelection.ts','c9b0c8551cbfb6e2b3c098cee46efd9eb29bce8691dfd837308cf22ccc37567b'],
  playerDefs: ['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  bossDefs: ['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
}, {
  '@pocketrealm/shared': constants, './gameConstants':'shared', './threatSystem':'threat',
  '@pocketrealm/shared/constants/combatActionDefinitions':'playerDefs', './conditionEvaluator':'conditions',
  './combatHelpers':'helpers', './actionResolver':'actions', './damageCalculator':'damage', '../utils/math':'math',
  './templateCombatEngine':'engine', './templateCombatTypes':'types', './templateEffects':'effects',
  './templateActions':'executor', '../templateCombatTypes':'types', '../templateEffects':'effects',
  '../damageCalculator':'damage', '../potionSelection':'selection',
  './templateActions/shared':'common', './templateActions/offensive':'attack',
  './templateActions/potions':'potions', './templateActions/supportive':'support',
  './templateActions/dispatch':'dispatch', './offensive':'attack', './supportive':'support',
  './shared':'common', './potions':'potions',
});
export const {resolveBossRound} = await import(source.urls.boss);
export const {BASE_ACTION_DEFINITIONS} = await import(source.urls.playerDefs);
export const {BOSS_ACTION_DEFINITIONS} = await import(source.urls.bossDefs);
export const actions = await import(source.urls.actions);
export const conditions = await import(source.urls.conditions);
export const helpers = await import(source.urls.helpers);
export const effects = await import(source.urls.effects);
export const damage = await import(source.urls.damage);
export const math = await import(source.urls.math);
export const {HIT_CURVE_CONSTANTS} = await import(source.urls.shared);
export const converter = await import(source.urls.converter);
export const {runTemplateCombat} = await import(source.urls.engine);
source.close();
