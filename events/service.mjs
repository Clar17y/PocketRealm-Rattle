// No actual storage, XP service, buffs, clock-based decay or item writes.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, shared, stub } from '../inventory/pinned.mjs';
import { project } from './game.mjs';

const url = path => JSON.stringify(new URL(path, import.meta.url).href);
const player = ['packages/shared/src/types/player.types.ts',
  'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'];
const types = stub(`export * from ${url('../game/' + shared[0])}; export * from ${url('../game/' + player[0])};`);
const local = stub(`
  import {engine} from ${url('./game.mjs')};
  export const {computeEventTurnCost} = engine;
  export const state = {};
  const chain = () => z;
  export const z = { string: chain, uuid: chain, optional: chain, trim: chain, toLowerCase: chain,
    regex: chain, max: chain, refine: chain, number: chain, int: chain, positive: chain,
    object: chain, parse: x => x };
  export const paginationSchema = {};
  export const routeJson = x => x;
  export const serializeXpGrant = x => x;
  export const createActivityLog = async x => ({id: 'log'});
  export const grantSkillXp = async (_id, _skill, raw) => ({raw});
  export const spendPlayerTurnsTx = async (tx, id, turns) => tx.spend(id, turns);
  export const addStackableItemTx = async (tx, id, template, amount) => tx.add(id, template, amount);
  export const getSkillLevel = async () => state.level;
  export const getPlayerGuildModifiers = async () => ({gatheringYield: state.bonus / 100});
  export const getHasActivePremiumEntitlement = async () => Boolean(state.champion);
  export const getBuffValue = async () => 0;
  export const getPlayerTaxRateTx = async () => ({taxRate: 0});
  export const calculateInflatedCost = x => x;
  export const calculateEffectiveTurns = x => x;
  export const applyGuildTaxTx = async () => null;
  export const taxInfoFromResult = () => null;
  export const fetchInventoryMeta = async () => ({inventoryUsedSlots: 1});
  export const assertNotRecovering = async () => ({isRecovering: false});
  const empty = async () => [];
  export {empty as fetchItemDTOs, empty as fetchSkillDTOs, empty as fetchCharacterProgression,
    empty as fetchResourceState, empty as fetchMaterialTotals, empty as trackProgress,
    empty as checkActivityLockout, empty as trackAchievements};
  const excluded = () => {throw Error('Unexpected dependency');};
  export {excluded as getInventoryState, excluded as assertNotOverEncumbered,
    excluded as buildPagination, excluded as getEquipmentStats, excluded as rollGemCritBatch,
    excluded as consumeBuffStandalone};
`);
const aliases = {
  '@pocketrealm/database': database, '@pocketrealm/shared': types, '@pocketrealm/game-engine': local,
  '../middleware/errorHandler': errors, zod: local,
  './gatheringResult': 'details',
  '../services/worldEventService': stub(`import {world} from ${url('./game.mjs')};
    export const {computeZoneModifiers, computeEventSummaries, getActiveEventsForZone,
      getActiveWorldWideEvents, getEventModifiersForEntity} = world;`),
};
for (const key of ['activityLogService', 'turnBankService', 'inventoryService', 'xpService',
  'combatStatsService.js', 'equipmentService.js', 'stateUpdateHelpers.js', 'guildTaxService',
  'guildUpgradeService', 'buffService', 'premiumEntitlement', 'progressService', 'expeditionLockoutService']) {
  aliases['../services/' + key] = local;
}
aliases['../utils/routeHelpers.js'] = aliases['../utils/routeServiceResponse'] = local;
const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared, player,
  details: ['apps/api/src/services/gatheringResult.ts',
    'adf042e569ba22cde61fa261c09362834b3433480065d36eebc39365b5f4f2b3'],
  service: ['apps/api/src/services/gatheringRouteService.ts',
    'ae6d3b595659f734318fc3d4af3b4bb275a18afa32261fa58bab176c1e95383a'],
}, aliases);
const {mineResourceNode} = await import(source.urls.service);
const {prisma} = await import(database);
const {state} = await import(local);
source.close();

