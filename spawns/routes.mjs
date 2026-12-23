// Pinned route comparison: direct zone combat (startZoneCombat) vs exploration ambush (processAmbushOutcome).
// Simulation limits:
// - Uses synthetic mocked collaborators and in-memory mob/zone fixtures; no database, Express, network, or combat.
// - Exercises each route only up to toMobTemplate, stopping via unique sentinel error before downstream combat.
// - Direct target ID is omitted; tutorial, tracking, event modifiers, and family weight adjustments are disabled.
// - rollMobPrefix is stubbed to null without consuming Math.random so drawCount reflects only tier bleedthrough and pickWeighted.

import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, revision, stub } from '../inventory/pinned.mjs';

const gameUrl = JSON.stringify(new URL('./game.mjs', import.meta.url).href);

const local = stub(`
  import {
    filterAndWeightMobsByTier,
    selectTierWithBleedthrough as origSelectTierWithBleedthrough,
    pickWeighted as origPickWeighted,
    constants,
  } from ${gameUrl};

  export {filterAndWeightMobsByTier};
  export const { COMBAT_CONSTANTS, DURABILITY_CONSTANTS, ZONE_EXPLORATION_CONSTANTS } = constants;
  export const STOP = new Error('STOP_AT_TO_MOB_TEMPLATE');
  export const state = {
    progress: 0,
    zoneTiers: null,
    mobs: [],
    captured: null,
  };

  export function resetCaptured() {
    state.captured = {
      tierArg: null,
      displacedTier: null,
      candidateIds: [],
      weights: [],
      chosenMobId: null,
      toMobTemplateArg: null,
    };
  }

  export function selectTierWithBleedthrough(selectedTier, zoneTiers, rng) {
    state.captured.tierArg = selectedTier;
    if (zoneTiers !== state.zoneTiers) throw new Error("Unexpected tier configuration");
    const result = origSelectTierWithBleedthrough(selectedTier, zoneTiers, rng);
    state.captured.displacedTier = result;
    return result;
  }

  export function pickWeighted(items, getWeight) {
    state.captured.candidateIds = items.map((m) => m.id);
    state.captured.weights = items.map((m) => getWeight(m));
    const chosen = origPickWeighted(items, getWeight);
    state.captured.chosenMobId = chosen ? chosen.id : null;
    return chosen;
  }

  // Source: apps/api/src/services/exploration/helpers.ts (49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31)
  export function explorationPickWeighted(items, weightKey, defaultWeight = 100) {
    return pickWeighted(items, (item) => {
      const value = item[weightKey];
      return typeof value === 'number' && Number.isFinite(value) ? value : defaultWeight;
    });
  }

  // Source: apps/api/src/services/explorationTrackingService.ts (49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31)
  export function applyTrackedFamilyWeightBias(items, trackedFamilyId) {
    if (!trackedFamilyId) return items;
    throw new Error('Unexpected trackedFamilyId');
  }

  export function toMobTemplate(mob) {
    state.captured.toMobTemplateArg = mob;
    throw STOP;
  }

  export const startSchema = { parse: (x) => x };
  export const checkActivityLockout = async () => {};
  export const assertCanAct = async () => ({ currentHp: 100, maxHp: 100 });
  export const assertInZone = async () => {};
  export const getExplorationPercent = async () => ({ percent: state.progress });
  export const getCachedMobTemplatesByZone = async () => state.mobs;
  export const rollMobPrefix = () => null;

  const fail = (name) => () => { throw new Error('Unexpected call: ' + name); };
  export const logger = { info: fail('logger.info'), warn: fail('logger.warn'), error: fail('logger.error') };
  export const applyMobEventModifiers = fail('applyMobEventModifiers');
  export const applyMobPrefix = fail('applyMobPrefix');
  export const buildPlayerCombatStats = fail('buildPlayerCombatStats');
  export const runTemplateCombat = fail('runTemplateCombat');
  export const mobToTemplateCombatant = fail('mobToTemplateCombatant');
  export const calculateFleeResult = fail('calculateFleeResult');
  export const rollNormalExplorationMobRole = fail('rollNormalExplorationMobRole');
  export const formatEncounterMobDisplayName = fail('formatEncounterMobDisplayName');
  export const createActivityLog = fail('createActivityLog');
  export const broadcastRareLootActivity = fail('broadcastRareLootActivity');
  export const enrichLootWithNames = fail('enrichLootWithNames');
  export const spendPlayerTurnsTx = fail('spendPlayerTurnsTx');
  export const degradeEquippedDurability = fail('degradeEquippedDurability');
  export const resolveExplorationDurabilityMultiplier = fail('resolveExplorationDurabilityMultiplier');
  export const setAllResources = fail('setAllResources');
  export const computeZoneModifiers = fail('computeZoneModifiers');
  export const computeEventSummaries = fail('computeEventSummaries');
  export const getActiveEventsForZone = fail('getActiveEventsForZone');
  export const getActiveWorldWideEvents = fail('getActiveWorldWideEvents');
  export const filterEventModifiers = fail('filterEventModifiers');
  export const routeJson = fail('routeJson');
  export const persistMobHp = fail('persistMobHp');
  export const checkPersistedMobReencounter = fail('checkPersistedMobReencounter');
  export const removePersistedMob = fail('removePersistedMob');
  export const deductConsumedPotions = fail('deductConsumedPotions');
  export const incrementStats = fail('incrementStats');
  export const mapTemplateCombatLog = fail('mapTemplateCombatLog');
  export const serializeXpGrant = fail('serializeXpGrant');
  export const trackAchievements = fail('trackAchievements');
  export const handleCombatDefeat = fail('handleCombatDefeat');
  export const buildPveCombatOptions = fail('buildPveCombatOptions');
  export const calculateFleeWithGold = fail('calculateFleeWithGold');
  export const getCombatBuffs = fail('getCombatBuffs');
  export const applyCombatBuffs = fail('applyCombatBuffs');
  export const consumeCombatBuffs = fail('consumeCombatBuffs');
  export const buildCombatBuffBadges = fail('buildCombatBuffBadges');
  export const consumeBuffChargesPerMob = fail('consumeBuffChargesPerMob');
  export const preparePlayerForCombat = fail('preparePlayerForCombat');
  export const buildPlayerTemplateCombatant = fail('buildPlayerTemplateCombatant');
  export const applyGuildCombatModifiers = fail('applyGuildCombatModifiers');
  export const processCombatVictoryRewards = fail('processCombatVictoryRewards');
  export const buildCombatLogResult = fail('buildCombatLogResult');
  export const buildStateUpdates = fail('buildStateUpdates');
  export const fetchItemDTOs = fail('fetchItemDTOs');
  export const fetchMaterialTotals = fail('fetchMaterialTotals');
  export const setHp = fail('setHp');
  export const enterRecoveringState = fail('enterRecoveringState');
  export const respawnToHomeTown = fail('respawnToHomeTown');
  export const applyEncounterRoleModifiers = fail('applyEncounterRoleModifiers');
`);

