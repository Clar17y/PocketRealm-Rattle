// Node 24. node realm/checks/encounter_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const max32 = 0xffffffff;
const max64 = (1n << 64n) - 1n;
const FIRST_WAIT_MS = 900_000n;
const NEXT_WAIT_MS = 300_000n;
const COOLDOWN_MS = 43_200_000n;
const SIGNUP_COST = 200;
const BASE_EPOCH = 1_700_000_000_000;
const JS_DATE_MAX = 8_640_000_000_000_000;

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n') + '\n');

const files = {
  shared,
  player: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  contribution: ['packages/game-engine/src/combat/bossContribution.ts',
    'd048f90ec782cba53bd18d10202b8d4d51e56438be70289600e9b2cdb0fbe6d2'],
  turns: ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  validateEnum: ['apps/api/src/utils/validateEnum.ts',
    '9edecb0a8458ca33dcc911686ebc9878487128d4be1aa02a9220bf40f181ee10'],
  turnBank: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  bossShared: ['apps/api/src/services/bossEncounter/shared.ts',
    'bc0c35a39fd3c7cb4240b1f7b35aec786f1ba0f61cf7febbe707dd81b8d7ffff'],
  registration: ['apps/api/src/services/bossEncounter/registration.ts',
    'b69dbe0b506235d5edff2693456319a0385b651a97e4d5877ec6b592aa08cad3'],
  bossLoot: ['apps/api/src/services/bossLootService.ts',
    '2187e6ab6bc25dc9a533522671eec96f024c1c2f2146b8f6d4118e723d9c9d47'],
  resolution: ['apps/api/src/services/bossEncounter/resolution.ts',
    '088b2d6f43f112a066996082db55a53cb7f1aa398d90a3cfe45a4c6bd7d5c84a'],
  scheduler: ['apps/api/src/services/eventSchedulerService.ts',
    'ae78567b49e991894e8e31b36e7d4c32f03f5f728081142b6d9266e6480325bd'],
  bossRoute: ['apps/api/src/routes/boss.ts',
    '5fe9b08766a36e1c99779b7dd88ed6c7431d32fb3866264548e19af3c579dba9'],
  routeHelpers: ['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
};
export const source_sha256 = hash(JSON.stringify(files));

// Independent reference arithmetic matching realm/encounters/specs/Lib.antt.
const spec = {
  time(now, first) {
    const out = now + (first ? FIRST_WAIT_MS : NEXT_WAIT_MS);
    return out > max64 ? null : out;
  },
  due: (active, at, now) => +(active && now >= at),
  spawn: (occupied, attemptAge, hasStart, startAge) =>
    +(!occupied && attemptAge >= COOLDOWN_MS && (!hasStart || startAge > COOLDOWN_MS)),
  join(sameZone, recovering, ended, existing, turns) {
    const code = !sameZone ? 2 : recovering ? 3 : ended ? 4 : existing ? 1 : turns < SIGNUP_COST ? 5 : 0;
    return [code, code === 0 ? turns - SIGNUP_COST : turns];
  },
  auto(continuing, alive, opted, turns) {
    const ok = continuing && alive && opted && turns >= SIGNUP_COST;
    return [+ok, ok ? turns - SIGNUP_COST : turns];
  },
  end: (count, defeated, wiped) => (count === 0 ? 0 : wiped ? 2 : defeated ? 3 : 1),
  hp(tier, count) {
    const per = tier < 2 ? 150 : tier === 2 ? 300 : tier === 3 ? 600 : tier === 4 ? 1000 : 1500;
    return per * count;
  },
  // The original divides first, which decides some halves.
  left: (hp, cap, scaled) => (cap === 0 ? scaled : Math.round(scaled * (hp / cap))),
  drop: (won, contributed, draw) => (won && contributed ? 2 + draw : 0),
};

// Frozen clock (controls both Date.now() and new Date()) and controlled draws.
const RealDate = Date;
const RealRandom = Math.random;
let frozenNow = null;

class FrozenDate extends RealDate {
  constructor(...args) {
    super(...(args.length ? args : [frozenNow]));
  }
  static now() {
    return frozenNow;
  }
}

async function withClock(ms, fn) {
  assert.ok(Number.isSafeInteger(ms) && ms >= 0 && ms <= JS_DATE_MAX);
  const prev = frozenNow;
  frozenNow = ms;
  globalThis.Date = FrozenDate;
  try {
    return await fn();
  } finally {
    frozenNow = prev;
    if (prev === null) globalThis.Date = RealDate;
  }
}

async function withDraws(draws, fn) {
  let i = 0;
  Math.random = () => {
    assert.ok(i < draws.length, 'Controlled random draws exhausted');
    return draws[i++];
  };
  try {
    return await fn();
  } finally {
    Math.random = RealRandom;
  }
}

function readPinnedText(game, [path, expectedHash]) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
  assert.equal(hash(bytes), expectedHash, 'Wrong source ' + path);
  return bytes.toString('utf8');
}

