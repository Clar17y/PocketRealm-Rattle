// Independent pinned route comparison for exploration estimate vs start.
// Assumptions:
// - Ordinary wild zone (zoneExitChance = 0.001, explorationTiers = null), 100 turns,
//   zero guild tax, same player, no tutorial/tracking, and neutral zone/world events.
// - All DB/Express/service collaborators are faked in-process; no persistence or rewards.
// - startExploration is stopped at processExplorationOutcomes via a unique sentinel.
// - Deterministic tape of 600 draws in [0, 1) drives simulateExploration; Math.random is
//   restored after each simulation and throws on any unexpected draw outside simulation.

import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, stub } from '../inventory/pinned.mjs';
import { constants, engine, getScaledZoneExitChance } from './game.mjs';

const url = path => JSON.stringify(new URL(path, import.meta.url).href);

const sharedStub = stub(`
  import { constants } from ${url('./game.mjs')};
  export const {
    EXPLORATION_CONSTANTS,
    PREMIUM_CONSTANTS,
    EXPLORATION_TRACKING_CONSTANTS,
    RESOURCE_PROSPECTING_CONSTANTS,
  } = constants;
  export const TUTORIAL_STEP_EXPLORE = 'explore';
  export const getUnlockedTiers = () => [1];
  export const getHighestUnlockedTier = () => 1;
  export const getTierName = tier => 'Tier ' + tier;
  export const isPermanentEncounterFamilyRole = () => true;
`);

const engineStub = stub(`
  import { engine, getScaledZoneExitChance as rawScale } from ${url('./game.mjs')};
  export const obs = {
    estimateCalls: [],
    scalingCalls: [],
    simulateCalls: [],
    outcomesArgs: null,
    tape: null,
  };
  export function validateExplorationTurns(turns) {
    return engine.validateExplorationTurns(turns);
  }
  export function getScaledZoneExitChance(baseChance, explorationPercent) {
    const scaled = rawScale(baseChance, explorationPercent);
    obs.scalingCalls.push({ baseChance, explorationPercent, scaled });
    return scaled;
  }
  export function estimateExploration(turns, zoneExitChance = null, rateOptions = 1, hiddenCacheOverride = null) {
    const estimate = engine.estimateExploration(turns, zoneExitChance, rateOptions, hiddenCacheOverride);
    obs.estimateCalls.push({ turns, zoneExitChance, rateOptions, hiddenCacheOverride, estimate });
    return estimate;
  }
  export function simulateExploration(turns, zoneExitChance = null, rateOptions = 1, hiddenCacheOverride = null) {
    if (!obs.tape) throw new Error('Missing deterministic random tape');
    const prevRandom = Math.random;
    let cursor = 0;
    Math.random = () => {
      if (cursor >= obs.tape.length) throw new Error('Random tape exhausted at ' + cursor);
      return obs.tape[cursor++];
    };
    let outcomes;
    try {
      outcomes = engine.simulateExploration(turns, zoneExitChance, rateOptions, hiddenCacheOverride);
    } finally {
      Math.random = prevRandom;
    }
    obs.simulateCalls.push({
      turns,
      zoneExitChance,
      rateOptions,
      hiddenCacheOverride,
      drawsConsumed: cursor,
      outcomes,
    });
    return outcomes;
  }
`);

