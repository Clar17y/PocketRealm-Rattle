// Run the pinned auto-resolve transaction with synthetic storage and a
// scripted combat result. All slot parsing, decay, ordering, charging,
// advancement, strategy bookkeeping and promoted counts are game code.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

const files = {
  shared,
  encounter: ['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  helpers: ['apps/api/src/services/combat/helpers.ts',
    'b77ebed743d55dd6ebb4ba87dce277d437f03ad3a75d9fd724551ba0a5feac5b'],
  core: ['apps/api/src/services/encounterSiteCombatCore.ts',
    'd12605d597e509e681385a2201fd556d391ad5920608c98ca63c4b9c52c5f7db'],
  service: ['apps/api/src/services/encounterSiteCombatService.ts',
    '4540203d8769ec6bcc4a3bdf0b792d9cabc362aed8c5f6a3aff1cfd2aa9163eb'],
};

const offline = stub(`
  export const state = {}, Prisma = {}, paginationSchema = {};
  export const prisma = {
    $transaction: run => run(prisma),
    encounterSite: {
      findFirst: () => structuredClone(state.site),
      update: ({data}) => Object.assign(state.site, data),
      deleteMany: () => { state.deleted = true; },
    },
    activityLog: {create: ({data}) => { state.log = data; }},
  };
  export const spendPlayerTurnsTx = (_, id, cost) => state.charges.push(cost);
  export const grantEncounterSiteChestRewardsTx = (_, args) => { state.chest = args; return {overflow:[]}; };
  export const assertCanAct = () => ({currentHp:125, maxHp:125});
  export const getInventoryState = () => ({availableSlots:100});
  const empty = () => [];
  export {empty as assertInZone, empty as splitAndGrantXp, empty as setAllResources,
    empty as deductConsumedPotions, empty as deleteCombatSession,
    empty as degradeEquippedDurabilityByHits, empty as trackEncounterSiteKillProgress};
  const chain = () => z;
  export const z = {object:chain, enum:chain, string:chain, uuid:chain, number:chain,
    int:chain, min:chain, optional:chain, nullable:chain, default:chain};
  const excluded = () => { throw Error('Unexpected service dependency'); };
  export {excluded as degradeEquippedDurability, excluded as grantSkillXp, excluded as pickWeighted,
    excluded as BASE_ACTION_DEFINITIONS, excluded as ALWAYS_AVAILABLE_ACTION_IDS,
    excluded as resolveRaidRound, excluded as buildEncounterRaidMob, excluded as buildPlayerCombatStats,
    excluded as initThreatTable, excluded as applyMobPrefix, excluded as applyMobEventModifiers,
    excluded as preparePlayerForCombat, excluded as applyGuildCombatModifiers,
    excluded as handleCombatDefeat, excluded as templateHasPotionActions, excluded as buildPotionPool,
    excluded as getEquipmentStats, excluded as getPlayerProgressionState, excluded as computeZoneModifiers,
    excluded as getActiveEventsForZone, excluded as getActiveWorldWideEvents, excluded as storePendingLoot,
    excluded as applyEncounterRoleModifiers, excluded as resolveEncounterRoleActionTemplate,
    excluded as clearManualCombatSession, excluded as isManualCombatSessionPersistenceError,
    excluded as startManualEncounterRoom, excluded as resolveManualEncounterRound};
`);