// Load the pinned TypeScript services with isolated local stubs.
async function loadFixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';

  const sharedBridge = stub(`
    export const WORLD_EVENT_CONSTANTS = {}, BOSS_ENCOUNTER_CONSTANTS = {},
      GUILD_CONSTANTS = {}, PREMIUM_CONSTANTS = {}, TURN_CONSTANTS = {}, ALL_SKILLS = [];
  `);
  const engineBridge = stub(`
    export const impl = {};
    export const calculateContributionScore = (...a) => impl.calculateContributionScore(...a);
    export const calculateCurrentTurns = (...a) => impl.calculateCurrentTurns(...a);
    export const calculateTimeToCapMs = (...a) => impl.calculateTimeToCapMs(...a);
    export const calculateTurnProgress = (...a) => impl.calculateTurnProgress(...a);
    export const spendTurns = (...a) => impl.spendTurns(...a);
    export const calculateMaxStamina = ({meleeLevel, rangedLevel, evasionLevel}) => 100 + meleeLevel + rangedLevel + evasionLevel;
    export const calculateMaxMana = ({magicLevel}) => 50 + magicLevel * 2;
    export const calculateStaminaRegenPerRound = () => 10;
    export const calculateManaRegenPerRound = () => 8;
    export const buildPlayerCombatStats = (hp, maxHp) => ({hp, maxHp, attack: 10, accuracy: 10, defence: 5, magicDefence: 5, dodge: 0, evasion: 0, damageMin: 1, damageMax: 2, speed: 0, damageType: 'physical'});
    export const initThreatTable = ids => ids.map(playerId => ({playerId, threat: 0}));
    export const resolveBossRound = (...a) => impl.resolveBossRound(...a);
  `);
  const bossFacadeBridge = stub(`
    export const impl = {};
    export const createBossEncounter = (...a) => impl.createBossEncounter(...a);
    export const checkAndResolveDueBossRounds = (...a) => impl.checkAndResolveDueBossRounds(...a);
  `);
  const timersStub = stub(`
    export const calls = [];
    export const roundTimerRegistry = {
      schedule(kind, id, at) { calls.push({op: 'schedule', kind, id, at: at.getTime()}); },
      cancel(kind, id) { calls.push({op: 'cancel', kind, id}); },
    };
  `);
  const inventoryStub = stub(`
    export const grants = [];
    export const addStackableItem = async (playerId, itemTemplateId, quantity) => {
      grants.push({playerId, itemTemplateId, quantity});
    };
  `);
  const cacheStub = stub(`
    export const state = {zones: [], bossMobs: [], zoneFamilies: new Map()};
    export const getCachedZones = async () => state.zones;
    export const getCachedBossMobTemplates = async () => state.bossMobs;
    export const getCachedZoneMobFamilies = async zoneId => state.zoneFamilies.get(zoneId) ?? [];
  `);
  const worldEventStub = stub(`
    export const state = {spawned: []};
    export const ACTIVE_AMBIENT_EVENT_WHERE = {};
    export const expireStaleEvents = async () => [];
    export const spawnWorldEvent = async data => {
      const event = {id: 'event-' + (state.spawned.length + 1), ...data};
      state.spawned.push(event);
      return event;
    };
  `);
  const loggerStub = stub('export const logger = {info(){}, warn(){}, error({err}){ if (err) throw err; }};');
  const schemasStub = stub(`
    export const parseBossEffects = v => Array.isArray(v) ? v : [];
    export const parseBossRoundSummaries = v => Array.isArray(v) ? v : null;
    export const parseBossRewardsByPlayer = v => (v && typeof v === 'object') ? v : null;
  `);

  const source = pinned(game, files, {
    '@pocketrealm/database': database,
    '@pocketrealm/shared': sharedBridge,
    '@pocketrealm/game-engine': engineBridge,
    '@pocketrealm/shared/constants/bossTemplateDefinitions': stub('export const BOSS_ACTION_DEFINITIONS = {}, BOSS_TEMPLATES = {};'),
    '@pocketrealm/shared/constants/combatActionDefinitions': stub('export const BASE_ACTION_DEFINITIONS = {};'),
    '@pocketrealm/shared/constants/worldEventTemplates': stub('export const WORLD_EVENT_TEMPLATES = [];'),
    '../middleware/errorHandler': errors,
    '../../middleware/errorHandler': errors,
    '../logger': loggerStub,
    '../../logger': loggerStub,
    '../../redis': stub('export const redis = { async set(){ return "OK"; }, async eval(){ return 1; } };'),
    '../../socket': stub('export const getIo = () => null;'),
    '../../utils/bossJsonSchemas': schemasStub,
    '../../utils/validateEnum': 'validateEnum',
    '../../utils/routeHelpers.js': stub('export const calculateFleeWithGold = async (_id, {maxHp}) => ({outcome: "escaped", remainingHp: Math.max(1, Math.floor(maxHp / 2))}); export const trackAchievements = async () => {};'),
    '../utils/random': 'random',
    '../utils/pickWeighted.js': stub('export const pickWeighted = a => a[0];'),
    '../attributesService': stub('export const getPlayerProgressionState = async () => ({attributes: {evasion: 10}});'),
    '../combatStatsService': stub('export const getSkillLevel = async () => 10; export const getMainHandAttackSkill = async () => "melee";'),
    '../equipmentService': stub('export const getEquipmentStats = async () => ({});'),
    '../combatTemplateService': stub('export const getActiveTemplate = async () => [];'),
    '../hpService': stub('export const getHpState = async () => ({currentHp: 100, maxHp: 100, isRecovering: false}); export const enterRecoveringState = async () => {}; export const setHp = async () => {};'),
    '../roundTimerRegistry': timersStub,
    '../turnBankService': 'turnBank',
    '../bossLootService': 'bossLoot',
    '../chatActivityService': stub('export const broadcastBossDefeatActivity = async () => {};'),
    '../systemMessageService': stub('export const emitSystemMessage = async () => {};'),
    './systemMessageService': stub('export const emitSystemMessage = async () => {};'),
    '../playerNotifier': stub('export const notifyPlayer = async () => {};'),
    '../guildService': stub('export const addGuildXp = async () => {};'),
    './shared': 'bossShared',
    './bossEncounterService': bossFacadeBridge,
    './worldEventService': worldEventStub,
    './staticDataCacheService': cacheStub,
    './discordNotificationService': stub('export const broadcastDiscordNotification = async () => {};'),
    './pushNotificationService': stub('export const sendPush = async () => {};'),
    './lootService': stub('export const rollAndGrantLoot = async () => []; export const enrichLootWithNames = async x => x;'),
    './inventoryService': inventoryStub,
    './xpService': stub('export const grantSkillXp = async () => ({boostedXpAfterEfficiency: 0, skillLeveledUp: false, newLevel: 1});'),
    './achievementService': stub('export const checkAchievements = async () => []; export const emitAchievementNotifications = async () => {};'),
    './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = async () => false;'),
  });

  try {
    const constants = await import(source.urls.shared);
    const playerTypes = await import(source.urls.player);
    const sharedMod = await import(sharedBridge);
    for (const key of ['WORLD_EVENT_CONSTANTS', 'BOSS_ENCOUNTER_CONSTANTS', 'GUILD_CONSTANTS', 'PREMIUM_CONSTANTS', 'TURN_CONSTANTS']) {
      Object.assign(sharedMod[key], constants[key]);
    }
    sharedMod.ALL_SKILLS.push(...playerTypes.ALL_SKILLS);

    const contribution = await import(source.urls.contribution);
    const turnsMod = await import(source.urls.turns);
    const engineMod = await import(engineBridge);
    Object.assign(engineMod.impl, {
      calculateContributionScore: contribution.calculateContributionScore,
      calculateCurrentTurns: turnsMod.calculateCurrentTurns,
      calculateTimeToCapMs: turnsMod.calculateTimeToCapMs,
      calculateTurnProgress: turnsMod.calculateTurnProgress,
      spendTurns: turnsMod.spendTurns,
    });

    const bossShared = await import(source.urls.bossShared);
    const registration = await import(source.urls.registration);
    const bossLoot = await import(source.urls.bossLoot);
    const resolution = await import(source.urls.resolution);
    const facadeMod = await import(bossFacadeBridge);
    facadeMod.impl.createBossEncounter = registration.createBossEncounter;
    facadeMod.impl.checkAndResolveDueBossRounds = resolution.checkAndResolveDueBossRounds;
    const scheduler = await import(source.urls.scheduler);
    const {prisma} = await import(database);
    const {AppError} = await import(errors);
    const timers = await import(timersStub);
    const inventory = await import(inventoryStub);
    const cache = await import(cacheStub);
    const worldEvents = await import(worldEventStub);

    // Verify pinned constants and source-extracted route preconditions.
    const W = constants.WORLD_EVENT_CONSTANTS;
    assert.equal(W.BOSS_INITIAL_WAIT_MINUTES, 15);
    assert.equal(W.BOSS_ROUND_INTERVAL_MINUTES, 5);
    assert.equal(W.BOSS_SPAWN_INTERVAL_HOURS, 12);
    assert.equal(W.MAX_BOSS_ENCOUNTERS, 1);
    assert.equal(W.BOSS_SIGNUP_TURN_COST, 200);
    assert.deepEqual(W.BOSS_HP_PER_PLAYER_BY_TIER, [150, 300, 600, 1000, 1500]);
    assert.deepEqual(W.BOSS_TROPHY_DROPS['Alpha Wolf'], [{itemName: 'Alpha Wolf Fang', minQty: 2, maxQty: 4}]);
    assert.deepEqual(W.BOSS_TROPHY_DROPS['Ancient Spirit'], [{itemName: 'Spirit Essence', minQty: 2, maxQty: 4}]);
    assert.equal(constants.TURN_CONSTANTS.BANK_CAP, 64_800);

    const bossRouteText = readPinnedText(game, files.bossRoute);
    const routeHelpersText = readPinnedText(game, files.routeHelpers);
    const resolutionText = readPinnedText(game, files.resolution);
    const wrongZoneIdx = bossRouteText.indexOf("'WRONG_ZONE'");
    const recoveringIdx = bossRouteText.indexOf('assertNotRecovering(playerId)');
    const signupIdx = bossRouteText.indexOf('signUpForBossRound(');
    const progressIdx = bossRouteText.indexOf("trackProgress(playerId, 'boss_rounds', 1)");
    assert.ok(wrongZoneIdx > 0 && wrongZoneIdx < recoveringIdx && recoveringIdx < signupIdx && signupIdx < progressIdx,
      'Pinned route signup guard order changed');
    assert.ok(routeHelpersText.includes("'IS_RECOVERING'"), 'Pinned recovery error code missing');
    assert.ok(!resolutionText.includes('trackProgress'), 'Auto continuation must not call trackProgress');

    return {
      turnsMod, bossShared, registration, bossLoot, resolution, scheduler,
      prisma, AppError, engine: engineMod.impl, timers, inventory, cache, worldEvents,
    };
  } finally {
    source.close();
  }
}

const participantRow = (encounterId, playerId, overrides = {}) => ({
  id: 'row-' + encounterId + '-' + playerId,
  encounterId, playerId, roundNumber: 1, turnsCommitted: SIGNUP_COST,
  totalDamage: 0, totalHealing: 0, attacks: 0, hits: 0, crits: 0,
  autoSignUp: false, currentHp: 100, currentStamina: 130, currentMana: 70,
  threat: 0, damageAbsorbed: 0, templateRound: 0, status: 'alive',
  ...overrides,
});

const participantOutcome = (playerId, overrides = {}) => ({
  playerId, damageDealt: 10, healingDone: 0, damageTaken: 10, damageAbsorbed: 0,
  hit: true, isCritical: false, actionId: 'strike',
  hpAfter: 90, staminaAfter: 100, manaAfter: 60, templateRoundAfter: 1, isDead: false,
  ...overrides,
});

