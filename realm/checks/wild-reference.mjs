// Offline replay starts after prefix selection and the reencounter decision.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {pinned, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {converter, damage, runTemplateCombat} = await import('../../measure/combat.mjs');
const {applyEncounterRoleModifiers, applyMobPrefix, keys} = await import('../../prefixes/game.mjs');
const source = pinned(fileURLToPath(new URL('../../game/', import.meta.url)), {
  shared,
  actions: ['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  stamina: ['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana: ['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
}, {
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  './ids':'ids', '@pocketrealm/shared':'shared', './gameConstants':'shared',
});
const {IDS} = await import(source.urls.ids);
const {getAllMobTemplates} = await import(source.urls.mobs);
const {SKILL_POINT_CONSTANTS} = await import(source.urls.shared);
const {ALWAYS_AVAILABLE_ACTION_IDS, BASE_ACTION_DEFINITIONS} = await import(source.urls.actions);
const {calculateMaxStamina, calculateStaminaRegenPerRound} = await import(source.urls.stamina);
const {calculateMaxMana, calculateManaRegenPerRound} = await import(source.urls.mana);
source.close();

const mobs = getAllMobTemplates().filter(m => m.zoneId === IDS.zones.forestEdge && !m.isExpeditionMob);
assert.equal(mobs.length, 11);
assert.equal(keys.length, 11);

// Default Light Attack for both an empty main hand and the melee mace.
const template = [{id:'default', sortOrder:0, actionId:SKILL_POINT_CONSTANTS.DEFAULT_ACTION_ID}];
const actionDefinitions = Object.fromEntries(Object.entries(BASE_ACTION_DEFINITIONS)
  .filter(([id]) => ALWAYS_AVAILABLE_ACTION_IDS.has(id)));
const attributes = {strength:0, dexterity:0, intelligence:0, vitality:5, evasion:0};
const unarmed = {attack:0, rangedPower:0, magicPower:0, accuracy:0, armor:0, magicDefence:0,
  health:0, dodge:0, critChance:0, critDamage:0};

function adventurer(hp, stamina, mana, level, equipment = unarmed) {
  const stats = damage.buildPlayerCombatStats(hp, 125 + equipment.health,
    {attackStyle:'melee', skillLevel:level, attributes}, equipment);
  return {
    id:'player', name:'Player', stats, template, actionDefinitions,
    perActionScaling: {
      skillLevels:{melee:level, ranged:1, magic:1}, attributes,
      weaponPower:equipment, equipmentAccuracy:equipment.accuracy,
      weaponRequiredSkill:equipment.weaponRequiredSkill ?? null, guildDamageMultiplier:0,
    },
    stamina, maxStamina:calculateMaxStamina({
      meleeLevel:level, rangedLevel:1, evasionLevel:1, equipmentStaminaBonus:0,
    }),
    staminaRegenPerRound:calculateStaminaRegenPerRound(level, 1, 1),
    mana, maxMana:calculateMaxMana({magicLevel:1, equipmentManaBonus:0}),
    manaRegenPerRound:calculateManaRegenPerRound(1),
  };
}

function combat(player, scaled, enemy, seed) {
  const opponent = converter.mobToTemplateCombatant({...scaled, currentHp:enemy || scaled.hp});
  const original = Math.random;
  let used = 0, result;
  try {
    Math.random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      used++;
      return seed / 2**32;
    };
    result = runTemplateCombat(player, opponent, {combatMode:'pve_open_world'});
  } finally {
    Math.random = original;
  }

  const {outcome, totalRounds, log} = result;
  const first = log.find(entry => entry.combatantAAction).actor === 'combatantA';
  const out = [{victory:1, defeat:2, draw:3}[outcome], totalRounds, used, seed,
    result.combatantAHpRemaining, result.combatantAStaminaRemaining, result.combatantAManaRemaining,
    result.combatantBHpRemaining, scaled.hp, scaled.xpReward, Number(first)];
  return {out, log};
}

export function ambushFight(mob, prefix, elite, hp, stamina, mana, level, seed) {
  return ambushTrace(mob, prefix, elite, hp, stamina, mana, level, seed).out;
}

export function ambushTrace(mob, prefix, elite, hp, stamina, mana, level, seed, equipment) {
  const player = adventurer(hp, stamina, mana, level, equipment);
  const prefixed = applyMobPrefix(mobs[mob], keys[prefix]);
  const scaled = applyEncounterRoleModifiers(prefixed, elite ? 'elite' : 'trash');
  return combat(player, scaled, scaled.hp, seed);
}

export function fight(mob, prefix, hp, stamina, mana, level, enemy, seed) {
  return fightTrace(mob, prefix, hp, stamina, mana, level, enemy, seed).out;
}

export function fightTrace(mob, prefix, hp, stamina, mana, level, enemy, seed, equipment) {
  const player = adventurer(hp, stamina, mana, level, equipment);
  const scaled = applyMobPrefix(mobs[mob], keys[prefix]);
  const {out, log} = combat(player, scaled, enemy, seed);
  // Only direct hunts persist integer pools at the end of this fight.
  out[5] = Math.floor(out[5]);
  out[6] = Math.floor(out[6]);
  const [, totalRounds, , , finalHp, finalStamina, finalMana, finalEnemy] = out;

  // Every action carries both resolved IDs, even when the second actor dies.
  // Accumulate full damage across hits and the separate defeat message.
  const rounds = Array.from({length:totalRounds}, () => [0, 0]);
  for (const entry of log) {
    if (!entry.combatantAAction) continue; // regeneration
    const row = rounds[entry.round-1];
    row[entry.actor === 'combatantA' ? 0 : 1] += entry.damage ?? 0;
    row[2] = entry.combatantAHpAfter;
    row[3] = entry.combatantBHpAfter;
    row[4] = Math.floor(entry.combatantAStaminaAfter);
    row[5] = Math.floor(entry.combatantAManaAfter);
    row[6] = Number(entry.combatantAAction === 'defend');
    row[7] = Number(entry.combatantBAction.startsWith('mob_spell_'));
  }
  // A lethal first action is logged before the other actor pays its cost.
  rounds.at(-1).splice(2, 4, finalHp, finalEnemy, finalStamina, finalMana);
  for (const row of rounds) out.push(...row);
  return {out, log};
}
