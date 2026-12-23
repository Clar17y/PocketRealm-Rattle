// Pinned route comparison: world boss service rescaling, overkill, and killing-blow attribution.
// Original calculations:
// - apps/api/src/services/bossEncounter/resolution.ts (resolveBossRound, rescaling, killedBy, summary)
// - measure/combat.mjs (resolveBossRound engine, damage.buildPlayerCombatStats, BASE_ACTION_DEFINITIONS, BOSS_ACTION_DEFINITIONS)
// - threat/game.mjs (initThreatTable) and inventory/pinned.mjs shared (WORLD_EVENT_CONSTANTS, GUILD_CONSTANTS)
// - packages/shared/src/constants/bossTemplateDefinitions.ts (BOSS_TEMPLATES fallback check)
// Mocked collaborators (no DB, Redis, socket, timers, crypto, or downstream persistence):
// - Prisma tables (in-memory bossEncounter/bossParticipant), Redis lock (set/eval), deterministic Date/randomUUID,
//   player state/template/equipment/skill/resource getters, and fail-fast stubs for post-updateMany or unused calls.
// - Stops at bossEncounter.updateMany returning { count: 0 } before any real write or post-round side effects.

import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, revision, shared, stub } from '../inventory/pinned.mjs';
import '../measure/combat.mjs';
import '../threat/game.mjs';

const combatUrl = JSON.stringify(new URL('../measure/combat.mjs', import.meta.url).href);
const threatUrl = JSON.stringify(new URL('../threat/game.mjs', import.meta.url).href);
const bossDefsSource = [
  'packages/shared/src/constants/bossTemplateDefinitions.ts',
  'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e',
];

const local = stub(`
  import {
    BASE_ACTION_DEFINITIONS,
    BOSS_ACTION_DEFINITIONS,
    damage,
    resolveBossRound as origResolveBossRound,
  } from ${combatUrl};
  import { threat } from ${threatUrl};

  export { BASE_ACTION_DEFINITIONS, BOSS_ACTION_DEFINITIONS };
  export const buildPlayerCombatStats = damage.buildPlayerCombatStats;
  export const initThreatTable = threat.initThreatTable;
  export const calculateStaminaRegenPerRound = () => 10;
  export const calculateManaRegenPerRound = () => 5;

  export const state = {
    players: new Map(),
    lock: { acquired: 0, released: 0, held: false, key: null, token: null },
    engineHandoff: null,
  };

  export function resolveBossRound(input) {
    const result = origResolveBossRound(input);
    state.engineHandoff = {
      bossHpIn: input.boss.hp,
      bossMaxHpIn: input.boss.maxHp,
      bossActionIdIn: input.boss.template.map((t) => t.actionId),
      participantIdsIn: input.participants.map((p) => p.playerId),
      bossDefeated: result.bossDefeated,
      bossHpAfter: result.bossHpAfter,
      bossTargetPlayerIds: result.bossTargetPlayerIds,
      perPlayer: result.participantResults.map((r) => ({
        playerId: r.playerId,
        actionId: r.actionId,
        hit: r.hit,
        isCritical: r.isCritical,
        damageDealt: r.damageDealt,
        damageTaken: r.damageTaken,
        hpAfter: r.hpAfter,
        isDead: r.isDead,
      })),
    };
    return result;
  }

  export const randomUUID = () => 'synthetic-lock-token';

  export const redis = {
    async set(key, token, exFlag, ttl, nxFlag) {
      if (exFlag !== 'EX' || ttl !== 30 || nxFlag !== 'NX') {
        throw new Error('Unexpected redis.set arguments');
      }
      if (state.lock.held) return null;
      state.lock.acquired += 1;
      state.lock.held = true;
      state.lock.key = key;
      state.lock.token = token;
      return 'OK';
    },
    async eval(_script, numKeys, key, token) {
      if (numKeys !== 1 || key !== state.lock.key || token !== state.lock.token) {
        throw new Error('Unexpected redis.eval release arguments');
      }
      state.lock.released += 1;
      state.lock.held = false;
      return 1;
    },
  };

  export const getHpState = async (id) => ({ currentHp: state.players.get(id).hp, maxHp: state.players.get(id).maxHp });
  export const getEquipmentStats = async (id) => state.players.get(id).equipment;
  export const getActiveTemplate = async (id) => [{ actionId: state.players.get(id).actionId, sortOrder: 0 }];
  export const computeResourcePools = async (id) => state.players.get(id).resources;
  export const getMainHandAttackSkill = async (id) => state.players.get(id).attackSkill;
  export const getSkillLevel = async (id) => state.players.get(id).skillLevel;
  export const getPlayerProgressionState = async (id) => ({ attributes: state.players.get(id).attributes });

  export const parseBossEffects = (v) => (Array.isArray(v) ? v : []);
  export const parseBossRoundSummaries = (v) => (Array.isArray(v) ? v : []);

  const unexpected = (name) => () => { throw new Error('Unexpected call: ' + name); };
  export const logger = { info: unexpected('logger.info'), warn: unexpected('logger.warn'), error: unexpected('logger.error') };
  export const calculateFleeWithGold = unexpected('calculateFleeWithGold');
  export const trackAchievements = unexpected('trackAchievements');
  export const broadcastBossDefeatActivity = unexpected('broadcastBossDefeatActivity');
  export const emitSystemMessage = unexpected('emitSystemMessage');
  export const enterRecoveringState = unexpected('enterRecoveringState');
  export const setHp = unexpected('setHp');
  export const distributeBossLoot = unexpected('distributeBossLoot');
  export const notifyPlayer = unexpected('notifyPlayer');
  export const addGuildXp = unexpected('addGuildXp');
  export const roundTimerRegistry = {
    cancel: unexpected('roundTimerRegistry.cancel'),
    schedule: unexpected('roundTimerRegistry.schedule'),
  };
  export const getIo = unexpected('getIo');
  export const spendPlayerTurnsTx = unexpected('spendPlayerTurnsTx');
  export const isBossEncounterDue = unexpected('isBossEncounterDue');
  export const resolveUsername = unexpected('resolveUsername');
`);