// In-memory store wired into the pinned Prisma handle for direct service execution.
function createStore(f) {
  let nextRowId = 1;
  const state = {
    encounters: new Map(),
    participants: [],
    turnBanks: new Map(),
    txCount: 0,
    mobTemplates: new Map([
      ['mob-wolf', {id: 'mob-wolf', name: 'Alpha Wolf', level: 10, hp: 650, bossBaseHp: 650, defence: 5, magicDefence: 5, evasion: 0, damageMin: 10, damageMax: 15, accuracy: 10, damageType: 'physical', bossAoeDmg: 15, familyMembers: [{mobFamily: {id: 'fam-wolf'}}]}],
      ['mob-spirit', {id: 'mob-spirit', name: 'Ancient Spirit', level: 20, hp: 1400, bossBaseHp: 1400, defence: 12, magicDefence: 12, evasion: 0, damageMin: 20, damageMax: 30, accuracy: 15, damageType: 'magic', bossAoeDmg: 30, familyMembers: [{mobFamily: {id: 'fam-spirit'}}]}],
    ]),
    itemTemplates: [
      {id: 'item-fang', name: 'Alpha Wolf Fang'},
      {id: 'item-essence', name: 'Spirit Essence'},
    ],
    recentBossStarts: [],
  };

  function reset() {
    state.encounters.clear();
    state.participants.length = 0;
    state.turnBanks.clear();
    state.txCount = 0;
    state.recentBossStarts.length = 0;
    f.timers.calls.length = 0;
    f.inventory.grants.length = 0;
    f.worldEvents.state.spawned.length = 0;
  }

  function participantMatch(row, where) {
    if (!where) return true;
    if (where.encounterId_playerId_roundNumber) {
      const k = where.encounterId_playerId_roundNumber;
      return row.encounterId === k.encounterId && row.playerId === k.playerId && row.roundNumber === k.roundNumber;
    }
    return Object.entries(where).every(([k, v]) => row[k] === v);
  }

  function makeParticipantTable(rows) {
    return {
      findUnique: ({where}) => rows.find(r => participantMatch(r, where)) ?? null,
      findMany: ({where}) => rows.filter(r => participantMatch(r, where)),
      create({data}) {
        const row = {
          id: 'part-' + nextRowId++,
          totalDamage: 0, totalHealing: 0, attacks: 0, hits: 0, crits: 0,
          threat: 0, damageAbsorbed: 0, templateRound: 0,
          ...data,
        };
        rows.push(row);
        return {...row};
      },
      update({where, data}) {
        const row = rows.find(r => r.id === where.id);
        assert.ok(row, 'participant not found');
        Object.assign(row, data);
        return {...row};
      },
      updateMany({where, data}) {
        let count = 0;
        for (const row of rows) {
          if (!participantMatch(row, where)) continue;
          for (const [k, v] of Object.entries(data)) {
            if (v && typeof v === 'object' && 'increment' in v) row[k] += v.increment;
            else row[k] = v;
          }
          count++;
        }
        return {count};
      },
    };
  }

  function makeTurnBankTable(banks) {
    return {
      findUnique: ({where}) => {
        const row = banks.get(where.playerId);
        return row ? {...row} : null;
      },
      updateMany({where, data}) {
        const row = banks.get(where.playerId);
        if (!row) return {count: 0};
        if (row.currentTurns !== where.currentTurns || row.regenProgress !== where.regenProgress ||
            row.lastRegenAt.getTime() !== where.lastRegenAt.getTime()) return {count: 0};
        Object.assign(row, data);
        return {count: 1};
      },
    };
  }

  Object.assign(f.prisma, {
    bossEncounter: {
      create({data}) {
        const row = {
          id: 'enc-' + nextRowId++,
          bossEffects: [], killedBy: null, roundSummaries: null, rewardsByPlayer: null,
          ...data,
        };
        state.encounters.set(row.id, row);
        return {...row};
      },
      findUnique({where}) {
        const row = state.encounters.get(where.id);
        return row ? {...row} : null;
      },
      findFirst({where}) {
        if (where?.event?.startedAt?.gte) {
          const cutoff = where.event.startedAt.gte.getTime();
          return state.recentBossStarts.some(ts => ts >= cutoff) ? {id: 'recent-boss'} : null;
        }
        return null;
      },
      findMany({where}) {
        return Array.from(state.encounters.values()).filter(e =>
          (!where?.status || e.status === where.status) &&
          (!where?.nextRoundAt?.lte || (e.nextRoundAt && e.nextRoundAt.getTime() <= where.nextRoundAt.lte.getTime())));
      },
      count({where}) {
        const statuses = where?.status?.in ?? [];
        return Array.from(state.encounters.values()).filter(e => statuses.includes(e.status)).length;
      },
      update({where, data}) {
        const row = state.encounters.get(where.id);
        assert.ok(row, 'encounter not found');
        Object.assign(row, data);
        return {...row};
      },
      updateMany({where, data}) {
        const row = state.encounters.get(where.id);
        if (!row || (where.roundNumber !== undefined && row.roundNumber !== where.roundNumber) ||
            (where.status !== undefined && row.status !== where.status)) return {count: 0};
        Object.assign(row, data);
        return {count: 1};
      },
    },
    bossParticipant: makeParticipantTable(state.participants),
    turnBank: makeTurnBankTable(state.turnBanks),
    player: {findUnique: ({where}) => ({id: where.id, username: 'Hero_' + where.id})},
    worldEvent: {update: async () => ({}), updateMany: async () => ({count: 1})},
    guildMember: {findMany: async () => []},
    pushSubscription: {findMany: async () => []},
    mobTemplate: {findUnique: ({where}) => state.mobTemplates.get(where.id) ?? null},
    itemTemplate: {findMany: ({where}) => state.itemTemplates.filter(t => where.name.in.includes(t.name))},
    $queryRaw: async () => [],
    $transaction: async cb => {
      state.txCount++;
      const draftParticipants = state.participants.map(r => ({...r}));
      const draftBanks = new Map(Array.from(state.turnBanks.entries(), ([k, v]) => [k, {...v}]));
      const tx = {
        bossParticipant: makeParticipantTable(draftParticipants),
        turnBank: makeTurnBankTable(draftBanks),
        player: f.prisma.player,
      };
      const result = await cb(tx);
      state.participants.splice(0, state.participants.length, ...draftParticipants);
      state.turnBanks = draftBanks;
      f.prisma.turnBank = makeTurnBankTable(state.turnBanks);
      return result;
    },
  });

  function seedBank(playerId, turns, at) {
    state.turnBanks.set(playerId, {
      playerId, currentTurns: turns, regenProgress: 0, lastRegenAt: new RealDate(at),
    });
  }

  function seedEncounter({id = 'enc-1', status = 'waiting', roundNumber = 0, nextRoundAt = BASE_EPOCH + 900_000,
    zoneTier = 1, mobId = 'mob-wolf', baseHp = 650, currentHp = 650, maxHp = 650} = {}) {
    const mob = state.mobTemplates.get(mobId);
    const enc = {
      id, eventId: 'evt-1', mobTemplateId: mobId, status, roundNumber,
      nextRoundAt: nextRoundAt === null ? null : new RealDate(nextRoundAt),
      baseHp, currentHp, maxHp, bossEffects: [], killedBy: null, roundSummaries: null, rewardsByPlayer: null,
      event: {zoneId: 'zone-1', title: mob.name + ' Appears', zone: {name: 'Deep Forest', difficulty: zoneTier}},
      mobTemplate: mob,
    };
    state.encounters.set(id, enc);
    return enc;
  }

  return {state, reset, seedBank, seedEncounter};
}