const playerId = 'player', nodeId = 'node';
const node = { id: 'source', zoneId: 'zone', zone: {name: 'zone'}, resourceType: 'ore',
  skillRequired: 'mining', levelRequired: 1 };
const date = new Date(0);
prisma.worldEvent = {
  findMany: async ({where}) => (where.zoneId ? state.zone : state.world).map((e, i) => ({
    id: String(i), type: 'resource', status: 'active', zoneId: where.zoneId,
    startedAt: date, expiresAt: null, title: e.effectType, ...e,
  })),
};
prisma.playerResourceNode = {
  findUnique: async () => ({
    id: nodeId, playerId, resourceNode: { ...node, baseYield: state.base },
    remainingCapacity: state.capacity, decayedCapacity: 0, discoveredAt: new Date(8_000_000_000_000),
  }),
};
prisma.item = { findFirst: async () => ({id: 'existing'}) };
prisma.itemTemplate = {
  findMany: async () => [{ name: 'Ore', id: 'ore' }],
  findFirst: async () => null,
};
prisma.$transaction = async callback => {
  const change = (where, left) => {
    assert.deepEqual(where, { id: nodeId, playerId, remainingCapacity: state.capacity, decayedCapacity: 0 });
    assert.equal(state.steps, 'spend');
    state.steps += left ? '-update' : '-delete';
    state.left = left;
    return {count: state.conflict ? 0 : 1};
  };
  return callback({
    player: { findUnique: async () => ({currentZoneId: 'zone'}) },
    async spend(id, cost) {
      assert.equal(id, playerId);
      assert.equal(state.steps, '');
      state.steps = 'spend';
      return { spent: cost };
    },
    playerResourceNode: {
      deleteMany: async ({where}) => change(where, 0),
      updateMany: async ({where, data}) => change(where, data.remainingCapacity),
    },
    async add(id, template, amount) {
      assert.equal(id, playerId);
      assert.equal(template, 'ore');
      assert.ok(state.steps === 'spend-delete' || state.steps === 'spend-update');
      state.amount = amount;
      state.steps += '-stack';
      return {itemId: 'existing'};
    },
  });
};

// Serialized synthetic requests. All fixture turns are already post-tax.
export async function gather(request) {
  Object.assign(state, {base: 1, level: 1, bonus: 0, champion: 0, zone: [], world: [], conflict: false,
    ...request, steps: '', left: null, amount: null});
  const {turns, capacity, base, level, bonus, champion, zone, world} = state;
  const unit = base*((1 + (level-1)*0.1)*(1 + bonus/100)*(champion ? 1.1 : 1));
  let multiplier = 1;
  for (const e of [...zone, ...world]) {
    if (e.targetResource && e.targetResource !== 'ore') continue;
    if (e.effectType === 'yield_up') multiplier *= 1 + e.effectValue;
    if (e.effectType === 'yield_down') multiplier *= Math.max(0.1, 1-e.effectValue);
  }
  const inputs = [turns, capacity, unit, multiplier];
  let answer;
  try {
    answer = await mineResourceNode({player: {playerId}, body: {playerNodeId: nodeId, turns}});
  } catch (err) {
    if (state.conflict && err.code === 'NODE_STATE_CHANGED') {
      assert.equal(state.amount, null);
      return { error: err.code, steps: state.steps };
    }
    if (err.code !== 'INSUFFICIENT_TURNS') throw err;
    const result = project(...inputs);
    assert.equal(result[2], 0);
    assert.equal(state.steps, '');
    return { inputs, result, error: err.code };
  }
  const {yieldBreakdown: y, results: r} = answer;
  assert.equal(y.eventModifier, multiplier);
  assert.equal(base*r.totalMultiplier, unit);
  assert.equal(state.left, answer.node.remainingCapacity);
  assert.equal(state.amount, r.totalYield);
  const result = [y.turnCostPerAction, r.actions, 1, answer.turns.spent, y.unclampedRawYield, y.rawTotalYield,
    r.totalYield, answer.node.remainingCapacity, Math.max(0, r.totalYield-capacity), Number(answer.node.nodeDepleted)];
  assert.deepEqual(result, project(...inputs));
  return { inputs, result, capacityLimited: r.capacityLimited, steps: state.steps, title: y.eventTitle };
}