const bossDefsStub = stub(`
  import { BOSS_ACTION_DEFINITIONS } from ${combatUrl};
  import { BOSS_TEMPLATES } from ${JSON.stringify(new URL('../game/' + bossDefsSource[0], import.meta.url).href)};
  export { BOSS_ACTION_DEFINITIONS, BOSS_TEMPLATES };
`);

const sharedDefs = stub(`
  export * from ${JSON.stringify(new URL('../game/' + shared[0], import.meta.url).href)};
  export const BossRoundSummary = undefined;
`);

const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  bossDefs: bossDefsSource,
  resolution: [
    'apps/api/src/services/bossEncounter/resolution.ts',
    '088b2d6f43f112a066996082db55a53cb7f1aa398d90a3cfe45a4c6bd7d5c84a',
  ],
}, {
  '@pocketrealm/shared/constants/bossTemplateDefinitions': bossDefsStub,
  '@pocketrealm/shared/constants/combatActionDefinitions': local,
  crypto: local,
  '@pocketrealm/database': database,
  '../../logger': local,
  '@pocketrealm/shared': sharedDefs,
  '@pocketrealm/game-engine': local,
  '../../middleware/errorHandler': errors,
  '../../utils/routeHelpers.js': local,
  '../../utils/bossJsonSchemas': local,
  '../chatActivityService': local,
  '../systemMessageService': local,
  '../equipmentService': local,
  '../attributesService': local,
  '../combatTemplateService': local,
  '../hpService': local,
  '../combatStatsService': local,
  '../bossLootService': local,
  '../../redis': local,
  '../playerNotifier': local,
  '../guildService': local,
  '../roundTimerRegistry': local,
  '../../socket': local,
  '../turnBankService': local,
  './shared': local,
});

const { resolveBossRound: resolveBossRoundService } = await import(source.urls.resolution);
const { BOSS_TEMPLATES } = await import(source.urls.bossDefs);
const { prisma } = await import(database);
const { state } = await import(local);
source.close();

const BOSS_NAME = 'Synthetic Probe Boss';
assert.equal(Object.hasOwn(BOSS_TEMPLATES, BOSS_NAME), false);