const local = stub(`
  import { obs } from ${JSON.stringify(engineStub)};
  export const state = {
    playerId: 'player-1',
    username: 'tester',
    zoneId: 'zone-wild-1',
    zoneExitChance: 0.001,
    progressPercent: 50,
    undiscoveredCount: 1,
    hasChampion: false,
    prospectingNodeId: null,
  };
  export const registeredGets = new Map();
  export const stopSentinel = { stop: 'processExplorationOutcomes' };
  export function Router() {
    return {
      get(path, handler) {
        registeredGets.set(path, handler);
      },
    };
  }
  export const asyncHandler = fn => fn;
  const passthrough = { parse: x => x };
  export const estimateQuerySchema = passthrough;
  export const startSchema = passthrough;
  export const getPlayerTaxRate = async () => ({ taxRate: 0 });
  export const calculateEffectiveTurns = (turns, taxRate) => Math.floor(turns * (1 - taxRate));
  export const applyGuildTaxTx = async (_tx, _id, amount) => ({ postTaxAmount: amount });
  export const spendPlayerTurnsTx = async (_tx, _id, amount) => ({ spent: amount });
  export const getHasActivePremiumEntitlement = async () => state.hasChampion;
  export const getActiveZoneModifiers = async () => ({ mobSpawnRateMultiplier: 1 });
  export const getActiveEventsForZone = async () => [];
  export const getActiveWorldWideEvents = async () => [];
  export const computeZoneModifiers = () => ({});
  export const computeSpawnRateModifiers = () => ({ byFamily: new Map(), global: 1 });
  export const checkActivityLockout = async () => {};
  export const assertCanAct = async () => ({ currentHp: 100, maxHp: 100 });
  export const assertInZone = async () => {};
  export const getCachedMobTemplatesByZone = async () => [];
  export const getCachedResourceNodesByZone = async () => [
    { id: 'node-ore-1', skillRequired: 'mining' },
  ];
  export const getCachedZoneMobFamilies = async () => [];
  export const getPlayerProgressionState = async () => ({ attributes: { luck: 0 } });
  export const getEquipmentStats = async () => ({});
  export const getMainHandAttackSkill = async () => 'melee';
  export const preparePlayerForCombat = async () => ({});
  export const getCombatBuffsWithUses = async () => ({ buffs: {}, uses: {} });
  export const getExplorationPercent = async () => ({
    percent: state.progressPercent,
    turnsExplored: state.progressPercent * 10,
    turnsToExplore: 1000,
  });
  export const toGatheringSkillType = skill => skill;
  export const getSkillLevel = async () => 1;
  export const getUndiscoveredNeighborZones = async () =>
    Array.from({ length: state.undiscoveredCount }, (_, i) => ({
      id: 'neighbor-' + (i + 1),
      name: 'Neighbor ' + (i + 1),
    }));
  export const checkAndSpawnEvents = async () => {};
  export const getIo = () => null;
  export const logger = { error() {} };
  export const routeJson = x => x;
  export const processExplorationOutcomes = async (_ctx, outcomes) => {
    obs.outcomesArgs = outcomes;
    throw stopSentinel;
  };
  const unexpected = name => () => {
    throw new Error('Unexpected unmocked/post-outcome service call: ' + name);
  };
  export const buildTrackableMobFamiliesByZone = unexpected('buildTrackableMobFamiliesByZone');
  export const deductConsumedPotions = unexpected('deductConsumedPotions');
  export const setAllResources = unexpected('setAllResources');
  export const addExplorationTurns = unexpected('addExplorationTurns');
  export const calculateExplorationPercent = unexpected('calculateExplorationPercent');
  export const discoverZone = unexpected('discoverZone');
  export const broadcastZoneDiscoveryActivity = unexpected('broadcastZoneDiscoveryActivity');
  export const refundPlayerTurns = unexpected('refundPlayerTurns');
  export const persistExplorationResults = unexpected('persistExplorationResults');
  export const trackAchievements = unexpected('trackAchievements');
  export const trackProgress = unexpected('trackProgress');
  export const buildStateUpdates = unexpected('buildStateUpdates');
  export const mergeLootIntoStateUpdates = unexpected('mergeLootIntoStateUpdates');
  export const taxInfoFromResult = unexpected('taxInfoFromResult');
`);

const aliases = {
  '@pocketrealm/database': database,
  '@pocketrealm/shared': sharedStub,
  '@pocketrealm/game-engine': engineStub,
  express: local,
  '../../middleware/errorHandler': errors,
  '../../utils/asyncHandler': local,
  '../../utils/routeHelpers.js': local,
  '../../utils/routeServiceResponse': local,
  './helpers': local,
  '../../services/exploration/helpers': local,
  '../../socket': local,
  '../../logger': local,
};
for (const key of [
  'guildTaxService',
  'worldEventService',
  'premiumEntitlement',
  'turnBankService',
  'progressService',
  'resourceService',
  'resourceProspectingService',
  'combatOrchestrationService',
  'equipmentService',
  'attributesService',
  'zoneDiscoveryService',
  'zoneExplorationService',
  'eventSchedulerService',
  'chatActivityService',
  'potionService',
  'buffService',
  'combatStatsService',
  'expeditionLockoutService',
  'stateUpdateHelpers',
  'staticDataCacheService',
  'explorationTrackingService',
  'explorationOutcomeService',
  'explorationPersistenceService',
]) {
  aliases['../../services/' + key] = local;
}

const source = pinned(
  fileURLToPath(new URL('../game/', import.meta.url)),
  {
    estimate: [
      'apps/api/src/routes/exploration/estimate.ts',
      '73de96729b1030b96855b4ef7772f6d8437957ea32de1f35cb5f2c7c614d0bf5',
    ],
    start: [
      'apps/api/src/services/exploration/startRouteService.ts',
      'c6436ee644589f0fc9eb6b5f37e984d08a2b13625bf05153af12187cf7200765',
    ],
  },
  aliases,
);