export async function corpus(game) {
  const f = await loadFixture(game);
  const store = createStore(f);
  const inputs = [], outputs = [], marks = {};
  const validByVerb = {}, provenance = {direct: 0, sourceExtracted: 0, derived: 0, localOnly: 0};
  let refused = 0;
  const serviceChecks = {
    existingAutoTogglePreservesResources: 0,
    lateWaitingSignupActivates: 0,
    missingAndExpiredSignupRefused: 0,
    manualVsAutoDistinction: 0,
    mixedDeathAutoContinuation: 0,
    emptyZoneConsumesAttemptCooldown: 0,
    bothBossTrophiesVerified: 0,
    earlierContributorRewarded: 0,
    nonVictoryZeroTrophies: 0,
    healthRoundedToZero: 0,
    divisionOrderDecided: 0,
    nullAndEndedDueRefused: 0,
    leadingZeroCases: 0,
  };

  function add(kind, cmd, expectedOut, mark) {
    if (mark) marks[mark] = inputs.length;
    if (expectedOut === 'ERR') {
      refused++;
    } else {
      const verb = cmd.split('\t')[0];
      validByVerb[verb] = (validByVerb[verb] ?? 0) + 1;
    }
    provenance[kind]++;
    inputs.push(cmd);
    outputs.push(expectedOut);
  }

  // -------------------------------------------------------------------------
  // 1. TIME: initial 15m (registration.ts) and follow-up 5m (resolution.ts)
  // -------------------------------------------------------------------------
  async function observeTime(now, first, mark) {
    const expected = spec.time(BigInt(now), first);
    assert.ok(expected !== null);
    let observed;
    if (first) {
      store.reset();
      const enc = await withClock(now, () => f.registration.createBossEncounter('evt-t', 'mob-wolf', 650));
      assert.equal(enc.roundNumber, 0);
      assert.equal(enc.status, 'waiting');
      observed = BigInt(RealDate.parse(enc.nextRoundAt));
    } else {
      store.reset();
      store.seedEncounter({id: 'enc-t', status: 'in_progress', roundNumber: 0, nextRoundAt: now});
      store.state.participants.push(participantRow('enc-t', 'p1'));
      f.engine.resolveBossRound = () => ({
        bossHpAfter: 100, bossDefeated: false, allPlayersDead: false, bossActiveEffectsAfter: [],
        threatTableAfter: [{playerId: 'p1', threat: 10}],
        participantResults: [participantOutcome('p1', {damageDealt: 50})],
      });
      await withClock(now, () => f.resolution.resolveBossRound('enc-t', null));
      observed = BigInt(store.state.encounters.get('enc-t').nextRoundAt.getTime());
    }
    assert.equal(observed, expected);
    add('direct', `TIME\t${now}\t${+first}`, String(observed), mark);
  }

  for (const now of [0, 1, BASE_EPOCH, 4_102_444_799_999, JS_DATE_MAX - 900_000]) {
    await observeTime(now, true, now === BASE_EPOCH ? 'timeFirst' : undefined);
    await observeTime(now, false, now === BASE_EPOCH ? 'timeFollowup' : undefined);
  }
  for (const [now, first] of [
    [1n << 32n, 0], [1n << 32n, 1],
    [(1n << 53n) - 1n, 0], [(1n << 53n) - 1n, 1],
    [1n << 53n, 0], [1n << 53n, 1],
    [1n << 63n, 0], [1n << 63n, 1],
    [max64 - FIRST_WAIT_MS, 1],
    [max64 - FIRST_WAIT_MS + 1n, 0],
    [max64 - NEXT_WAIT_MS, 0],
  ]) {
    const out = spec.time(now, Boolean(first));
    assert.ok(out !== null);
    add('derived', `TIME\t${now}\t${first}`, String(out));
  }

  // -------------------------------------------------------------------------
  // 2. DUE: shared.ts isBossEncounterDue (before, at, after; inactive; u64)
  // -------------------------------------------------------------------------
  await withClock(BASE_EPOCH, () => {
    assert.equal(f.bossShared.isBossEncounterDue(null), false);
    assert.equal(f.bossShared.isBossEncounterDue({id: 'e', status: 'in_progress', nextRoundAt: null}), false);
    assert.equal(f.bossShared.isBossEncounterDue({id: 'e', status: 'defeated', nextRoundAt: new RealDate(BASE_EPOCH)}), false);
    assert.equal(f.bossShared.isBossEncounterDue({id: 'e', status: 'expired', nextRoundAt: new RealDate(BASE_EPOCH)}), false);
    serviceChecks.nullAndEndedDueRefused += 4;
  });

  for (const [at, now] of [
    [0, 0], [0, 1], [1, 0], [1, 1],
    [BASE_EPOCH + 900_000, BASE_EPOCH + 899_999],
    [BASE_EPOCH + 900_000, BASE_EPOCH + 900_000],
    [BASE_EPOCH + 900_000, BASE_EPOCH + 900_001],
    [JS_DATE_MAX, JS_DATE_MAX - 1], [JS_DATE_MAX, JS_DATE_MAX],
  ]) {
    for (const active of [0, 1]) {
      const observed = await withClock(now, () => +f.bossShared.isBossEncounterDue({
        id: 'due-1',
        status: active ? 'in_progress' : 'waiting',
        nextRoundAt: new RealDate(at),
      }));
      assert.equal(observed, spec.due(Boolean(active), BigInt(at), BigInt(now)));
      const mark = (at === BASE_EPOCH + 900_000 && now === BASE_EPOCH + 900_000)
        ? (active ? 'dueAtActive' : 'dueAtInactive') : undefined;
      add('direct', `DUE\t${active}\t${at}\t${now}`, String(observed), mark);
    }
  }
  const bigAt = (1n << 53n) + 1n;
  for (const [at, now] of [
    [bigAt, bigAt - 1n], [bigAt, bigAt], [bigAt, bigAt + 1n],
    [max64, max64 - 1n], [max64, max64], [max64 - 1n, max64],
    [0n, max64], [max64, 0n],
  ]) {
    for (const active of [0, 1]) {
      add('derived', `DUE\t${active}\t${at}\t${now}`, String(spec.due(Boolean(active), at, now)));
    }
  }

  // -------------------------------------------------------------------------
  // 3. SPAWN: eventSchedulerService.ts checkAndSpawnBoss
  // -------------------------------------------------------------------------
  async function observeSpawn(occupied, attemptAge, hasStart, startAge, mark) {
    const now = BASE_EPOCH + 100_000_000;
    store.reset();
    f.scheduler._resetBossSpawnTimer();
    f.cache.state.zones = [{id: 'zone-1', name: 'Deep Forest', zoneType: 'wild'}];
    f.cache.state.bossMobs = [store.state.mobTemplates.get('mob-wolf')];

    // Prime lastBossSpawnAt = now - attemptAge via an empty-boss-family attempt.
    f.cache.state.zoneFamilies = new Map([['zone-1', []]]);
    await withClock(now - attemptAge, () => withDraws([0], () => f.scheduler.checkAndSpawnBoss(null)));
    assert.equal(f.worldEvents.state.spawned.length, 0);

    f.cache.state.zoneFamilies = new Map([['zone-1', [{mobFamily: {members: [{mobTemplateId: 'mob-wolf'}]}}]]]);
    if (occupied) store.seedEncounter({id: 'enc-occ', status: hasStart ? 'in_progress' : 'waiting'});
    if (hasStart) store.state.recentBossStarts.push(now - startAge);

    await withClock(now, () => withDraws([0, 0], () => f.scheduler.checkAndSpawnBoss(null)));
    const spawned = +(f.worldEvents.state.spawned.length === 1);
    assert.equal(spawned, spec.spawn(Boolean(occupied), BigInt(attemptAge), Boolean(hasStart), BigInt(startAge)));
    add('direct', `SPAWN\t${occupied}\t${attemptAge}\t${hasStart}\t${startAge}`, String(spawned), mark);
  }

  // Service check: attempted wild zone with no boss still consumes the 12h attempt interval.
  {
    store.reset();
    f.scheduler._resetBossSpawnTimer();
    f.cache.state.zones = [{id: 'zone-empty', name: 'Quiet Glen', zoneType: 'wild'}];
    f.cache.state.bossMobs = [store.state.mobTemplates.get('mob-wolf')];
    f.cache.state.zoneFamilies = new Map([['zone-empty', []]]);
    await withClock(BASE_EPOCH, () => withDraws([0], () => f.scheduler.checkAndSpawnBoss(null)));
    f.cache.state.zoneFamilies = new Map([['zone-empty', [{mobFamily: {members: [{mobTemplateId: 'mob-wolf'}]}}]]]);
    await withClock(BASE_EPOCH + 43_199_999, () => withDraws([0, 0], () => f.scheduler.checkAndSpawnBoss(null)));
    assert.equal(f.worldEvents.state.spawned.length, 0);
    await withClock(BASE_EPOCH + 43_200_000, () => withDraws([0, 0], () => f.scheduler.checkAndSpawnBoss(null)));
    assert.equal(f.worldEvents.state.spawned.length, 1);
    serviceChecks.emptyZoneConsumesAttemptCooldown++;
  }

  const spawnAges = [0, 43_199_999, 43_200_000, 43_200_001];
  for (const occupied of [0, 1]) {
    for (const attemptAge of spawnAges) {
      for (const hasStart of [0, 1]) {
        for (const startAge of hasStart ? spawnAges : [0, 43_200_000]) {
          const mark =
            !occupied && attemptAge === 43_200_000 && !hasStart && startAge === 0 ? 'spawnAttemptEdge'
            : !occupied && attemptAge === 43_200_000 && hasStart && startAge === 43_200_000 ? 'spawnPersistedEdge'
            : occupied && attemptAge === 43_200_000 && !hasStart && startAge === 0 ? 'spawnOccupied'
            : undefined;
          await observeSpawn(occupied, attemptAge, hasStart, startAge, mark);
        }
      }
    }
  }
  for (const [occupied, attemptAge, hasStart, startAge] of [
    [0, 1n << 53n, 0, 0n],
    [0, max64, 0, max64],
    [0, max64, 1, COOLDOWN_MS],
    [0, max64, 1, COOLDOWN_MS + 1n],
    [0, max64, 1, max64],
    [0, COOLDOWN_MS - 1n, 1, max64],
    [1, max64, 1, max64],
  ]) {
    const out = spec.spawn(Boolean(occupied), attemptAge, Boolean(hasStart), startAge);
    add('derived', `SPAWN\t${occupied}\t${attemptAge}\t${hasStart}\t${startAge}`, String(out));
  }

  // -------------------------------------------------------------------------
  // 4. JOIN: registration.ts signUpForBossRound + routes/boss.ts preconditions
  // -------------------------------------------------------------------------
  // Existing signup toggles ONLY autoSignUp, retains HP/resources, spends 0 turns even at 0.
  {
    store.reset();
    store.seedEncounter({id: 'enc-pref', status: 'in_progress', roundNumber: 1, nextRoundAt: BASE_EPOCH + 300_000});
    store.seedBank('p-pref', 0, BASE_EPOCH);
    const snapshotBefore = participantRow('enc-pref', 'p-pref', {
      id: 'part-existing', roundNumber: 2, totalDamage: 45, totalHealing: 12, attacks: 3, hits: 2, crits: 1,
      autoSignUp: true, currentHp: 77, currentStamina: 33, currentMana: 19,
      threat: 120, damageAbsorbed: 15, templateRound: 2,
    });
    store.state.participants.push({...snapshotBefore});
    const off = await withClock(BASE_EPOCH, () => f.registration.signUpForBossRound('enc-pref', 'p-pref', 999, false));
    assert.equal(store.state.txCount, 0, 'Existing signup must not start a debit transaction');
    assert.equal(store.state.turnBanks.get('p-pref').currentTurns, 0);
    assert.deepEqual(off, {...snapshotBefore, autoSignUp: false});
    const on = await withClock(BASE_EPOCH, () => f.registration.signUpForBossRound('enc-pref', 'p-pref', 555, true));
    assert.equal(store.state.txCount, 0);
    assert.equal(store.state.turnBanks.get('p-pref').currentTurns, 0);
    assert.deepEqual(on, {...snapshotBefore, autoSignUp: true});
    serviceChecks.existingAutoTogglePreservesResources += 2;
  }

  // Waiting fight past its initial deadline still accepts first signup, activates, and becomes due.
  {
    store.reset();
    const pastDeadline = BASE_EPOCH - 10_000;
    store.seedEncounter({id: 'enc-late', status: 'waiting', roundNumber: 0, nextRoundAt: pastDeadline});
    store.seedBank('p-late', 200, BASE_EPOCH);
    await withClock(BASE_EPOCH, async () => {
      assert.equal(f.bossShared.isBossEncounterDue(store.state.encounters.get('enc-late')), false);
      await f.registration.signUpForBossRound('enc-late', 'p-late', 95, false);
      assert.equal(store.state.encounters.get('enc-late').status, 'in_progress');
      assert.equal(f.bossShared.isBossEncounterDue(store.state.encounters.get('enc-late')), true);
    });
    serviceChecks.lateWaitingSignupActivates++;
  }

  // Missing encounter and expired encounter refusals in registration.ts.
  {
    store.reset();
    await assert.rejects(withClock(BASE_EPOCH, () => f.registration.signUpForBossRound('missing', 'p1', 100, false)),
      {code: 'NOT_FOUND'});
    store.seedEncounter({id: 'enc-exp', status: 'expired', roundNumber: 0, nextRoundAt: BASE_EPOCH});
    store.seedBank('p1', 200, BASE_EPOCH);
    await assert.rejects(withClock(BASE_EPOCH, () => f.registration.signUpForBossRound('enc-exp', 'p1', 100, false)),
      {code: 'ENCOUNTER_ENDED'});
    assert.equal(store.state.turnBanks.get('p1').currentTurns, 200);
    serviceChecks.missingAndExpiredSignupRefused += 2;
  }

  async function observeJoinDirect(ended, existing, turns, mark) {
    store.reset();
    store.seedEncounter({id: 'enc-j', status: ended ? 'defeated' : 'waiting', roundNumber: 0, nextRoundAt: BASE_EPOCH + 900_000});
    store.seedBank('p1', turns, BASE_EPOCH);
    if (existing) {
      store.state.participants.push(participantRow('enc-j', 'p1', {
        id: 'part-j', autoSignUp: true, currentHp: 61, currentStamina: 27, currentMana: 14, threat: 55, templateRound: 1,
      }));
    }
    let code;
    try {
      const row = await withClock(BASE_EPOCH, () => f.registration.signUpForBossRound('enc-j', 'p1', 88, false));
      if (existing) {
        assert.equal(store.state.txCount, 0);
        assert.equal(row.autoSignUp, false);
        assert.deepEqual([row.currentHp, row.currentStamina, row.currentMana, row.threat, row.templateRound],
          [61, 27, 14, 55, 1]);
        code = 1;
      } else {
        assert.equal(store.state.txCount, 1);
        assert.deepEqual([row.currentHp, row.currentStamina, row.currentMana, row.turnsCommitted, row.status],
          [88, 130, 70, SIGNUP_COST, 'alive']);
        assert.equal(store.state.encounters.get('enc-j').status, 'in_progress');
        assert.equal(f.timers.calls.at(-1)?.op, 'schedule');
        code = 0;
      }
    } catch (err) {
      assert.ok(err instanceof f.AppError);
      if (err.code === 'ENCOUNTER_ENDED') code = 4;
      else if (err.code === 'INSUFFICIENT_TURNS') {
        assert.equal(store.state.encounters.get('enc-j').status, 'waiting');
        code = 5;
      } else {
        throw err;
      }
    }
    const remaining = store.state.turnBanks.get('p1').currentTurns;
    assert.deepEqual([code, remaining], spec.join(true, false, Boolean(ended), Boolean(existing), turns));
    add('direct', `JOIN\t1\t0\t${ended}\t${existing}\t${turns}`, `${code}\t${remaining}`, mark);
  }

  for (const sameZone of [0, 1]) {
    for (const recovering of [0, 1]) {
      for (const ended of [0, 1]) {
        for (const existing of [0, 1]) {
          for (const turns of [0, 199, 200, 201, 64_800]) {
            const mark =
              sameZone && !recovering && !ended && existing && turns === 200 ? 'joinExistingPaid'
              : sameZone && !recovering && !ended && existing && turns === 0 ? 'joinExistingZero'
              : sameZone && !recovering && !ended && !existing && turns === 199 ? 'joinCost199'
              : sameZone && !recovering && !ended && !existing && turns === 200 ? 'joinNew200'
              : !sameZone && recovering && ended && existing && turns === 0 ? 'joinPrecedence'
              : undefined;
            if (sameZone && !recovering) {
              await observeJoinDirect(ended, existing, turns, mark);
            } else {
              const [code, remaining] = spec.join(Boolean(sameZone), Boolean(recovering), Boolean(ended), Boolean(existing), turns);
              add('sourceExtracted', `JOIN\t${sameZone}\t${recovering}\t${ended}\t${existing}\t${turns}`, `${code}\t${remaining}`, mark);
            }
          }
        }
      }
    }
  }
  // Above TURN_CONSTANTS.BANK_CAP (64800), turnBankService clamps while spendTurns(turns, 200) is exact u32.
  for (const turns of [64_801, 1_000_000, max32]) {
    assert.equal(f.turnsMod.spendTurns(turns, SIGNUP_COST), turns - SIGNUP_COST);
    for (const [sz, rec, end, ex] of [[1, 0, 0, 0], [1, 0, 0, 1], [1, 0, 1, 0], [1, 1, 0, 0], [0, 0, 0, 0]]) {
      const [code, remaining] = spec.join(Boolean(sz), Boolean(rec), Boolean(end), Boolean(ex), turns);
      add('derived', `JOIN\t${sz}\t${rec}\t${end}\t${ex}\t${turns}`, `${code}\t${remaining}`);
    }
  }

  // -------------------------------------------------------------------------
  // 5. AUTO: resolution.ts auto-continuation + manual vs auto distinction
  // -------------------------------------------------------------------------
  // Mixed-death single-round test directly exercising resolution.ts:
  // p1 (alive+opted+200) renews carrying post-round state; p2 (dead), p3 (not opted), p4 (199 turns) do not.
  {
    store.reset();
    store.seedEncounter({id: 'enc-mix', status: 'in_progress', roundNumber: 0, nextRoundAt: BASE_EPOCH});
    for (const [id, autoSignUp, turns] of [['p1', true, 200], ['p2', true, 200], ['p3', false, 200], ['p4', true, 199]]) {
      store.seedBank(id, turns, BASE_EPOCH);
      store.state.participants.push(participantRow('enc-mix', id, {autoSignUp}));
    }
    f.engine.resolveBossRound = () => ({
      bossHpAfter: 400, bossDefeated: false, allPlayersDead: false, bossActiveEffectsAfter: [],
      threatTableAfter: [
        {playerId: 'p1', threat: 85}, {playerId: 'p2', threat: 10},
        {playerId: 'p3', threat: 40}, {playerId: 'p4', threat: 25},
      ],
      participantResults: [
        participantOutcome('p1', {damageDealt: 85, damageTaken: 35, hpAfter: 65, staminaAfter: 42, manaAfter: 17, templateRoundAfter: 3}),
        participantOutcome('p2', {damageTaken: 100, hpAfter: 0, staminaAfter: 90, manaAfter: 50, isDead: true}),
        participantOutcome('p3', {damageDealt: 40, damageTaken: 20, hpAfter: 80, staminaAfter: 80, manaAfter: 60}),
        participantOutcome('p4', {damageDealt: 25, damageTaken: 15, hpAfter: 85, staminaAfter: 85, manaAfter: 65}),
      ],
    });
    await withClock(BASE_EPOCH, () => f.resolution.resolveBossRound('enc-mix', null));
    const r2 = store.state.participants.filter(p => p.roundNumber === 2);
    assert.equal(r2.length, 1);
    assert.equal(r2[0].playerId, 'p1');
    // Distinct from manual signup (which refills stamina/mana to 130/70 and resets threat/templateRound to 0/0):
    assert.deepEqual([r2[0].currentHp, r2[0].currentStamina, r2[0].currentMana, r2[0].threat, r2[0].templateRound, r2[0].autoSignUp],
      [65, 42, 17, 85, 3, true]);
    assert.equal(store.state.turnBanks.get('p1').currentTurns, 0);
    assert.equal(store.state.turnBanks.get('p2').currentTurns, 200);
    assert.equal(store.state.turnBanks.get('p3').currentTurns, 200);
    assert.equal(store.state.turnBanks.get('p4').currentTurns, 199);
    serviceChecks.mixedDeathAutoContinuation++;
    serviceChecks.manualVsAutoDistinction++;
  }

  async function observeAutoDirect(continuing, alive, opted, turns, mark) {
    store.reset();
    store.seedEncounter({id: 'enc-a', status: 'in_progress', roundNumber: 0, nextRoundAt: BASE_EPOCH});
    store.seedBank('p1', turns, BASE_EPOCH);
    store.state.participants.push(participantRow('enc-a', 'p1', {autoSignUp: Boolean(opted)}));
    // Add a living non-opted ally for individual KO while continuing so it is not a wipe.
    const hasAlly = !alive && continuing;
    if (hasAlly) store.state.participants.push(participantRow('enc-a', 'ally'));
    f.engine.resolveBossRound = () => ({
      bossHpAfter: continuing ? 100 : 0,
      bossDefeated: !continuing && alive,
      allPlayersDead: !continuing && !alive,
      bossActiveEffectsAfter: [],
      threatTableAfter: [{playerId: 'p1', threat: 50}, ...(hasAlly ? [{playerId: 'ally', threat: 10}] : [])],
      participantResults: [
        participantOutcome('p1', {
          damageDealt: 50, damageTaken: alive ? 10 : 100,
          hpAfter: alive ? 90 : 0, staminaAfter: 55, manaAfter: 25, templateRoundAfter: 2, isDead: !alive,
        }),
        ...(hasAlly ? [participantOutcome('ally', {damageTaken: 0, hpAfter: 100, staminaAfter: 120, manaAfter: 70})] : []),
      ],
    });
    await withClock(BASE_EPOCH, () => withDraws([0, 0.99], () => f.resolution.resolveBossRound('enc-a', null)));
    const renewed = +store.state.participants.some(p => p.playerId === 'p1' && p.roundNumber === 2);
    const remaining = store.state.turnBanks.get('p1').currentTurns;
    assert.deepEqual([renewed, remaining], spec.auto(Boolean(continuing), Boolean(alive), Boolean(opted), turns));
    add('direct', `AUTO\t${continuing}\t${alive}\t${opted}\t${turns}`, `${renewed}\t${remaining}`, mark);
  }

  for (const continuing of [0, 1]) {
    for (const alive of [0, 1]) {
      for (const opted of [0, 1]) {
        for (const turns of [0, 199, 200, 201, 64_800]) {
          const mark =
            continuing && !alive && opted && turns === 200 ? 'autoDead'
            : continuing && alive && opted && turns === 200 ? 'autoRenewed'
            : undefined;
          await observeAutoDirect(continuing, alive, opted, turns, mark);
        }
      }
    }
  }
  for (const turns of [64_801, max32]) {
    for (const [c, a, o] of [[1, 1, 1], [1, 1, 0], [1, 0, 1], [0, 1, 1]]) {
      const [ok, rem] = spec.auto(Boolean(c), Boolean(a), Boolean(o), turns);
      add('derived', `AUTO\t${c}\t${a}\t${o}\t${turns}`, `${ok}\t${rem}`);
    }
  }

  // -------------------------------------------------------------------------
  // 6. END: resolution.ts empty round, continue, wipe (precedence), victory
  // -------------------------------------------------------------------------
  async function observeEndDirect(count, defeated, wiped, mark) {
    store.reset();
    store.seedEncounter({id: 'enc-e', status: 'in_progress', roundNumber: 0, nextRoundAt: BASE_EPOCH});
    for (let i = 1; i <= count; i++) store.state.participants.push(participantRow('enc-e', 'p' + i));
    f.engine.resolveBossRound = () => ({
      bossHpAfter: defeated ? 0 : 100,
      bossDefeated: Boolean(defeated),
      allPlayersDead: Boolean(wiped),
      bossActiveEffectsAfter: [],
      threatTableAfter: Array.from({length: count}, (_, i) => ({playerId: 'p' + (i + 1), threat: 10})),
      participantResults: Array.from({length: count}, (_, i) =>
        participantOutcome('p' + (i + 1), {damageTaken: wiped ? 100 : 10, hpAfter: wiped ? 0 : 90, isDead: Boolean(wiped)})),
    });
    const draws = Array.from({length: Math.max(1, count * 2)}, () => 0.5);
    const res = await withClock(BASE_EPOCH, () => withDraws(draws, () => f.resolution.resolveBossRound('enc-e', null)));
    const enc = store.state.encounters.get('enc-e');
    let outcome;
    if (res === null) {
      assert.equal(enc.roundNumber, 0);
      outcome = 0;
    } else if (enc.status === 'waiting') {
      assert.equal(res.bossDefeated, false);
      assert.equal(enc.nextRoundAt.getTime(), BASE_EPOCH + 300_000);
      assert.equal(f.inventory.grants.length, 0);
      outcome = 2;
    } else if (enc.status === 'defeated') {
      assert.equal(res.bossDefeated, true);
      assert.equal(enc.nextRoundAt, null);
      outcome = 3;
    } else {
      assert.equal(enc.status, 'in_progress');
      assert.equal(enc.nextRoundAt.getTime(), BASE_EPOCH + 300_000);
      assert.equal(f.inventory.grants.length, 0);
      outcome = 1;
    }
    assert.equal(outcome, spec.end(count, Boolean(defeated), Boolean(wiped)));
    add('direct', `END\t${count}\t${defeated}\t${wiped}`, String(outcome), mark);
  }

  for (const count of [0, 1, 2, 8, 64]) {
    for (const defeated of [0, 1]) {
      for (const wiped of [0, 1]) {
        const mark =
          count === 0 && !defeated && !wiped ? 'endEmpty'
          : count === 1 && defeated && wiped ? 'endWipePrecedence'
          : undefined;
        await observeEndDirect(count, defeated, wiped, mark);
      }
    }
  }

  // -------------------------------------------------------------------------
  // 7. HP and LEFT: resolution.ts scales the maximum by clamped tier and group
  //    size 1..64, then rescales the health that is left
  // -------------------------------------------------------------------------
  async function observeHealth(tier, count, hp, cap) {
    store.reset();
    store.seedEncounter({id: 'enc-h', status: 'in_progress', roundNumber: 0, nextRoundAt: BASE_EPOCH,
      zoneTier: tier, baseHp: 650, currentHp: hp, maxHp: cap});
    for (let i = 1; i <= count; i++) store.state.participants.push(participantRow('enc-h', 'p' + i));
    let observedMaxHp = null, observedCurrentHp = null;
    f.engine.resolveBossRound = input => {
      observedMaxHp = input.boss.maxHp;
      observedCurrentHp = input.boss.hp;
      return {
        bossHpAfter: input.boss.hp, bossDefeated: false, allPlayersDead: false, bossActiveEffectsAfter: [],
        threatTableAfter: input.threatTable,
        participantResults: input.participants.map(p =>
          participantOutcome(p.playerId, {damageDealt: 0, damageTaken: 0, hit: false, actionId: 'defend', hpAfter: p.hp, staminaAfter: p.stamina, manaAfter: p.mana})),
      };
    };
    await withClock(BASE_EPOCH, () => f.resolution.resolveBossRound('enc-h', null));
    const expected = spec.hp(tier, count);
    assert.equal(observedMaxHp, expected);
    assert.equal(observedCurrentHp, spec.left(hp, cap, expected));
    return [observedMaxHp, observedCurrentHp];
  }

  for (const tier of [0, 1, 2, 3, 4, 5, 6, 100, max32]) {
    for (const count of [1, 8, 64]) {
      const mark = tier === 0 && count === 1 ? 'hpClampLow' : tier === max32 && count === 64 ? 'hpClampHigh' : undefined;
      const [maximum] = await observeHealth(tier, count, 325, 650);
      add('direct', `HP\t${tier}\t${count}`, String(maximum), mark);
    }
  }

  async function observeLeft(tier, count, hp, cap, mark) {
    const [maximum, left] = await observeHealth(tier, count, hp, cap);
    if (hp > 0 && left === 0) serviceChecks.healthRoundedToZero++;
    if (cap > 0 && left !== Math.round(maximum * hp / cap)) serviceChecks.divisionOrderDecided++;
    add('direct', `LEFT\t${hp}\t${cap}\t${maximum}`, String(left), mark);
  }

  // Alpha Wolf first fights in a tier 2 or 3 zone, Ancient Spirit in tier 3. Later
  // rounds start from the maximum of the round before.
  for (const [tier, bases] of [[2, [650]], [3, [650, 1400]]]) {
    for (const cap of [...bases, spec.hp(tier, 1), spec.hp(tier, 4), spec.hp(tier, 64)]) {
      for (const count of [1, 3, 64]) {
        for (const hp of [0, 1, 2, cap >> 1, cap - 1, cap]) {
          const mark = tier === 3 && cap === 2400 && count === 1 && hp === 1 ? 'leftNothing' : undefined;
          await observeLeft(tier, count, hp, cap, mark);
        }
      }
    }
  }
  // Multiplying first would give one more in each of these.
  for (const [tier, count, hp, cap] of [[1, 1, 55, 300], [2, 1, 55, 600], [2, 3, 41, 600],
    [3, 1, 55, 1200], [3, 5, 46, 2400], [4, 3, 9, 2000], [5, 1, 203, 1400]]) {
    await observeLeft(tier, count, hp, cap, tier === 2 && count === 1 ? 'leftOrder' : undefined);
  }
  assert.ok(serviceChecks.divisionOrderDecided >= 7 && serviceChecks.healthRoundedToZero > 0);
  await observeLeft(2, 2, 0, 0, 'leftUnset');
  await observeLeft(2, 2, 650, 0);

  // -------------------------------------------------------------------------
  // 8. DROP: bossLootService.ts distributeBossLoot + resolution.ts non-victory
  // -------------------------------------------------------------------------
  // Earlier-round contributor absent from final round still receives trophy on victory.
  {
    store.reset();
    store.seedEncounter({id: 'enc-early', status: 'in_progress', roundNumber: 1, nextRoundAt: BASE_EPOCH, mobId: 'mob-spirit'});
    store.state.participants.push(
      participantRow('enc-early', 'early-p1', {roundNumber: 1, totalDamage: 200, attacks: 1, hits: 1, threat: 200, templateRound: 1}),
      participantRow('enc-early', 'final-p2', {roundNumber: 2}),
    );
    f.engine.resolveBossRound = () => ({
      bossHpAfter: 0, bossDefeated: true, allPlayersDead: false, bossActiveEffectsAfter: [],
      threatTableAfter: [{playerId: 'final-p2', threat: 150}],
      participantResults: [participantOutcome('final-p2', {damageDealt: 150, damageTaken: 0, hpAfter: 100, staminaAfter: 90, manaAfter: 50})],
    });
    await withClock(BASE_EPOCH, () => withDraws([0.05, 0.99, 0.95, 0.99], () => f.resolution.resolveBossRound('enc-early', null)));
    assert.deepEqual(f.inventory.grants, [
      {playerId: 'early-p1', itemTemplateId: 'item-essence', quantity: 2},
      {playerId: 'final-p2', itemTemplateId: 'item-essence', quantity: 4},
    ]);
    serviceChecks.earlierContributorRewarded++;
  }

  for (const won of [0, 1]) {
    for (const contributed of [0, 1]) {
      for (const draw of [0, 1, 2]) {
        const unit = (draw + 0.25) / 3;
        let observed = 0;
        if (won) {
          for (const [mobId, itemId, itemName] of [
            ['mob-wolf', 'item-fang', 'Alpha Wolf Fang'],
            ['mob-spirit', 'item-essence', 'Spirit Essence'],
          ]) {
            store.reset();
            const contributors = [{
              playerId: contributed ? 'actor' : 'other',
              totalDamage: 100, totalHealing: 0, damageAbsorbed: 0, roundsSurvived: 1, attackSkill: 'melee',
            }];
            const rewards = await withDraws([unit, 0.99], () => f.bossLoot.distributeBossLoot(mobId, 10, contributors, 1));
            const granted = f.inventory.grants.find(g => g.playerId === 'actor');
            observed = granted ? granted.quantity : 0;
            if (contributed) {
              assert.equal(granted.itemTemplateId, itemId);
              assert.equal(rewards.actor.loot.find(x => x.itemName === itemName)?.quantity, observed);
            } else {
              assert.equal(rewards.actor, undefined);
            }
          }
          if (contributed) serviceChecks.bothBossTrophiesVerified++;
        } else {
          // Verify directly through resolution.ts that non-victory (continue/wipe) grants 0 trophies.
          store.reset();
          store.seedEncounter({id: 'enc-nv', status: 'in_progress', roundNumber: 0, nextRoundAt: BASE_EPOCH});
          const pid = contributed ? 'actor' : 'other';
          store.state.participants.push(participantRow('enc-nv', pid));
          const wiped = draw === 2;
          f.engine.resolveBossRound = () => ({
            bossHpAfter: 300, bossDefeated: false, allPlayersDead: wiped, bossActiveEffectsAfter: [],
            threatTableAfter: [{playerId: pid, threat: 20}],
            participantResults: [participantOutcome(pid, {hpAfter: wiped ? 0 : 80, isDead: wiped})],
          });
          await withClock(BASE_EPOCH, () => f.resolution.resolveBossRound('enc-nv', null));
          assert.equal(f.inventory.grants.length, 0);
          observed = 0;
          serviceChecks.nonVictoryZeroTrophies++;
        }
        assert.equal(observed, spec.drop(Boolean(won), Boolean(contributed), draw));
        const mark =
          won && !contributed && draw === 0 ? 'dropNoContrib'
          : won && contributed && draw === 2 ? 'dropMax'
          : undefined;
        add('direct', `DROP\t${won}\t${contributed}\t${draw}`, String(observed), mark);
      }
    }
  }

  // -------------------------------------------------------------------------
  // 9. Valid ASCII leading zeros across all 9 verbs
  // -------------------------------------------------------------------------
  const leadingZeros = [
    ['TIME\t0000\t01', String(spec.time(0n, true))],
    ['TIME\t00000000000000000001\t00', String(spec.time(1n, false))],
    ['DUE\t01\t0010\t0010', String(spec.due(true, 10n, 10n))],
    ['SPAWN\t00\t043200000\t01\t043200001', String(spec.spawn(false, 43_200_000n, true, 43_200_001n))],
    ['JOIN\t01\t00\t00\t00\t00200', spec.join(true, false, false, false, 200).join('\t')],
    ['AUTO\t01\t01\t01\t000200', spec.auto(true, true, true, 200).join('\t')],
    ['END\t0001\t00\t00', String(spec.end(1, false, false))],
    ['HP\t00002\t0008', String(spec.hp(2, 8))],
    ['LEFT\t0325\t00650\t01200', String(spec.left(325, 650, 1200))],
    ['DROP\t01\t01\t02', String(spec.drop(true, true, 2))],
  ];
  for (const [cmd, out] of leadingZeros) {
    serviceChecks.leadingZeroCases++;
    add('localOnly', cmd, out);
  }

  // -------------------------------------------------------------------------
  // 10. Strict protocol refusal (ERR): invalid verbs, arity, signs, bools,
  //     ranges, u32/u64/TIME overflows, and malformed numbers
  // -------------------------------------------------------------------------
  const invalidCases = [
    // TIME overflows (must be refused)
    [`TIME\t${max64 - FIRST_WAIT_MS + 1n}\t1`, 'timeOverflow'],
    [`TIME\t${max64 - NEXT_WAIT_MS + 1n}\t0`],
    [`TIME\t${max64}\t0`],
    [`TIME\t${max64}\t1`],
    // Unknown / malformed verbs
    ['PING', 'invalidVerb'],
    ['time\t0\t0'],
    ['TIME 0 0'],
    [' TIME\t0\t0'],
    // Missing arguments (truncated)
    ['TIME'], ['TIME\t0'], ['DUE\t1\t0'], ['SPAWN\t0\t0\t0'],
    ['JOIN\t1\t0\t0\t0'], ['AUTO\t1\t1\t1'], ['END\t1\t0'], ['HP\t1'], ['LEFT\t1\t1'], ['DROP\t1\t1'],
    // Extra tokens / trailing tab / empty middle token
    ['TIME\t0\t0\t0'], ['TIME\t0\t0\t'], ['TIME\t\t0'],
    ['DUE\t1\t0\t0\t0'], ['SPAWN\t0\t0\t0\t0\t0'], ['JOIN\t1\t0\t0\t0\t200\t0'],
    ['AUTO\t1\t1\t1\t200\t0'], ['END\t1\t0\t0\t0'], ['HP\t1\t1\t1'], ['HP\t1\t'], ['LEFT\t1\t1\t1\t1'], ['DROP\t1\t1\t0\t0'],
    // Signed numbers
    ['TIME\t-1\t0'], ['TIME\t+1\t0'], ['DUE\t1\t-0\t0'], ['SPAWN\t0\t+0\t0\t0'],
    ['JOIN\t1\t0\t0\t0\t-200'], ['AUTO\t1\t1\t1\t+200'], ['END\t-1\t0\t0'], ['HP\t-1\t1'], ['LEFT\t-0\t1\t1'], ['DROP\t1\t1\t-0'],
    // Invalid booleans
    ['TIME\t0\t2'], ['TIME\t0\ttrue'], ['DUE\t2\t0\t0'],
    ['SPAWN\t2\t0\t0\t0'], ['SPAWN\t0\t0\t2\t0'],
    ['JOIN\t2\t0\t0\t0\t200'], ['JOIN\t1\t2\t0\t0\t200'], ['JOIN\t1\t0\t2\t0\t200'], ['JOIN\t1\t0\t0\t2\t200'],
    ['AUTO\t2\t1\t1\t200'], ['AUTO\t1\t2\t1\t200'], ['AUTO\t1\t1\t2\t200'],
    ['END\t1\t2\t0'], ['END\t1\t0\t2'], ['DROP\t2\t1\t0'], ['DROP\t1\t2\t0'],
    // Invalid domain ranges / members
    ['END\t65\t0\t0'], [`END\t${max32}\t0\t0`],
    ['HP\t1\t0'], ['HP\t1\t65'], [`HP\t1\t${max32}`],
    ['DROP\t1\t1\t3'], ['DROP\t1\t0\t3'], ['DROP\t0\t1\t3'], ['DROP\t0\t0\t3'], [`DROP\t1\t1\t${max32}`],
    // u64 / u32 parse overflows
    [`TIME\t${max64 + 1n}\t0`],
    [`DUE\t1\t${max64 + 1n}\t0`], [`DUE\t1\t0\t${max64 + 1n}`],
    [`SPAWN\t0\t${max64 + 1n}\t0\t0`], [`SPAWN\t0\t43200000\t1\t${max64 + 1n}`], [`SPAWN\t0\t43200000\t0\t${max64 + 1n}`],
    [`JOIN\t1\t0\t0\t0\t${max32 + 1}`], [`JOIN\t0\t0\t0\t0\t${max32 + 1}`],
    [`AUTO\t1\t1\t1\t${max32 + 1}`], [`AUTO\t0\t0\t0\t${max32 + 1}`],
    [`END\t${max32 + 1}\t0\t0`], [`HP\t${max32 + 1}\t1`], [`HP\t1\t${max32 + 1}`],
    [`LEFT\t${max32 + 1}\t1\t1`], [`LEFT\t1\t${max32 + 1}\t1`], [`LEFT\t1\t1\t${max32 + 1}`], [`DROP\t1\t1\t${max32 + 1}`],
    // Malformed numbers (hex, underscore, decimal, whitespace, alpha, non-ASCII digit)
    ['TIME\t0x10\t0'], ['TIME\t1_000\t0'], ['TIME\t1.0\t0'],
    ['TIME\t 1\t0'], ['TIME\t1 \t0'], ['TIME\t1a\t0'], ['TIME\t\u0660\t0'],
  ];
  for (const [cmd, mark] of invalidCases) {
    add('localOnly', cmd, 'ERR', mark);
  }

  assert.equal(Object.values(validByVerb).reduce((a, b) => a + b, 0) + refused, inputs.length);
  assert.equal(Object.values(provenance).reduce((a, b) => a + b, 0), inputs.length);
  return {inputs, outputs, marks, coverage: {validByVerb, refused, provenance, serviceChecks}};
}

