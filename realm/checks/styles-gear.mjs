// Serial offline inputs to combatStatsService and combatOrchestrationService.
// The equipped template survives breakage. Only the equipment service filters bonuses.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {pinned, shared, stub} from '../../inventory/pinned.mjs';
import {replay} from './working-gear.mjs';

export const services = stub(`
  export const state = {}, Prisma = {};
  export const prisma = {
    playerEquipment:{findUnique:() => state.weapon ? {item:{template:state.weapon}} : null},
    playerSkill:{
      findUnique:({where}) => ({level:state.levels[where.playerId_skillType.skillType]}),
      findMany:() => Object.entries(state.levels).map(([skillType,level]) => ({skillType,level})),
    },
  };
  export const getEquipmentStats = () => state.equipment;
  export const getPlayerProgressionState = () => ({attributes:state.attributes});
  export const getResourceState = () => state.pools;
  export const getActiveTemplate = () => state.template;
  export const getSkillPoints = () => ({unlockedActions:[]});
  export const getPlayerGuildModifiers = () => ({xpBoost:0, combatDamage:0, defenseBoost:0});
  export const templateHasPotionActions = () => false;
  export const preparePlayerForCombat = (...args) => state.combat.preparePlayerForCombat(...args);
  export const applyGuildCombatModifiers = (...args) => state.combat.applyGuildCombatModifiers(...args);
  const excluded = () => { throw Error('Unexpected combat dependency'); };
  export {excluded as buildPotionPool, excluded as buildPlayerCombatStats, excluded as grantSkillXp,
    excluded as rollAndGrantLootWithCapacity, excluded as recordBestiaryKill, excluded as addGuildXp,
    excluded as getPlayerGuildId, excluded as trackProgress, excluded as mapTemplateCombatLog};
`);

export const fast = [5,0,0,0,0,10], tank = [104,0,0,0,0,0];
export const profiles = [fast,tank,[5,99,0,0,0,0],[5,0,99,0,0,0],[5,0,0,99,0,0],[17,21,12,14,19,20]];
export const unarmed = [
  [1,1,1,'melee'], [25,1,1,'melee'], [2,1,1,'melee'], [25,25,25,'melee'],
  [25,25,1,'melee'], [25,1,25,'melee'], [1,25,25,'ranged'],
  [1,100,2,'ranged'], [2,1,100,'magic'],
];