const FIXED_NOW_MS = Date.parse('2026-01-01T00:00:00.000Z');

async function withDeterministicEnv(rolls, fn) {
  const originalRandom = Math.random;
  const OriginalDate = globalThis.Date;
  let drawCount = 0;

  Math.random = () => {
    if (drawCount >= rolls.length) {
      throw new Error(`Unexpected random draw #${drawCount + 1}`);
    }
    return rolls[drawCount++];
  };

  class FixedDate extends OriginalDate {
    constructor(...args) {
      super(...(args.length === 0 ? [FIXED_NOW_MS] : args));
    }
    static now() {
      return FIXED_NOW_MS;
    }
  }
  globalThis.Date = FixedDate;

  try {
    await fn(() => drawCount);
    return drawCount;
  } finally {
    Math.random = originalRandom;
    globalThis.Date = OriginalDate;
  }
}

function makePlayer(playerId, { skillLevel, attack, strength, actionId }) {
  return {
    playerId,
    hp: 100,
    maxHp: 100,
    stamina: 100,
    mana: 100,
    threat: 0,
    actionId,
    attackSkill: 'melee',
    skillLevel,
    attributes: { strength, dexterity: 5, intelligence: 5, evasion: 5 },
    equipment: {
      attack,
      rangedPower: 0,
      magicPower: 0,
      accuracy: 0,
      armor: 5,
      magicDefence: 5,
      health: 0,
      dodge: 0,
      critChance: 0,
      critDamage: 0,
    },
    resources: {
      maxStamina: 100,
      maxMana: 100,
      meleeLevel: skillLevel,
      rangedLevel: 1,
      evasionLevel: 5,
      magicLevel: 1,
    },
  };
}

async function runCase({ encounterId, initialHp, initialMaxHp, players, rolls, history }) {
  state.players.clear();
  state.lock = { acquired: 0, released: 0, held: false, key: null, token: null };
  state.engineHandoff = null;

  for (const p of players) {
    state.players.set(p.playerId, p);
  }

  const encounterRecord = {
    id: encounterId,
    eventId: 'event-1',
    mobTemplateId: 'mob-1',
    roundNumber: 1,
    status: 'in_progress',
    currentHp: initialHp,
    maxHp: initialMaxHp,
    bossEffects: [],
    roundSummaries: [],
    event: {
      zoneId: 'zone-1',
      title: 'Synthetic Boss Event',
      zone: { name: 'Synthetic Zone', difficulty: 1 },
    },
    mobTemplate: {
      id: 'mob-1',
      name: BOSS_NAME,
      level: 1,
      defence: 5,
      magicDefence: 5,
      evasion: 0,
      damageMin: 10,
      damageMax: 20,
      accuracy: 10,
      hp: initialMaxHp,
      damageType: 'physical',
      bossAoeDmg: 10,
    },
  };

  let scalingUpdate = null;
  let updateManyProposal = null;

  prisma.$queryRaw = () => { throw new Error('Unexpected call: prisma.$queryRaw'); };
  prisma.$transaction = () => { throw new Error('Unexpected call: prisma.$transaction'); };
  prisma.worldEvent = { updateMany: () => { throw new Error('Unexpected call: prisma.worldEvent.updateMany'); } };
  prisma.guildMember = { findMany: () => { throw new Error('Unexpected call: prisma.guildMember.findMany'); } };

  prisma.bossEncounter = {
    async findUnique({ where }) {
      assert.equal(where.id, encounterId);
      return structuredClone(encounterRecord);
    },
    async update({ where, data }) {
      assert.equal(where.id, encounterId);
      scalingUpdate = {
        maxHp: data.maxHp,
        currentHp: data.currentHp,
        scaledAt: data.scaledAt.toISOString(),
      };
      return { ...encounterRecord, ...data };
    },
    async updateMany({ where, data }) {
      updateManyProposal = {
        where,
        currentHp: data.currentHp,
        roundNumber: data.roundNumber,
        nextRoundAt: data.nextRoundAt ? data.nextRoundAt.toISOString() : null,
        status: data.status,
        killedBy: data.killedBy,
        bossEffects: data.bossEffects,
        summary: data.roundSummaries.at(-1),
      };
      return { count: 0 };
    },
  };

  prisma.bossParticipant = {
    async findMany({ where, select, orderBy }) {
      assert.equal(where.encounterId, encounterId);
      if (where.roundNumber !== undefined) {
        assert.equal(where.roundNumber, 2);
        return players.map((p) => ({
          encounterId,
          playerId: p.playerId,
          roundNumber: 2,
          currentHp: p.hp,
          currentStamina: p.stamina,
          currentMana: p.mana,
          templateRound: 1,
          threat: p.threat,
          autoSignUp: false,
        }));
      }
      assert.deepEqual(select, { playerId: true, totalDamage: true });
      assert.equal(orderBy, undefined);
      return history ?? players.map(({ playerId }) => ({ playerId, totalDamage: 0 }));
    },
    updateMany: () => { throw new Error('Unexpected call: prisma.bossParticipant.updateMany'); },
  };

  let serviceReturn = 'UNSET';
  const drawCount = await withDeterministicEnv(rolls, async (getDraws) => {
    serviceReturn = await resolveBossRoundService(encounterId, null);
    assert.equal(getDraws(), rolls.length);
  });

  assert.equal(serviceReturn, null);
  assert.equal(state.lock.acquired, 1);
  assert.equal(state.lock.released, 1);
  assert.equal(state.lock.held, false);
  assert.equal(state.lock.key, `boss_resolve:${encounterId}`);
  assert.ok(scalingUpdate !== null);
  assert.ok(updateManyProposal !== null);
  assert.ok(state.engineHandoff !== null);

  return {
    initial: {
      encounterId,
      bossName: BOSS_NAME,
      zoneTier: 1,
      maxHp: initialMaxHp,
      currentHp: initialHp,
      roundNumber: encounterRecord.roundNumber,
      status: encounterRecord.status,
    },
    scaled: scalingUpdate,
    orderedParticipantIds: players.map((p) => p.playerId),
    drawCount,
    engineHandoff: state.engineHandoff,
    proposal: updateManyProposal,
    lock: {
      acquired: state.lock.acquired,
      released: state.lock.released,
      held: state.lock.held,
      key: state.lock.key,
    },
  };
}