// Byte-exact stdout comparison including delimiters and final LF.
function compare(inputs, expected, actual) {
  if (expected.equals(actual)) return;
  let offset = 0, line = 0, start = 0;
  while (offset < expected.length && expected[offset] === actual[offset]) {
    if (expected[offset++] === 10) { line++; start = offset; }
  }
  throw Error('Probe mismatch at line ' + (line + 1) + ' byte ' + (offset - start + 1) +
    ' [' + (inputs[line] ?? 'EOF') + '], expected ' + (expected[offset] ?? 'EOF') +
    ', received ' + (actual[offset] ?? 'EOF'));
}

// Discriminatory negative controls ensuring weak comparisons, altered outputs,
// wrong delimiters, reordered replies or a missing final line are refused.
function controls(inputs, outputs, expected, marks) {
  const labels = [];
  const check = bytes => compare(inputs, expected, bytes);
  check(encode(outputs));
  function reject(name, index, bytes) {
    assert.throws(() => check(bytes), new RegExp('Probe mismatch at line ' + (index + 1) + ' '));
    labels.push(name);
  }
  function change(name, index, replacement) {
    assert.ok(Number.isInteger(index) && index >= 0, 'Missing mark ' + name);
    assert.notEqual(outputs[index], replacement, name);
    reject(name, index, encode(outputs.with(index, replacement)));
  }

  change('timeFirstInterval', marks.timeFirst, String(BASE_EPOCH + 300_000));
  change('timeFollowupInterval', marks.timeFollowup, String(BASE_EPOCH + 900_000));
  change('timeOverflowAccepted', marks.timeOverflow, '0');
  change('dueEquality', marks.dueAtActive, '0');
  change('dueInactive', marks.dueAtInactive, '1');
  change('spawnAttemptInclusive', marks.spawnAttemptEdge, '0');
  change('spawnPersistedStrict', marks.spawnPersistedEdge, '1');
  change('spawnOccupied', marks.spawnOccupied, '1');
  change('joinSecondDebit', marks.joinExistingPaid, '0\t0');
  change('joinZeroExistingRefused', marks.joinExistingZero, '5\t0');
  change('joinCost199', marks.joinCost199, '0\t0');
  change('joinPrecedence', marks.joinPrecedence, '3\t0');
  change('autoDeadRenewed', marks.autoDead, '1\t0');
  change('autoFreeRenew', marks.autoRenewed, '1\t200');
  change('endEmptyAdvances', marks.endEmpty, '1');
  change('endWipePrecedence', marks.endWipePrecedence, '3');
  change('hpClampLow', marks.hpClampLow, '0');
  change('hpClampHigh', marks.hpClampHigh, '64000');
  change('leftNothingSurvives', marks.leftNothing, '1');
  change('leftMultipliedFirst', marks.leftOrder, '28');
  change('leftWithoutMaximum', marks.leftUnset, '0');
  change('dropNoContribution', marks.dropNoContrib, '2');
  change('dropWrongDraw', marks.dropMax, '3');
  change('invalidAccepted', marks.invalidVerb, '0');
  change('spaceInsteadOfTab', marks.joinNew200, '0 0');
  change('extraTab', 0, outputs[0] + '\t');
  change('crlf', 0, outputs[0] + '\r');
  reject('reorderedReplies', marks.timeFirst,
    encode(outputs.with(marks.timeFirst, outputs[marks.timeFollowup]).with(marks.timeFollowup, outputs[marks.timeFirst])));
  reject('omittedFinalLine', outputs.length - 1, encode(outputs.slice(0, -1)));
  reject('missingLF', outputs.length - 1, expected.subarray(0, -1));
  reject('extraLine', outputs.length, encode([...outputs, '']));
  return labels;
}

