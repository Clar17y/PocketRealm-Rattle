// Independent pinned route comparison for initial expedition launch vs first nonterminal wipe retry.
// Assumptions:
// - Uses synthetic eligible guild leadership, sufficient treasury, and no active expedition or cooldowns.
// - All unrelated DB, timer, notification, cache, logging, and loot services are faked in-process.
// - Both launchExpedition and handleWipe stop at the first mocked prisma.$transaction via a unique sentinel.
// - Fixed deterministic tapes drive Math.random; Math.random is restored after checks and throws on unexpected draws.

import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, revision, stub } from '../inventory/pinned.mjs';
import { constants, generateExpeditionRooms, themes } from './game.mjs';

const url = path => JSON.stringify(new URL(path, import.meta.url).href);

const definitionsStub = stub(`
  import { themes, compositions } from ${url('./game.mjs')};
  export const EXPEDITION_THEMES = themes;
  export const EXPEDITION_ROOM_COMPOSITIONS = compositions;
  export const EXPEDITION_THEMES_BY_ID = new Map(themes.map(t => [t.id, t]));
`);

const sharedStub = stub(`
  import { constants } from ${url('./game.mjs')};
  export const EXPEDITION_CONSTANTS = constants;
`);

const engineStub = stub(`
  import { generateExpeditionRooms as rawGenerateExpeditionRooms } from ${url('./game.mjs')};
  export const obs = {
    generatorCalls: [],
  };
  export function generateExpeditionRooms(tier, theme, rng, templateIdMap) {
    const rooms = rawGenerateExpeditionRooms(tier, theme, rng, templateIdMap);
    obs.generatorCalls.push({
      tierIndex: tier,
      themeId: theme.id,
      themeTier: theme.tier,
      templateIds: templateIdMap ? Object.fromEntries(templateIdMap) : null,
      rooms,
    });
    return rooms;
  }
  const unexpected = name => () => {
    throw new Error('Unexpected game-engine call: ' + name);
  };
  export const calculateMaxHp = unexpected('calculateMaxHp');
  export const calculateMaxStamina = unexpected('calculateMaxStamina');
  export const calculateMaxMana = unexpected('calculateMaxMana');
`);

const local = stub(`
  export const state = {
    expedition: null,
    calls: [],
    transactionReached: false,
  };
  export const stopSentinel = { stop: 'prisma.$transaction' };

  export function buildTemplateIdMap(theme) {
    state.calls.push({ fn: 'buildTemplateIdMap', themeId: theme.id });
    const allMobs = [
      ...theme.trash,
      ...theme.elites,
      theme.miniBoss,
      ...theme.miniBossAdds,
      theme.casterAdd,
      theme.finalBoss.mob,
      theme.regularAdd,
    ].filter(Boolean);
    return new Map(allMobs.map(m => [m.key, 'tpl:' + m.key]));
  }

  export async function clearRoomSnapshots(expeditionId, currentRoom) {
    state.calls.push({ fn: 'clearRoomSnapshots', expeditionId, currentRoom });
  }

  export function buildUpdatedAttemptLogs(expedition) {
    state.calls.push({ fn: 'buildUpdatedAttemptLogs', expeditionId: expedition.id, wipeCount: expedition.wipeCount });
    return [];
  }

  const unexpected = name => () => {
    throw new Error('Unexpected unmocked service call: ' + name);
  };
  export const logger = { info: unexpected('logger.info'), warn: unexpected('logger.warn'), error: unexpected('logger.error') };
  export const roundTimerRegistry = { schedule: unexpected('roundTimerRegistry.schedule'), cancel: unexpected('roundTimerRegistry.cancel') };
  export const spendPlayerTurnsTx = unexpected('spendPlayerTurnsTx');
  export const addGuildLog = unexpected('addGuildLog');
  export const getHpState = unexpected('getHpState');
  export const getEquipmentStats = unexpected('getEquipmentStats');
  export const getSkillLevel = unexpected('getSkillLevel');
  export const getPlayerProgressionState = unexpected('getPlayerProgressionState');
  export const notifyPlayer = unexpected('notifyPlayer');
  export const parseJsonArray = unexpected('parseJsonArray');
  export const getIo = unexpected('getIo');
  export const awardRoomTokens = unexpected('awardRoomTokens');
  export const awardCompletionBonus = unexpected('awardCompletionBonus');
  export const distributeRoomLoot = unexpected('distributeRoomLoot');
  export const toExpeditionData = unexpected('toExpeditionData');
  export const toExpeditionMemberData = unexpected('toExpeditionMemberData');
  export const getRoundInterval = unexpected('getRoundInterval');
  export const getMembers = unexpected('getMembers');
  export const cleanupExpeditionBots = unexpected('cleanupExpeditionBots');
  export const setExpeditionCooldowns = unexpected('setExpeditionCooldowns');
  export const checkAndResolveExpeditionRounds = unexpected('checkAndResolveExpeditionRounds');
  export const resolveDueExpeditionStep = unexpected('resolveDueExpeditionStep');
  export const resolveExpeditionRound = unexpected('resolveExpeditionRound');
  export const autoResolveRoom = unexpected('autoResolveRoom');
`);