const explorationHelpers = stub(`
  export {
    explorationPickWeighted as pickWeighted,
    applyTrackedFamilyWeightBias,
  } from ${JSON.stringify(local)};
`);

const aliases = {
  '@pocketrealm/database': database,
  '@pocketrealm/game-engine': local,
  '@pocketrealm/shared': local,
  '../../middleware/errorHandler': errors,
  '../../utils/routeHelpers.js': local,
  '../../logger': local,
  './helpers': local,
  '../exploration/helpers': explorationHelpers,
  '../explorationTrackingService': local,
};

for (const key of [
  'activityLogService', 'chatActivityService', 'lootService', 'turnBankService',
  'durabilityService', 'resourceService', 'worldEventService', 'persistedMobService',
  'potionService', 'zoneExplorationService', 'statsService', 'combatLogMapper',
  'buffService', 'combatOrchestrationService', 'expeditionLockoutService',
  'stateUpdateHelpers.js', 'staticDataCacheService',
]) {
  aliases['../../services/' + key] = local;
}
aliases['../../utils/routeServiceResponse'] = local;

for (const key of [
  'buffService', 'chatActivityService', 'combatOrchestrationService', 'combatLogMapper',
  'durabilityService', 'lootService', 'hpService', 'persistedMobService',
  'zoneDiscoveryService', 'worldEventService', 'encounterSiteMobRoleService',
]) {
  aliases['../' + key] = local;
}