await import(source.urls.estimate);
const { startExploration } = await import(source.urls.start);
const { prisma } = await import(database);
const { obs } = await import(engineStub);
const { state, registeredGets, stopSentinel: stubSentinel } = await import(local);
source.close();

// Bind our local sentinel check by identity.
const getEstimate = registeredGets.get('/estimate');
assert.equal(typeof getEstimate, 'function');

Object.assign(prisma, {
  playerZoneDiscovery: {
    findUnique: async () => ({ zoneId: state.zoneId }),
  },
  player: {
    findUnique: async () => ({ tutorialStep: null }),
  },
  zone: {
    findUnique: async () => ({
      id: state.zoneId,
      name: 'Wilds',
      difficulty: 1,
      zoneType: 'wild',
      zoneExitChance: state.zoneExitChance,
      explorationTiers: null,
    }),
  },
  zoneConnection: {
    findMany: async () =>
      Array.from({ length: state.undiscoveredCount }, (_, i) => ({
        toId: 'neighbor-' + (i + 1),
        explorationThreshold: 0,
      })),
  },
  $transaction: async cb => cb({}),
});

// Fixed 600-draw tape (6 slots/turn * 100 turns).
// Turn 1 slots: [ambush=0.5, site=0.001, resource=0.001, cache=0.00021, exit=0.004, event=0.00005].
// All remaining turns use 0.5 (no triggers).
const fixedTape = Array(600).fill(0.5);
fixedTape.splice(0, 6, 0.5, 0.001, 0.001, 0.00021, 0.004, 0.00005);

async function runCase(name, overrides) {
  Object.assign(state, {
    progressPercent: 50,
    undiscoveredCount: 1,
    hasChampion: false,
    prospectingNodeId: null,
    ...overrides,
  });

  obs.estimateCalls.length = 0;
  obs.scalingCalls.length = 0;
  obs.simulateCalls.length = 0;
  obs.outcomesArgs = null;
  obs.tape = fixedTape;

  const origRandom = Math.random;
  Math.random = () => {
    throw new Error('Unexpected Math.random call outside simulateExploration');
  };

  let estimatePayload = null;
  try {
    await getEstimate(
      { query: { turns: 100, zoneId: state.zoneId }, player: { playerId: state.playerId } },
      { json(payload) { estimatePayload = payload; } },
    );

    let caught = null;
    try {
      await startExploration({
        player: { playerId: state.playerId, username: state.username },
        body: {
          zoneId: state.zoneId,
          turns: 100,
          ...(state.prospectingNodeId ? { prospectingResourceNodeId: state.prospectingNodeId } : {}),
        },
      });
      throw new Error('Expected startExploration to stop at processExplorationOutcomes');
    } catch (err) {
      if (err !== stubSentinel) throw err;
      caught = err;
    }
    assert.equal(caught, stubSentinel);
  } finally {
    Math.random = origRandom;
    obs.tape = null;
  }

  assert.equal(obs.estimateCalls.length, 1);
  assert.equal(obs.simulateCalls.length, 1);

  const estCall = obs.estimateCalls[0];
  const simCall = obs.simulateCalls[0];
  assert.equal(obs.outcomesArgs, simCall.outcomes);
  assert.equal(estCall.turns, 100);
  assert.equal(simCall.turns, 100);
  assert.equal(estCall.zoneExitChance, state.zoneExitChance);
  assert.deepEqual(estCall.estimate, estimatePayload.estimate);
  assert.equal(obs.scalingCalls.length, Number(state.undiscoveredCount > 0));
  const scaleCall = obs.scalingCalls[0] ?? null;

  const actualPerRequest = engine.estimateExploration(
    simCall.turns,
    simCall.zoneExitChance,
    simCall.rateOptions,
    simCall.hiddenCacheOverride,
  );

  return {
    name,
    inputs: {
      turns: 100,
      zoneExitChance: state.zoneExitChance,
      progressPercent: state.progressPercent,
      undiscoveredNeighbors: state.undiscoveredCount,
      hasChampion: state.hasChampion,
      prospecting: Boolean(state.prospectingNodeId),
    },
    estimate: {
      zoneExitInput: estCall.zoneExitChance,
      rateOptions: estCall.rateOptions,
      hiddenCacheOverride: estCall.hiddenCacheOverride,
      zoneExitChance: estimatePayload.estimate.zoneExitChance,
      encounterSiteChance: estimatePayload.estimate.encounterSiteChance,
      resourceNodeChance: estimatePayload.estimate.resourceNodeChance,
      hiddenCacheChance: estimatePayload.estimate.hiddenCacheChance,
    },
    start: {
      scaledExitCall: scaleCall,
      zoneExitInput: simCall.zoneExitChance,
      rateOptions: simCall.rateOptions,
      actualZoneExitChance: actualPerRequest.zoneExitChance,
      actualEncounterSiteChance: actualPerRequest.encounterSiteChance,
      actualResourceNodeChance: actualPerRequest.resourceNodeChance,
      actualHiddenCacheChance: actualPerRequest.hiddenCacheChance,
      drawsConsumed: simCall.drawsConsumed,
      exitDiscovered: simCall.outcomes.some(o => o.type === 'zone_exit'),
      outcomes: simCall.outcomes,
    },
  };
}

