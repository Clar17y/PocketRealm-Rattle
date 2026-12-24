// Node 24. Load the resolver, its real condition/effect predicates and the
// services from the same Git objects regardless of the fixture checkout.
import assert from 'node:assert/strict';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

export async function fixture(game) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const api = 'apps/api/src/services/';
  const combat = 'packages/game-engine/src/combat/';
  const constants = 'packages/shared/src/constants/';
  const {urls, close} = pinned(game, {
    shared,
    templates:[api+'combatTemplateService.ts','1dc619815a4c26e72d921f324eb762a8e68ae35674e9e2927c3ab2c66aa84a23'],
    skills:[api+'skillPointService.ts','f92721eee1fe6952c8f51d8c16129b272e04374cdb0d4235512cff13e7501ee2'],
    premium:[api+'premiumEntitlement.ts','cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
    talents:[constants+'talentTreeDefinitions.ts','6f83f88bf1db051815c67b6d58ef241da1b0c0f5af9edb61a2f58745241acf01'],
    actions:[constants+'combatActionDefinitions.ts','4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
    resolver:[combat+'actionResolver.ts','8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
    conditions:[combat+'conditionEvaluator.ts','b0753b67850dc425ced9f581c23771eee95ccd0fca18a6934b69a35bfa94309b'],
    effects:[combat+'templateEffects.ts','7eaf846d9ba946aad2d4b4f0bcaa22388e392eb5cc018886d85ce29248842ee7'],
    types:[combat+'templateCombatTypes.ts','50c3c1198454383201cc6393df3f3fecffbe175ede5819c985e65b0fb7081fd7'],
  }, {
    '@pocketrealm/database':database, '../middleware/errorHandler':errors,
    '@pocketrealm/shared':'shared', './gameConstants':'shared',
    '@pocketrealm/shared/constants/talentTreeDefinitions':'talents',
    '@pocketrealm/shared/constants/combatActionDefinitions':'actions',
    './premiumEntitlement':'premium', './conditionEvaluator':'conditions',
    // The engine re-exports isStatDebuff and isMagicDot from templateEffects.
    './templateCombatEngine':'effects', './templateCombatTypes':'types',
    './damageCalculator':stub('export function applyDefenceReduction(){throw Error("unexpected damage")}'),
    '../utils/jsonColumnSchemas':stub('export const skillPointAllocationsSchema = {catch:()=>({parse:structuredClone})}'),
    './turnBankService':stub('export const spendPlayerTurnsTx = (tx,id,cost) => tx.spend(id,cost)'),
  });
  try {
    const {prisma} = await import(database);
    const {AppError} = await import(errors);
    const templates = await import(urls.templates);
    const skills = await import(urls.skills);
    const {getAllTalentNodes} = await import(urls.talents);
    const {ALWAYS_AVAILABLE_ACTION_IDS, BASE_ACTION_DEFINITIONS} = await import(urls.actions);
    const {resolveAction} = await import(urls.resolver);
    const {evaluateCondition} = await import(urls.conditions);
    const {isStatDebuff, isMagicDot} = await import(urls.effects);
    return {templates, skills, AppError, nodes:getAllTalentNodes(), base:[...ALWAYS_AVAILABLE_ACTION_IDS],
      registry:BASE_ACTION_DEFINITIONS, resolveAction, evaluateCondition, isStatDebuff, isMagicDot,
      state:memory(prisma)};
  } finally {
    close();
  }
}

// One serial player, max-level skills and exactly one reset. The only slot
// replacement attempted must fail before any write. No database or wall-clock
// boundary is involved in the expired / active entitlement cases.
function memory(prisma) {
  const state = {rows:[], allocations:{}, turns:50000, champion:false};
  const find = where => state.rows.find(row =>
    Object.entries(where).every(([key,value]) => row[key] === value));
  let next = 0;
  Object.assign(prisma, {
    $transaction:fn => fn(prisma),
    $queryRaw:() => [], // no competing writers
    playerSkill:{findMany:() => Array(15).fill({level:100}), findFirst:() => ({level:100})},
    skillPointAllocation:{
      findUnique:() => ({allocations:state.allocations}),
      update:({data}) => { state.allocations = data.allocations; },
    },
    spend(id,cost) {
      assert.equal(id, 'player');
      assert.equal(cost, state.turns);
      state.turns -= cost;
    },
    player:{findUnique:() => ({account:{
      isPremium:true, premiumExpiresAt:new Date(state.champion ? '9999-01-01' : '2000-01-01'),
    }})},
    combatTemplate:{
      count:() => state.rows.length,
      findFirst:({where}) => find(where),
      findUniqueOrThrow:({where}) => { const row = find(where); assert.ok(row); return row; },
      create({data}) {
        const id = String(++next);
        const slots = data.slots.create.map((s,i) => ({...s,id:id+'-'+i})).sort((a,b) => a.sortOrder-b.sortOrder);
        const row = {...data,id,slots};
        state.rows.push(row);
        return row;
      },
      updateMany:({data}) => state.rows.forEach(row => Object.assign(row,data)),
      update:({where,data}) => Object.assign(find(where),data),
      delete:({where}) => { state.rows = state.rows.filter(row => row.id !== where.id); },
    },
  });
  return state;
}