const aliases = {
  '@pocketrealm/shared/constants/expeditionDefinitions': definitionsStub,
  '@pocketrealm/shared': sharedStub,
  '@pocketrealm/database': database,
  '@pocketrealm/game-engine': engineStub,
  '../middleware/errorHandler': errors,
  './expeditionTransitionService': 'transition',
  '../logger': local,
  '../utils/jsonColumnSchemas': local,
  '../socket': local,
};
for (const key of [
  'turnBankService',
  'guildService',
  'hpService',
  'equipmentService',
  'combatStatsService',
  'attributesService',
  'playerNotifier',
  'expeditionCombatCache',
  'expeditionHelpers',
  'roundTimerRegistry',
  'expeditionRoundService',
  'expeditionLootService',
]) {
  aliases['./' + key] = local;
}

const source = pinned(
  fileURLToPath(new URL('../game/', import.meta.url)),
  {
    service: [
      'apps/api/src/services/expeditionService.ts',
      '9836e954a29f25a3655c77dd288d07e99bd385e0262b903a27e3c501cd7f202b',
    ],
    transition: [
      'apps/api/src/services/expeditionTransitionService.ts',
      '450d432e045d4abb51ba9020f1543c70870be9054e2d0053db640fff12fd6ef7',
    ],
  },
  aliases,
);

const { launchExpedition } = await import(source.urls.service);
const { handleWipe } = await import(source.urls.transition);
const { prisma } = await import(database);
const { obs } = await import(engineStub);
const { state, stopSentinel } = await import(local);
source.close();

Object.assign(prisma, {
  guildMember: {
    findUnique: async ({ where }) => {
      state.calls.push({ fn: 'prisma.guildMember.findUnique', playerId: where.playerId });
      return {
        playerId: where.playerId,
        role: 'leader',
        guild: { id: 'guild-1', treasuryTurns: 1000000, _count: { members: 5 } },
      };
    },
    findMany: () => {
      throw new Error('Unexpected prisma.guildMember.findMany');
    },
  },
  guildExpedition: {
    findFirst: async () => {
      state.calls.push({ fn: 'prisma.guildExpedition.findFirst' });
      return null;
    },
    findUnique: async ({ where }) => {
      state.calls.push({ fn: 'prisma.guildExpedition.findUnique', id: where.id });
      return state.expedition;
    },
  },
  expeditionCooldown: {
    findUnique: async ({ where }) => {
      state.calls.push({ fn: 'prisma.expeditionCooldown.findUnique', playerId: where.playerId_tier.playerId, tier: where.playerId_tier.tier });
      return null;
    },
  },
  guildExpeditionMember: {
    findMany: async ({ where }) => {
      state.calls.push({ fn: 'prisma.guildExpeditionMember.findMany', expeditionId: where.expeditionId });
      return [];
    },
  },
  $transaction: async () => {
    state.transactionReached = true;
    throw stopSentinel;
  },
});

function summarizeRooms(rooms) {
  return rooms.map(r => ({
    roomIndex: r.roomIndex,
    roomType: r.roomType,
    mobCount: r.mobs.length,
    mobNames: r.mobs.map(m => m.name),
    templateIds: r.mobs.map(m => m.mobTemplateId),
    ...(r.environmentalDotPercent !== undefined ? { environmentalDotPercent: r.environmentalDotPercent } : {}),
  }));
}

async function runWithTape(tape, fn) {
  const saved = Math.random;
  let cursor = 0;
  Math.random = () => {
    if (cursor >= tape.length) {
      throw new Error('Unexpected Math.random draw at index ' + cursor);
    }
    return tape[cursor++];
  };
  obs.generatorCalls.length = 0;
  state.calls.length = 0;
  state.transactionReached = false;

  let outcome = null;
  let error = null;
  try {
    await fn();
    outcome = 'returned';
  } catch (err) {
    if (err === stopSentinel) {
      outcome = 'stopped_at_transaction';
    } else {
      outcome = 'error';
      error = {
        status: err.status ?? null,
        code: err.code ?? null,
        message: err.message,
      };
    }
  } finally {
    Math.random = saved;
  }

  const gen = obs.generatorCalls[0] ?? null;
  return {
    outcome,
    error,
    drawsConsumed: cursor,
    transactionReached: state.transactionReached,
    calls: [...state.calls],
    generatorCall: gen
      ? {
          tierIndex: gen.tierIndex,
          themeId: gen.themeId,
          themeTier: gen.themeTier,
          roomCount: gen.rooms.length,
          roomTypes: gen.rooms.map(r => r.roomType),
          templateIds: gen.templateIds,
          rooms: summarizeRooms(gen.rooms),
        }
      : null,
  };
}