async function replay() {
  const {values, positionals} = parseArgs({
    allowPositionals: true,
    options: {game: {type: 'string'}, 'reference-only': {type: 'boolean'}},
  });
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/encounter_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs, outputs, marks, coverage} = await corpus(values.game);
  assert.equal(inputs.length, outputs.length);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs, outputs, expected, marks);
  const hashes = {source_sha256, input_sha256: hash(requests), output_sha256: hash(expected)};
  // Freeze both streams before invoking any independent probe.
  assert.equal(hashes.input_sha256, '7eb85644c439acb020ae418426f03a3d9afc76cd3663e8262c5ba0542d079257');
  assert.equal(hashes.output_sha256, '222393f25ae511ae422b85a23c7ce95afdda7e614755aa6024309732407f4759');

  if (positionals.length) {
    const result = spawnSync(positionals[0], [], {
      env: {}, input: requests, timeout: 90_000, maxBuffer: expected.length + 65_536,
    });
    if (result.error) throw result.error;
    assert.equal(result.status, 0, 'Probe failed: ' + (result.signal ?? result.status));
    assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
    compare(inputs, expected, result.stdout);
  }

  console.log(JSON.stringify({
    revision,
    compared: !!positionals.length,
    rows: inputs.length,
    ...coverage,
    negativeControls,
    ...hashes,
    observed: 'Direct calls to pinned bossEncounter/shared.ts, bossEncounter/registration.ts, ' +
      'bossEncounter/resolution.ts, eventSchedulerService.ts, bossLootService.ts, turnBankService.ts, ' +
      'bossContribution.ts, turnCalculator.ts and random.ts under frozen clock and controlled draws.',
    sourceExtracted: 'Route-level WRONG_ZONE -> IS_RECOVERING -> signUpForBossRound -> trackProgress order ' +
      'verified from pinned routes/boss.ts and utils/routeHelpers.ts (and absence of trackProgress in resolution.ts).',
    derived: 'Exact BigInt u64 deadline/due/spawn arithmetic beyond JS Date/MAX_SAFE_INTEGER and ' +
      'unclamped u32 turn debits above TURN_CONSTANTS.BANK_CAP (64800), cross-checked with spendTurns().',
    localOnly: 'ASCII leading-zero parsing, exact TSV framing, overflow refusal and strict ERR domain validation.',
  }));
}

if (import.meta.main) await replay();
