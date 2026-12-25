// Offline room only. The caller supplies living slots and settles the result.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const gameArg = process.argv.indexOf('--game');
const game = gameArg < 0 ? new URL('../../game/', import.meta.url)
  : pathToFileURL(resolve(process.argv[gameArg+1]) + '/');
const combat = 'packages/game-engine/src/combat/';
const files = {
  shared,
  order: ['apps/api/src/services/combat/helpers.ts',
    'b77ebed743d55dd6ebb4ba87dce277d437f03ad3a75d9fd724551ba0a5feac5b'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  core: ['apps/api/src/services/encounterSiteCombatCore.ts',
    'd12605d597e509e681385a2201fd556d391ad5920608c98ca63c4b9c52c5f7db'],
  roles: ['apps/api/src/services/encounterSiteMobRoleService.ts',
    '981c10413627ddeb264f04c7c69c419733dab7d8c9f44c2d2dcc27978b20e498'],
  raid: [combat+'raidRoundResolver.ts',
    '86cfa7dcc6cd145d0e88ea038186db1b8a5e5d0f7537dbc3dd511dff68170bf5'],
  outcome: [combat+'raidRoundResolver/outcomePhases.ts',
    '4eb84e0b04e705282490f14fbdd1d13149c6787d02d1f7a93d2a57d182bebc86'],
  player: [combat+'raidPlayerPhase.ts',
    'debcbdd56f783b2dd473d535b34e904df0a505059f56a7991f82b990ee65df4e'],
  mob: [combat+'raidMobPhase.ts',
    '55ae7cc8696ba72ae56c46da8add406a77865ab83dae2bb0aeb1e044a4ea8719'],
  helpers: [combat+'combatHelpers.ts',
    '8635830e897110f02d8affeb29e894fcd3c5c09f58c3fd947379d5b9a5e3798f'],
  actions: [combat+'actionResolver.ts',
    '8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  conditions: [combat+'conditionEvaluator.ts',
    'b0753b67850dc425ced9f581c23771eee95ccd0fca18a6934b69a35bfa94309b'],
  effects: [combat+'templateEffects.ts',
    '7eaf846d9ba946aad2d4b4f0bcaa22388e392eb5cc018886d85ce29248842ee7'],
  types: [combat+'templateCombatTypes.ts',
    '50c3c1198454383201cc6393df3f3fecffbe175ede5819c985e65b0fb7081fd7'],
  damage: [combat+'damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  threat: [combat+'threatSystem.ts',
    '19e02e441bf768a4e9e1b3c00373c468a4f03f254d1f73b363a4eac8218d9d3a'],
  potions: [combat+'potionSelection.ts',
    'c9b0c8551cbfb6e2b3c098cee46efd9eb29bce8691dfd837308cf22ccc37567b'],
  prefixes: [combat+'mobPrefixes.ts',
    'e938b5682e4b9a084479aff91c9163c913254c979a53106c1d60aa6d66f4c4cd'],
  convert: ['packages/game-engine/src/exploration/encounterRaidMob.ts',
    'f68fa6e514f950c189265cc2a289808f744a9350bdc7c912ee54dec01cae6012'],
  events: ['packages/game-engine/src/events/applyEventModifiers.ts',
    '6eb8d0c0974c111d6836ff448a85c1a7b4e18498ad658e5e517e26b05b047c83'],
  math: ['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  stamina: ['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana: ['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  defs: ['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  boss: ['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  prefixDefs: ['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  encounter: ['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  names: ['packages/shared/src/utils/mobUtils.ts',
    '0d00ac451855954db7f26f8ad27e0d6a704935057347b86fe89c77b79fe46875'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  families: ['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
};

const url = name => JSON.stringify(new URL(files[name][0], game).href);
const exportsFrom = (...names) => names.map(name => 'export * from ' + url(name) + ';').join('\n');
// Only the template query and zone modifiers are needed for room setup. The
// modifiers are neutral except in warriors.
const offline = stub(`
  import {getAllMobTemplates} from ${url('mobs')};
  export const roster = getAllMobTemplates().filter(m => !m.isExpeditionMob);
  export const Prisma = {};
  export const prisma = {mobTemplate: {
    findMany: ({where}) => roster.filter(m => where.id.in.includes(m.id)),
  }};
  export const getActiveEventsForZone = () => [];
  export const getActiveWorldWideEvents = () => [];
  export const neutral = {mobDamageMultiplier:1, mobHpMultiplier:1};
  export const zone = {modifiers:neutral};
  export const computeZoneModifiers = () => zone.modifiers;
  const excluded = () => { throw Error('Unexpected room service dependency'); };
  export {excluded as preparePlayerForCombat, excluded as applyGuildCombatModifiers,
    excluded as handleCombatDefeat, excluded as getInventoryState, excluded as templateHasPotionActions,
    excluded as buildPotionPool, excluded as getEquipmentStats, excluded as getPlayerProgressionState,
    excluded as grantEncounterSiteChestRewardsTx, excluded as storePendingLoot};
`);
// Only the pure site helpers are needed. Skip unrelated route schemas.
const local = stub(`
  const chain = () => z;
  export const z = {object:chain, enum:chain, string:chain, uuid:chain, number:chain,
    int:chain, min:chain, optional:chain, nullable:chain, default:chain};
  export const paginationSchema = {};
  const excluded = () => { throw Error('Unexpected site dependency'); };
  export {excluded as degradeEquippedDurability, excluded as grantSkillXp, excluded as pickWeighted};
`);
const aliases = {
  zod:local, '../../services/durabilityService':local, '../../services/xpService':local,
  '../../utils/routeHelpers.js':local, '../../utils/pickWeighted.js':local,
  './combat/helpers':'order',
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  '../constants/gameConstants':'shared', './ids':'ids', './gameConstants':'shared', '../constants/mobPrefixes':'prefixDefs',
  // Node keeps two unmarked type imports in damageCalculator.
  '@pocketrealm/shared':stub(exportsFrom('shared','encounter','prefixDefs','names') +
    'export const CombatantStats = undefined, MobTemplate = undefined;'),
  '@pocketrealm/shared/constants/combatActionDefinitions':'defs',
  '@pocketrealm/shared/constants/bossTemplateDefinitions':'boss',
  '@pocketrealm/game-engine':stub(exportsFrom('raid','convert','damage','threat','prefixes','events')),
  './encounterSiteMobRoleService':'roles', '../middleware/errorHandler':errors,
  './raidRoundResolver/outcomePhases':'outcome', '../raidMobPhase':'mob',
  './raidPlayerPhase':'player', '../raidPlayerPhase':'player', '../potionSelection':'potions',
  './damageCalculator':'damage', '../damageCalculator':'damage', '../utils/math':'math',
  './combatHelpers':'helpers', '../combatHelpers':'helpers',
  './threatSystem':'threat', '../threatSystem':'threat',
  './actionResolver':'actions', './conditionEvaluator':'conditions',
  // conditionEvaluator uses only isStatDebuff and isMagicDot, re-exported from templateEffects.
  './templateCombatEngine':'effects', './templateCombatTypes':'types',
};
for (const name of ['@pocketrealm/database', './combatOrchestrationService', '../utils/routeHelpers',
  './inventoryService', './potionService', './equipmentService', './attributesService',
  './worldEventService', './chestService', './pendingLootService']) {
  aliases[name] = offline;
}
// Only the style replay loads the original participant preparation services.
if (new URL(import.meta.url).searchParams.has('styles')) {
  const {services} = await import('./styles-gear.mjs');
  for (const name of ['./combatOrchestrationService','./equipmentService','./attributesService','./potionService']) {
    aliases[name] = services;
  }
}
const source = pinned(fileURLToPath(game), files, aliases);
const {neutral, roster, zone} = await import(offline);
const {getAllMobFamilies, getAllMobFamilyMembers} = await import(source.urls.families);
const {getAllMobPrefixes} = await import(source.urls.prefixDefs);
const {SKILL_POINT_CONSTANTS, ENCOUNTER_SITE_CONSTANTS} = await import(source.urls.shared);
const {ALWAYS_AVAILABLE_ACTION_IDS, BASE_ACTION_DEFINITIONS} = await import(source.urls.defs);
const {calculateMaxStamina, calculateStaminaRegenPerRound} = await import(source.urls.stamina);
const {calculateMaxMana, calculateManaRegenPerRound} = await import(source.urls.mana);
const {buildPlayerCombatStats} = await import(source.urls.damage);
const {calculateMaxHp} = await import(source.urls.hp);
const {buildParticipantForEncounterSite, loadRoomMobsAsRaidState, resolveEncounterRoomCombat, countEncounterSiteHits,
  computeDefeatedMobXp} = await import(source.urls.core);
export {buildParticipantForEncounterSite};
const {getAllItemTemplates} = await import(source.urls.items);
const {getAllAliveMobsInRoom} = await import(source.urls.order);
source.close();

const roles = ['trash','elite','mini_boss'];
export function inCombatOrder(party) {
  const slots = party.map((triple, slot) => ({slot, room:1, status:'alive', role:roles[triple[2]]}));
  return getAllAliveMobsInRoom(slots, 1).map(({slot}) => party[slot]);
}

const prefixes = [null, ...getAllMobPrefixes().map(p => p.key)];
const members = getAllMobFamilyMembers();
const families = getAllMobFamilies();
assert.equal(roster.length, 107);
assert.equal(families.length, 19);
assert.equal(new Set(roster.map(m => m.zoneId)).size, 9);
assert.equal(prefixes.length, 11);
assert.equal(ENCOUNTER_SITE_CONSTANTS.AUTO_RESOLVE_MAX_ROUNDS, 100);

// Run the async service loader once per variant. It applies the prefix, neutral
// events, role, family rotation and raid conversion, including the slot IDs.
const variants = new Map();
export const groups = [];
for (const [code, mob] of roster.entries()) {
  const {mobFamilyId} = members.find(m => m.mobTemplateId === mob.id);
  const family = families.find(f => f.id === mobFamilyId);
  groups.push(mob.zoneId + '/' + family.id);
  for (const [key, prefix] of prefixes.entries()) {
    for (const [rank, role] of roles.entries()) {
      const slots = Array.from({length:5}, (_, slot) => ({slot, mobTemplateId:mob.id, prefix, role}));
      const loaded = await loadRoomMobsAsRaidState(slots, mob.zoneId, family.id, family.name);
      assert.equal(loaded.mobs.length, 5);
      variants.set([code,key,rank].join(','), loaded);
    }
  }
}

// Health, damage and XP of one creature for each prefix and role.
export async function warriors(code, modifiers) {
  const mob = roster[code], {mobFamilyId} = members.find(m => m.mobTemplateId === mob.id);
  const slots = prefixes.flatMap((prefix, key) => roles.map((role, rank) =>
    ({slot:key*roles.length+rank, mobTemplateId:mob.id, prefix, role})));
  zone.modifiers = modifiers;
  const loaded = await loadRoomMobsAsRaidState(slots, mob.zoneId, mobFamilyId, null).finally(() => { zone.modifiers = neutral; });
  return loaded.mobs.map(m => [m.maxHp, m.stats.damageMin, m.stats.damageMax, loaded.mobXpByEncounterMobId[m.id]]);
}

// Default participant from buildParticipantForEncounterSite, without guild,
// potion, unlocked action or explicit target lookups.
const template = [{sortOrder:0, actionId:SKILL_POINT_CONSTANTS.DEFAULT_ACTION_ID}];
const actionDefinitions = Object.fromEntries(Object.entries(BASE_ACTION_DEFINITIONS)
  .filter(([id]) => ALWAYS_AVAILABLE_ACTION_IDS.has(id)));
const starter = [5,0,0,0,0,0];
const unarmed = {attack:0, rangedPower:0, magicPower:0, accuracy:0, armor:0, magicDefence:0,
  health:0, dodge:0, critChance:0, critDamage:0};

const items = getAllItemTemplates();
const gear = ['Rat Hide Gloves','Spider Silk Belt','Boar Hide Boots','Boar Tusk Mace']
  .map(name => items.find(item => item.name === name).baseStats);
const kits = Array.from({length:16}, (_, mask) => {
  const stats = {...unarmed};
  for (const [bit, bonuses] of gear.entries()) {
    if (mask & (1 << bit)) {
      for (const [key, n] of Object.entries(bonuses)) stats[key] += n;
    }
  }
  return stats;
});

function check(value, min, max) {
  assert.ok(Number.isInteger(value) && value >= min && value <= max, `Expected ${min}..${max}, got ${value}`);
}

function adventurer(hp, stamina, mana, level, equipment, profile) {
  assert.ok(Array.isArray(profile) && profile.length === 6);
  for (const stat of profile) check(stat, 0, 104);
  const [vitality, strength, dexterity, intelligence, luck, evasion] = profile;
  assert.ok(vitality >= 5 && profile.reduce((sum, stat) => sum + stat, 0) <= 104);
  const attributes = {vitality, strength, dexterity, intelligence, luck, evasion};
  const maxHp = calculateMaxHp({vitalityLevel:vitality, equipmentHealthBonus:equipment.health});
  check(hp, 1, maxHp);
  check(level, 1, 100);
  const maxStamina = calculateMaxStamina({
    meleeLevel:level, rangedLevel:1, evasionLevel:1, equipmentStaminaBonus:0,
  });
  const maxMana = calculateMaxMana({magicLevel:1, equipmentManaBonus:0});
  check(stamina, 0, maxStamina);
  check(mana, 0, maxMana);
  return {
    playerId:'player', username:'Player', targetMobId:null, healTargetPlayerId:null,
    stats:buildPlayerCombatStats(hp, maxHp, {attackStyle:'melee', skillLevel:level, attributes}, equipment),
    template, actionDefinitions, templateRound:1, activeEffects:[], availablePotions:[],
    hp, maxHp, stamina, maxStamina, staminaRegenPerRound:calculateStaminaRegenPerRound(level,1,1),
    mana, maxMana, manaRegenPerRound:calculateManaRegenPerRound(1),
  };
}

export function roomTrace(hp, stamina, mana, level, seed, party, mask = 0, profile = starter,
  equipment = kits[mask], prepared) {
  check(mask, 0, 15);
  const participant = prepared?.participant ?? adventurer(hp, stamina, mana, level, equipment, profile);
  check(seed, 0, 0xffffffff);
  assert.ok(Array.isArray(party));
  check(party.length, 1, 5);
  const mobs = [], xpById = {};
  for (const [slot, triple] of party.entries()) {
    assert.ok(Array.isArray(triple) && triple.length === 3);
    const [code, prefix, role] = triple;
    check(code, 0, roster.length-1);
    check(prefix, 0, 10);
    check(role, 0, 2);
    assert.equal(groups[code], groups[party[0][0]], 'Mixed zones or families');
    const loaded = variants.get(triple.join(','));
    const mob = loaded.mobs[slot];
    mobs.push(structuredClone(mob));
    xpById[mob.id] = loaded.mobXpByEncounterMobId[mob.id];
  }

  const original = Math.random;
  let used = 0, result;
  try {
    Math.random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      used++;
      return seed / 2**32;
    };
    result = resolveEncounterRoomCombat(participant, mobs, undefined, prepared?.attackSkill);
  } finally {
    Math.random = original;
  }

  const {rounds, roundsResolved, mobResults, playerHpAfter, playerStaminaAfter, playerManaAfter} = result;
  const cleared = Number(result.outcome === 'cleared');
  const defeated = new Set(mobResults.filter(m => !m.alive).map(m => m.mobId));
  const killed = mobs.reduce((mask, mob, i) => mask | (defeated.has(mob.id) ? 1 << i : 0), 0);
  const xp = cleared ? computeDefeatedMobXp(defeated, party.map((_, slot) => ({slot})), xpById) : 0;
  const {playerHitsLanded, mobHitsLanded} = countEncounterSiteHits(rounds.map(r => r.log));
  const words = [cleared, roundsResolved, used, seed, Math.floor(playerHpAfter), Math.floor(playerStaminaAfter),
    Math.floor(playerManaAfter), killed, xp, playerHitsLanded, mobHitsLanded];
  assert.equal(rounds.length, roundsResolved);
  for (const {playerState, mobStates} of rounds) {
    words.push(Math.floor(playerState.hp), Math.floor(playerState.stamina), Math.floor(playerState.mana));
    for (const [i, state] of mobStates.entries()) {
      assert.equal(state.slot, i);
      words.push(state.hp);
    }
  }
  return {words, rounds, ...(prepared && {result})};
}

export function room(...args) {
  return roomTrace(...args).words;
}