const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  startRouteService: [
    'apps/api/src/services/combat/startRouteService.ts',
    'f7766d986bd3009efb4686202aae79fea056c8214fa697b7a05ba15be968a10b',
  ],
  ambush: [
    'apps/api/src/services/explorationOutcome/ambush.ts',
    '2d4cc429d6d94930240a7bb042130d0d500d98be8d8c8670434734c012cd1d00',
  ],
}, aliases);

const { startZoneCombat } = await import(source.urls.startRouteService);
const { processAmbushOutcome } = await import(source.urls.ambush);
const { prisma } = await import(database);
const { state, STOP, resetCaptured } = await import(local);
source.close();

prisma.zone = {
  findUnique: async ({ where }) => {
    assert.equal(where.id, 'zone-1');
    return { id: 'zone-1', explorationTiers: state.zoneTiers };
  },
};
prisma.mobTemplate = {
  findUnique: () => { throw new Error('Unexpected call: prisma.mobTemplate.findUnique'); },
};

async function withRolls(rolls, fn) {
  const originalRandom = Math.random;
  let drawCount = 0;
  Math.random = () => {
    if (drawCount >= rolls.length) {
      throw new Error(`Unexpected random draw #${drawCount + 1}`);
    }
    return rolls[drawCount++];
  };
  try {
    await fn();
    return drawCount;
  } finally {
    Math.random = originalRandom;
  }
}

function makeMob(id, explorationTier, encounterWeight = 100) {
  return { id, name: id, zoneId: 'zone-1', explorationTier, encounterWeight };
}

async function runDirectCombat({ progress, zoneTiers, mobs, rolls }) {
  state.progress = progress;
  state.zoneTiers = zoneTiers;
  state.mobs = mobs;
  resetCaptured();

  const drawCount = await withRolls(rolls, async () => {
    try {
      await startZoneCombat({
        player: { playerId: 'player-1', username: 'player' },
        body: { zoneId: 'zone-1' },
      });
      throw new Error('Expected startZoneCombat to stop at toMobTemplate');
    } catch (err) {
      if (err !== STOP) throw err;
    }
  });
  return selection('toMobTemplate', drawCount);
}

function selection(stoppedAt, drawCount) {
  const c = state.captured;
  if (stoppedAt === 'toMobTemplate') {
    assert.equal(c.toMobTemplateArg.id, c.chosenMobId);
  } else {
    assert.equal(c.toMobTemplateArg, null);
    assert.equal(c.chosenMobId, null);
    assert.equal(drawCount, 0);
  }
  const { tierArg, displacedTier, candidateIds, weights, chosenMobId } = c;
  return { tierArg, displacedTier, candidateIds, weights, drawCount, chosenMobId, stoppedAt };
}

async function runAmbush({ progress, zoneTiers, selectedTier, mobs, rolls }) {
  state.progress = progress;
  state.zoneTiers = zoneTiers;
  state.mobs = mobs;
  resetCaptured();

  let stoppedAt = null;
  const drawCount = await withRolls(rolls, async () => {
    try {
      const outcome = await processAmbushOutcome({
        ctx: {
          playerId: 'player-1',
          username: 'player',
          zoneId: 'zone-1',
          zone: { id: 'zone-1' },
          hpState: { currentHp: 100, maxHp: 100 },
          combatPrep: {},
          combatBuffs: { damageBoost: 0, defenceBoost: 0 },
          progression: { attributes: {} },
          equipmentStats: {},
          mobTemplates: mobs,
          zoneFamilies: [],
          zoneTiers,
          selectedTier,
          explorationProgress: { percent: progress },
          spawnMods: { global: 1, byFamily: new Map() },
          trackingFamilyId: null,
          cachedZoneEvents: [],
          cachedWorldEvents: [],
          isTutorialExplore: false,
          mobToFamilyMap: new Map(),
          zoneModifiers: {},
        },
        outcome: {},
        currentHp: 100,
        currentStamina: 100,
        currentMana: 100,
        buffUsesLeft: { damage: 0, defence: 0, durability: 0 },
        potionPool: [],
        events: [],
        pendingCombatLogs: [],
        allPotionsConsumed: [],
        ambushPendingLootSessionIds: [],
        allNewItemIds: [],
        allUpdatedItemIds: [],
        allQuestProgress: [],
      });
      assert.equal(outcome.aborted, false);
      stoppedAt = 'emptyEligible';
    } catch (err) {
      if (err !== STOP) throw err;
      stoppedAt = 'toMobTemplate';
    }
  });

  return selection(stoppedAt, drawCount);
}