const savedRandom = Math.random;
const savedDate = globalThis.Date;

const lowAttacker = (actionId = 'normal_attack') =>
  makePlayer('p1-low', { skillLevel: 5, attack: 0, strength: 5, actionId });
const highAttacker = (actionId = 'normal_attack') =>
  makePlayer('p2-high', { skillLevel: 50, attack: 40, strength: 30, actionId });

// Fixed draws for normal_attack: d20=20 (0.95), damage roll (0.5), no crit (0.99).
const twoAttackRolls = [0.95, 0.5, 0.99, 0.95, 0.5, 0.99];
const oneAttackRolls = [0.95, 0.5, 0.99];

const firstLethalFollowedByHigherDamage = await runCase({
  encounterId: 'enc-1',
  initialHp: 1,
  initialMaxHp: 300,
  players: [lowAttacker('normal_attack'), highAttacker('normal_attack')],
  rolls: twoAttackRolls,
});
{
  const [p1, p2] = firstLethalFollowedByHigherDamage.engineHandoff.perPlayer;
  assert.ok(p1.damageDealt >= 1 && p2.damageDealt > p1.damageDealt);
  assert.equal(firstLethalFollowedByHigherDamage.engineHandoff.bossHpAfter, 0);
  assert.equal(firstLethalFollowedByHigherDamage.proposal.killedBy, 'p2-high');
  assert.equal(
    firstLethalFollowedByHigherDamage.proposal.summary.totalPlayerDamage,
    p1.damageDealt + p2.damageDealt,
  );
}