export async function styles(probeName) {
  const run = await replay(probeName, true);
  const {templates, kit, wearable, equip, skills} = run;
  const game = run.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
  const aliases = {'@pocketrealm/shared':'shared', './gameConstants':'shared',
    '@pocketrealm/shared/constants/combatActionDefinitions':'actions', './combatStatsService':'stats'};
  for (const name of ['@pocketrealm/database','@pocketrealm/game-engine','../utils/routeHelpers.js',
    ...['loot','xp','guild','guildUpgrade','progress','equipment','attributes','combatTemplate',
      'resource','skillPoint','potion'].map(k => './'+k+'Service'), './combatLogMapper']) aliases[name] = services;
  const {urls, close} = pinned(game, {
    shared,
    actions:['packages/shared/src/constants/combatActionDefinitions.ts',
      '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
    stats:['apps/api/src/services/combatStatsService.ts',
      '6fd5135d81a89880208cd4a683306d08e57f5e786dd371135f3d232cbbb881fd'],
    combat:['apps/api/src/services/combatOrchestrationService.ts',
      '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
    hp:['packages/game-engine/src/hp/hpCalculator.ts',
      '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
    stamina:['packages/game-engine/src/resources/staminaCalculator.ts',
      '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
    mana:['packages/game-engine/src/resources/manaCalculator.ts',
      'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  }, aliases);
  const {state} = await import(services);
  const combat = await import(urls.combat);
  const {calculateMaxHp} = await import(urls.hp);
  const {calculateMaxStamina,calculateStaminaRegenPerRound} = await import(urls.stamina);
  const {calculateMaxMana,calculateManaRegenPerRound} = await import(urls.mana);
  const {SKILL_POINT_CONSTANTS:{DEFAULT_ACTION_ID:actionId}, COMBAT_CONSTANTS} = await import(urls.shared);
  const {BASE_ACTION_DEFINITIONS} = await import(urls.actions);
  close();
  assert.equal(actionId,'light_attack');
  assert.deepEqual(BASE_ACTION_DEFINITIONS[actionId].cost, {stamina:10,mana:0});
  assert.equal(COMBAT_CONSTANTS.RESOURCE_XP_WEIGHT,0.5);
  state.combat = combat;
  state.template = [{id:'default',sortOrder:0,actionId}];

  const weapons = wearable.filter(id => templates[id-1].slot === 'main_hand');
  assert.deepEqual(weapons.slice(-3).map(id => templates[id-1].name),
    ["Kessa's Training Sword","Kessa's Training Bow","Kessa's Training Staff"]);
  const cases = [], bare = await kit([]);
  for (const id of weapons) {
    const {requiredLevel,requiredSkill} = templates[id-1];
    const levels = [100,100,100];
    const index = skills.indexOf(requiredSkill)-1;
    levels[index] = requiredLevel;
    assert.equal(await equip(id,1,100,...levels,1,1),'OK');
    if (requiredLevel > 1) {
      const below = [...levels];
      below[index]--;
      assert.equal(await equip(id,1,100,...below,1,1),'INSUFFICIENT_LEVEL');
    }
    const working = await kit([id]), broken = await kit([id],[id]);
    assert.deepEqual(broken.equipment,{...bare.equipment,weaponRequiredSkill:requiredSkill});
    assert.deepEqual([broken.main,broken.mask,broken.extra],[id,0,bare.extra]);
    cases.push({working,broken,levels});
  }
  const armor = [[1,2,3,14,28,34,18,5,26],[3,7,13,24,27,36],[8,16,17,23,25,26],
    [1,6,9,15],[2,12,19,34],[24,28,36,3,7,15,9]];
  const kits = [];
  for (const [i,id] of weapons.entries()) kits.push(await kit([id,...armor[i%armor.length]]));

  function sampleLevels(gear, i) {
    const levels = [1+i%100,1+(7*i)%100,1+(17*i)%100];
    const index = skills.indexOf(gear.equipment.weaponRequiredSkill)-1;
    levels[index] = Math.max(levels[index],gear.minimum);
    return levels;
  }

  function setup(gear, profile, levels, hp, stamina, mana) {
    const [vitality,strength,dexterity,intelligence,luck,evasion] = profile;
    const [melee,ranged,magic] = levels;
    assert.ok(profile.every(n => Number.isInteger(n) && n >= 0) && vitality >= 5 && profile.reduce((a,b)=>a+b) <= 104);
    assert.ok(levels.every(n => Number.isInteger(n) && n >= 1 && n <= 100));
    const {equipment,main} = gear, weapon = templates[main-1];
    const skills = {melee,ranged,magic};
    if (main) assert.ok(skills[weapon.requiredSkill] >= gear.minimum);
    const maxHp = calculateMaxHp({vitalityLevel:vitality,equipmentHealthBonus:equipment.health});
    const maxStamina = calculateMaxStamina({meleeLevel:melee,rangedLevel:ranged,evasionLevel:1,equipmentStaminaBonus:0});
    const maxMana = calculateMaxMana({magicLevel:magic,equipmentManaBonus:0});
    hp ??= maxHp;
    stamina ??= maxStamina;
    mana ??= maxMana;
    assert.ok(hp > 0 && hp <= maxHp && stamina >= 0 && stamina <= maxStamina && mana >= 0 && mana <= maxMana);
    const attributes = {vitality,strength,dexterity,intelligence,luck,evasion};
    const pools = {
      stamina:{current:stamina,max:maxStamina,regenPerRound:calculateStaminaRegenPerRound(melee,ranged,1)},
      mana:{current:mana,max:maxMana,regenPerRound:calculateManaRegenPerRound(magic)},
    };
    Object.assign(state,{equipment,weapon,levels:skills,attributes,pools});
    return {hp,maxHp,stamina,mana,attributes,skills};
  }
  return {...run,combat,cases,kits,bare,sampleLevels,setup};
}

// Light Attack is the sole paid action. Even misses can carry a contribution.
export function contributions(result, skill) {
  const {damageByScalingStat:damage,resourceCostByScalingStat:cost} = result;
  for (const name of ['melee','ranged','magic']) {
    if (name !== skill) assert.deepEqual([damage[name],cost[name]],[0,0]);
  }
  assert.equal(cost[skill]%10,0);
  return damage[skill] + cost[skill]*0.5;
}