// Launch tape: 1 theme draw (0.25 -> index 1) + 3 shuffle draws ([0.1, 0.9, 0.9]) + 15 mob draws.
const launchTape = [
  0.25,
  0.1, 0.9, 0.9,
  0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1,
];

// Wipe tape: 0 theme draws + 3 shuffle draws ([0.4, 0.4, 0.4]) + 15 mob draws.
const wipeTape = [
  0.4, 0.4, 0.4,
  0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8,
];

const outerRandom = Math.random;

const tier0 = await runWithTape([], () => launchExpedition('player-1', 0));
const tier1 = await runWithTape(launchTape, () => launchExpedition('player-1', 1));
const tier2 = await runWithTape([], () => launchExpedition('player-1', 2));
const tier3 = await runWithTape([], () => launchExpedition('player-1', 3));
const tier4 = await runWithTape([], () => launchExpedition('player-1', 4));

state.expedition = {
  id: 'exp-1',
  guildId: 'guild-1',
  tier: 1,
  themeId: tier1.generatorCall.themeId,
  status: 'in_progress',
  currentRoom: 0,
  totalRooms: tier1.generatorCall.roomCount,
  wipeCount: 0,
  roundSummaries: [],
  expeditionAttemptLogs: [],
  members: [],
};

const wipeRetry = await runWithTape(wipeTape, () => handleWipe('exp-1'));

assert.equal(Math.random, outerRandom);

// Deterministic assertions of behavior.
for (const blocked of [tier0, tier4]) {
  assert.equal(blocked.outcome, 'error');
  assert.equal(blocked.error.status, 400);
  assert.equal(blocked.error.code, 'INVALID_TIER');
  assert.equal(blocked.drawsConsumed, 0);
  assert.equal(blocked.generatorCall, null);
  assert.equal(blocked.transactionReached, false);
}

for (const missingTheme of [tier2, tier3]) {
  assert.equal(missingTheme.outcome, 'error');
  assert.equal(missingTheme.error.status, 500);
  assert.equal(missingTheme.error.code, 'NO_THEMES');
  assert.equal(missingTheme.drawsConsumed, 0);
  assert.equal(missingTheme.generatorCall, null);
  assert.equal(missingTheme.transactionReached, false);
}

assert.equal(tier1.outcome, 'stopped_at_transaction');
assert.equal(tier1.transactionReached, true);
assert.equal(tier1.drawsConsumed, 19);
assert.equal(tier1.generatorCall.tierIndex, 0);
assert.equal(tier1.generatorCall.roomCount, 5);
assert.deepEqual(tier1.generatorCall.roomTypes, ['elite', 'trash', 'trash', 'trash', 'final_boss']);

assert.equal(wipeRetry.outcome, 'stopped_at_transaction');
assert.equal(wipeRetry.transactionReached, true);
assert.equal(wipeRetry.drawsConsumed, 18);
assert.equal(tier1.drawsConsumed - wipeRetry.drawsConsumed, 1);
assert.equal(wipeRetry.generatorCall.tierIndex, 0);
assert.equal(wipeRetry.generatorCall.themeId, tier1.generatorCall.themeId);
assert.equal(wipeRetry.generatorCall.roomCount, 5);
assert.deepEqual(wipeRetry.generatorCall.roomTypes, ['trash', 'trash', 'elite', 'trash', 'final_boss']);
assert.notDeepEqual(tier1.generatorCall.roomTypes, wipeRetry.generatorCall.roomTypes);

// Verify direct generator equivalence for both launch (after theme draw) and wipe.
function directBuild(themeId, tape) {
  const theme = themes.find(t => t.id === themeId);
  const templateIdMap = new Map(Object.entries(tier1.generatorCall.templateIds));
  let i = 0;
  const rooms = generateExpeditionRooms(0, theme, () => tape[i++], templateIdMap);
  return { rooms: summarizeRooms(rooms), used: i };
}
const directLaunch = directBuild(tier1.generatorCall.themeId, launchTape.slice(1));
assert.equal(directLaunch.used, 18);
assert.deepEqual(tier1.generatorCall.rooms, directLaunch.rooms);

const directWipe = directBuild(wipeRetry.generatorCall.themeId, wipeTape);
assert.equal(directWipe.used, 18);
assert.deepEqual(wipeRetry.generatorCall.rooms, directWipe.rooms);

const output = {
  revision,
  limits: [
    'Synthetic eligible leadership, guild treasury, and expedition state; no database, timers, notifications, or network.',
    'launchExpedition and handleWipe stop at the first mocked prisma.$transaction via a unique sentinel.',
    'Fixed deterministic tapes drive Math.random; Math.random is restored and guarded against unexpected draws.',
  ],
  tapes: {
    launchTape,
    wipeTape,
  },
  cases: {
    tier0,
    tier1,
    tier2,
    tier3,
    tier4,
    wipeRetry,
  },
};

process.stdout.write(JSON.stringify(output, null, 2) + '\n');