const cases = [
  await runCase('progress_50_undiscovered', { progressPercent: 50, undiscoveredCount: 1 }),
  await runCase('progress_75_undiscovered', { progressPercent: 75, undiscoveredCount: 1 }),
  await runCase('progress_100_undiscovered', { progressPercent: 100, undiscoveredCount: 1 }),
  await runCase('progress_100_none', { progressPercent: 100, undiscoveredCount: 0 }),
  await runCase('prospecting', { progressPercent: 50, undiscoveredCount: 1, prospectingNodeId: 'node-ore-1' }),
  await runCase('champion', { progressPercent: 50, undiscoveredCount: 1, hasChampion: true }),
];

// Deterministic behavioral assertions across cases.
const byName = Object.fromEntries(cases.map(c => [c.name, c]));
assert.equal(byName.progress_50_undiscovered.start.zoneExitInput, 0.001);
assert.equal(byName.progress_50_undiscovered.start.exitDiscovered, false);
assert.equal(byName.progress_50_undiscovered.start.drawsConsumed, 501);

assert.equal(byName.progress_75_undiscovered.start.zoneExitInput, getScaledZoneExitChance(0.001, 75));
assert.equal(byName.progress_75_undiscovered.start.exitDiscovered, true);
assert.equal(byName.progress_75_undiscovered.start.drawsConsumed, 402);

assert.equal(byName.progress_100_undiscovered.start.zoneExitInput, 0.02);
assert.equal(byName.progress_100_undiscovered.start.exitDiscovered, true);
assert.equal(byName.progress_100_undiscovered.start.drawsConsumed, 402);

assert.equal(byName.progress_100_none.start.scaledExitCall, null);
assert.equal(byName.progress_100_none.start.zoneExitInput, null);
assert.equal(byName.progress_100_none.start.actualZoneExitChance, 0);
assert.equal(byName.progress_100_none.start.exitDiscovered, false);
assert.equal(byName.progress_100_none.start.drawsConsumed, 500);
assert.equal(byName.progress_100_none.estimate.zoneExitInput, 0.001);

assert.equal(
  byName.prospecting.start.rateOptions.resourceNodeRateMultiplier,
  constants.RESOURCE_PROSPECTING_CONSTANTS.RESOURCE_NODE_RATE_MULTIPLIER,
);
assert.equal(
  byName.prospecting.start.rateOptions.encounterSiteRateMultiplier,
  constants.RESOURCE_PROSPECTING_CONSTANTS.ENCOUNTER_SITE_RATE_MULTIPLIER,
);
assert.deepEqual(
  byName.prospecting.start.outcomes.map(o => o.type),
  ['resource_node', 'event_discovery'],
);
assert.deepEqual(
  byName.champion.start.outcomes.map(o => o.type),
  ['encounter_site', 'hidden_cache', 'event_discovery'],
);
assert.equal(
  byName.champion.estimate.hiddenCacheOverride,
  constants.EXPLORATION_CONSTANTS.HIDDEN_CACHE_CHANCE * constants.PREMIUM_CONSTANTS.BONUS_MULTIPLIER,
);
assert.equal(
  byName.champion.start.rateOptions.hiddenCacheChanceOverride,
  byName.champion.estimate.hiddenCacheOverride,
);

const output = {
  zoneExitChance: 0.001,
  turns: 100,
  taxRate: 0,
  tapeLength: fixedTape.length,
  turn1Tape: fixedTape.slice(0, 6),
  cases,
};

console.log(JSON.stringify(output, null, 2));