const reverseParticipantOrder = await runCase({
  encounterId: 'enc-2',
  initialHp: 1,
  initialMaxHp: 300,
  players: [highAttacker('normal_attack'), lowAttacker('normal_attack')],
  rolls: twoAttackRolls,
});
{
  const [p2, p1] = reverseParticipantOrder.engineHandoff.perPlayer;
  assert.ok(p2.damageDealt > p1.damageDealt && p1.damageDealt >= 1);
  assert.equal(reverseParticipantOrder.proposal.killedBy, 'p2-high');
  assert.equal(reverseParticipantOrder.proposal.summary.totalPlayerDamage, p2.damageDealt + p1.damageDealt);
}

const oneNoDamageControl = await runCase({
  encounterId: 'enc-3',
  initialHp: 1,
  initialMaxHp: 300,
  players: [lowAttacker('normal_attack'), highAttacker('defend')],
  rolls: oneAttackRolls,
});
{
  const [p1, p2] = oneNoDamageControl.engineHandoff.perPlayer;
  assert.ok(p1.damageDealt >= 1);
  assert.equal(p2.damageDealt, 0);
  assert.equal(oneNoDamageControl.proposal.killedBy, 'p1-low');
  assert.equal(oneNoDamageControl.proposal.summary.totalPlayerDamage, p1.damageDealt);
}

const rescaledToZeroBeforeCombat = await runCase({
  encounterId: 'enc-4',
  initialHp: 1,
  initialMaxHp: 10000,
  players: [lowAttacker('defend'), highAttacker('defend')],
  rolls: [],
});
{
  assert.equal(rescaledToZeroBeforeCombat.scaled.maxHp, 300);
  assert.equal(rescaledToZeroBeforeCombat.scaled.currentHp, 0);
  assert.equal(rescaledToZeroBeforeCombat.engineHandoff.bossHpIn, 0);
  assert.equal(rescaledToZeroBeforeCombat.engineHandoff.bossDefeated, true);
  assert.equal(rescaledToZeroBeforeCombat.proposal.status, 'defeated');
  assert.equal(rescaledToZeroBeforeCombat.proposal.killedBy, null);
  assert.equal(rescaledToZeroBeforeCombat.proposal.summary.totalPlayerDamage, 0);
}

// Hold current participants, actions, damage and initiative order fixed. Vary only
// previous rows and their return order in the separate cumulative damage query.
const credit = [];
for (const prior of [35, 36, 37]) {
  for (const reverse of [false, true]) {
    const history = [
      { playerId: 'p1-low', totalDamage: prior },
      { playerId: 'p2-high', totalDamage: 0 },
    ];
    if (reverse) history.reverse();
    const probe = await runCase({
      encounterId: 'enc-credit', initialHp: 1, initialMaxHp: 300,
      players: [lowAttacker(), highAttacker()], rolls: twoAttackRolls, history,
    });
    assert.deepEqual(probe.engineHandoff, firstLethalFollowedByHigherDamage.engineHandoff);
    const { killedBy } = probe.proposal;
    assert.equal(killedBy, prior > 36 || (prior === 36 && !reverse) ? 'p1-low' : 'p2-high');
    credit.push({ history, damage: probe.engineHandoff.perPlayer.map(p => p.damageDealt), killedBy });
  }
}

assert.equal(Math.random, savedRandom);
assert.equal(globalThis.Date, savedDate);

const output = {
  revision,
  limits: [
    'Synthetic mocked collaborators (in-memory Prisma tables, Redis lock, deterministic Date/randomUUID, null socket); no database, network, Express, timers, or downstream persistence.',
    'Stops at bossEncounter.updateMany returning { count: 0 } after capturing the earlier scaling update and before any participant, guild, loot, or notification writes.',
    'Original resolution.ts, game-engine resolveBossRound, buildPlayerCombatStats, initThreatTable, BOSS_TEMPLATES, and WORLD_EVENT_CONSTANTS run unmodified via pinned.mjs.',
    'Boss name "Synthetic Probe Boss" is absent from BOSS_TEMPLATES and falls back to physical single-target defaults.',
  ],
  credit,
  cases: {
    firstLethalFollowedByHigherDamage,
    reverseParticipantOrder,
    oneNoDamageControl,
    rescaledToZeroBeforeCombat,
  },
};

process.stdout.write(JSON.stringify(output, null, 2) + '\n');