const mask = (mobs, status) => mobs.reduce((bits, mob) =>
  mob.status === status ? bits | (1 << mob.slot) : bits, 0);

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const root = pathToFileURL(resolve(game) + '/');
  const url = key => JSON.stringify(new URL(files[key][0], root).href);
  const aliases = {
    '@pocketrealm/shared': stub(`export * from ${url('shared')}; export * from ${url('encounter')};`),
    '../middleware/errorHandler':errors, './combat/helpers':'helpers',
    './encounterSiteCombatCore':stub(`
      export * from ${url('core')};
      import {markEncounterRoomMobsDefeated as mark} from ${url('core')};
      import {makeEncounterMobId} from ${url('encounter')};
      import {state} from ${JSON.stringify(offline)};
      export function loadRoomMobsAsRaidState(room) {
        const mobs = room.map(m => ({...m, id:makeEncounterMobId(m.slot)}));
        return {mobs, mobXpByEncounterMobId:Object.fromEntries(mobs.map(m => [m.id, 1]))};
      }
      export const buildParticipantForEncounterSite = () => ({attackSkill:'melee'});
      export const handleEncounterDefeat = () => ({});
      export function resolveEncounterRoomCombat(_, mobs) {
        const mobResults = mobs.map((m, i) => ({mobId:m.id, alive:!(state.killed & (1 << i))}));
        return {mobResults, rounds:[], potionsConsumed:[],
          outcome:mobResults.some(m => m.alive) ? 'defeated' : 'cleared'};
      }
      export function markEncounterRoomMobsDefeated(mobs, room, slots) {
        const result = mark(mobs, room, slots);
        state.after = mobs;
        return result;
      }
    `),
  };
  for (const name of ['@pocketrealm/database', 'zod', '../../services/durabilityService',
    '../../services/xpService', '../../utils/routeHelpers.js', '../../utils/pickWeighted.js',
    '@pocketrealm/shared/constants/combatActionDefinitions', '@pocketrealm/game-engine',
    './combatOrchestrationService', '../utils/routeHelpers', './turnBankService', './resourceService',
    './chestService', './inventoryService', './potionService', './equipmentService', './attributesService',
    './worldEventService', './encounterSiteMobRoleService', './pendingLootService', './durabilityService',
    './encounterSiteManualCombat', './encounterSiteProgressService']) aliases[name] = offline;
  const source = pinned(game, files, aliases);
  const {state} = await import(offline);
  const {autoResolveEncounterRoom} = await import(source.urls.service);
  const {applyEncounterSiteDecayInMemory, getNextUnfinishedRoom, getAllAliveMobsInRoom,
    parseEncounterSiteMobs} = await import(source.urls.helpers);
  const {countDefeatedPromotedEncounterRoles} = await import(source.urls.core);
  source.close();

  // Run serially. Both the service read and transaction re-read see one instant.
  return async function advance(slots, [dead, gone, automatic], age, strike) {
    const at = 1700000000000;
    const mobs = slots.map(([room, role], slot) => ({
      room, slot, role:['trash','elite','mini_boss'][role], mobTemplateId:'mob-' + slot,
      status:dead & (1 << slot) ? 'defeated' : gone & (1 << slot) ? 'decayed' : 'alive',
    }));
    const discoveredAt = new Date(at);
    const weather = applyEncounterSiteDecayInMemory(mobs, discoveredAt, new Date(at + age)).mobs;
    const room = getNextUnfinishedRoom(weather, 1) ?? 0;
    const order = getAllAliveMobsInRoom(weather, room).map(m => m.slot);
    const killed = strike & ((1 << order.length) - 1);
    const site = {id:'site', playerId:'player', mobFamily:{}, zone:{}, mobs:{mobs}, discoveredAt,
      currentRoom:getNextUnfinishedRoom(mobs, 1), totalRooms:slots.at(-1)[0],
      roomStrategy:Array.from({length:automatic}, () => ({mode:'auto'}))};
    Object.assign(state, {site, killed, charges:[], deleted:false, chest:null, log:null, after:null});
    const Clock = Date;
    let result;
    try {
      globalThis.Date = class extends Clock {
        constructor(...args) { super(...(args.length ? args : [at + age])); }
      };
      result = await autoResolveEncounterRoom('player', 'site', 'Player');
    } catch (error) {
      if (room || error.code !== 'SITE_DECAYED') throw error;
    } finally {
      globalThis.Date = Clock;
    }
    const plan = [room, order.length, state.charges[0] ?? 0, mask(weather, 'decayed'), mask(weather, 'alive'),
      ...order, ...Array(5 - order.length).fill(0)];
    if (!room) {
      assert.ok(state.deleted && !result && !state.chest);
      assert.deepEqual(state.charges, []);
      return {plan, killed, cleared:0};
    }
    assert.deepEqual(result.initialMobs.map(m => m.slot), order);
    assert.deepEqual(state.charges, [50 * order.length]);
    assert.equal(state.log.result.room, room);
    const cleared = Number(result.outcome !== 'defeated');
    assert.equal(state.log.result.rewards.xp, cleared * order.length);
    const after = state.after;
    const nextRoom = getNextUnfinishedRoom(after, 1);
    assert.equal(result.siteCleared, !nextRoom);
    assert.equal(state.deleted, !nextRoom);
    assert.equal(Boolean(state.chest), !nextRoom);
    const counts = countDefeatedPromotedEncounterRoles(after);
    if (nextRoom) {
      assert.deepEqual(parseEncounterSiteMobs(site.mobs), after);
      assert.equal(result.currentRoom, nextRoom);
    } else {
      assert.deepEqual(state.chest.defeatedPromotedRoleCounts, counts);
    }
    const credit = state.chest?.autoResolvedBonusRooms ?? site.roomStrategy.length;
    assert.equal(credit, automatic + cleared);
    const status = [mask(after, 'defeated'), mask(after, 'decayed'), credit];
    return {plan, killed, cleared, status, roles:[counts.elite ?? 0, counts.mini_boss ?? 0]};
  };
}