const savedRandom = Math.random;
const equalTierMobs = [makeMob('m1', 1), makeMob('m2', 2), makeMob('m3', 3), makeMob('m4', 4)];

async function compare(mobs, rolls, zoneTiers, selectedTier, target, direct, ambush) {
  const args = { progress:0, zoneTiers, selectedTier, rolls };
  const directCombat = await runDirectCombat({...args,mobs});
  const encountered = await runAmbush({...args,mobs});
  for (const [found, [ids, weights, chosen]] of [[directCombat,direct],[encountered,ambush]]) {
    assert.equal(found.tierArg, selectedTier);
    assert.equal(found.displacedTier, target);
    assert.deepEqual(found.candidateIds, ids);
    assert.deepEqual(found.weights, weights);
    assert.equal(found.drawCount, 2);
    assert.equal(found.chosenMobId, chosen);
  }
  return {...args,directCombat,ambush:encountered};
}

const only = id => [[id],[100],id];
const lockedHigherTier095 = await compare(equalTierMobs,[0.95,0.5],null,1,3,only('m3'),only('m1'));
const lockedHigherTier080 = await compare(equalTierMobs,[0.8,0.5],null,1,2,only('m2'),only('m1'));
const configuredHoles = await compare([makeMob('m1',1),makeMob('m2',2)], [0.15,0.1],
  {'1':0,'2':0,'4':0},4,3,[['m1','m2'],[100,200],'m1'],only('m2'));
const zero = [['z0','z1'],[0,100],'z0'];
const zeroDraw = await compare([makeMob('z0',1,0),makeMob('z1',1,100)],[0.5,0],null,1,1,zero,zero);

const emptyEligibleAmbush = {
  progress: 0,
  zoneTiers: null,
  selectedTier: 1,
  rolls: [],
  ambush: await runAmbush({ progress: 0, zoneTiers: null, selectedTier: 1, mobs: [makeMob('m2', 2)], rolls: [] }),
};
assert.equal(emptyEligibleAmbush.ambush.tierArg, null);
assert.equal(emptyEligibleAmbush.ambush.displacedTier, null);
assert.deepEqual(emptyEligibleAmbush.ambush.candidateIds, []);
assert.deepEqual(emptyEligibleAmbush.ambush.weights, []);
assert.equal(emptyEligibleAmbush.ambush.drawCount, 0);
assert.equal(emptyEligibleAmbush.ambush.chosenMobId, null);
assert.equal(emptyEligibleAmbush.ambush.stoppedAt, 'emptyEligible');

assert.equal(Math.random, savedRandom);

const output = {
  revision,
  limits: [
    'Synthetic mocked collaborators and in-memory mob/zone fixtures; no database, Express, network, or combat execution.',
    'Stops at toMobTemplate via unique sentinel error before prefix application, role, event, combat, reward, or persistence steps.',
    'Direct target ID omitted; tutorial, tracking, event modifiers, and family weight adjustments disabled.',
    'rollMobPrefix stubbed to null without consuming Math.random so drawCount reflects only tier bleedthrough and pickWeighted.',
  ],
  cases: {
    lockedHigherTier095,
    lockedHigherTier080,
    configuredHoles,
    zeroDraw,
    emptyEligibleAmbush,
  },
};

process.stdout.write(JSON.stringify(output, null, 2) + '\n');
