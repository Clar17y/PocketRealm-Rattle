// Independent pinned route comparison for the virtual gold roulette service:
// sequential placement gates (placeBet) and round settlement/display (getCurrentRound).
//
// Mock & fixture scope:
// - Uses unmodified pinned apps/api/src/services/casinoService.ts, packages/game-engine/src/casino/roulette.ts,
//   and packages/shared/src/constants/gameConstants.ts.
// - All external collaborators (Prisma, Redis, Socket.IO, logger, turnBankService, achievementService,
//   JSON column schemas, Date.now, and Math.random) are synthetic in-process mocks/stubs.
// - No real database, network, Express server, or concurrency is exercised.

import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, revision, stub } from '../inventory/pinned.mjs';
import { constants, decide, input } from './game.mjs';

const url = (path) => JSON.stringify(new URL(path, import.meta.url).href);

const sharedStub = stub(`
  import { constants, engine } from ${url('./game.mjs')};
  export const { CASINO_CONSTANTS } = constants;
  export const { getNumberColor } = engine;
`);

const engineStub = stub(`
  import { engine } from ${url('./game.mjs')};
  export const obs = { spinCalls: [], drawQueue: [] };
  export const { validateBet, isWinningBet, calculatePayout } = engine;
  export function generateSpinResult() {
    if (obs.drawQueue.length === 0) throw new Error('Unexpected generateSpinResult call with empty drawQueue');
    const prevRandom = Math.random;
    let draws = 0;
    const draw = obs.drawQueue.shift();
    Math.random = () => {
      if (draws > 0) throw new Error('Unexpected extra Math.random draw');
      draws++;
      return draw;
    };
    let result;
    try {
      result = engine.generateSpinResult();
    } finally {
      Math.random = prevRandom;
    }
    obs.spinCalls.push({ draw, drawCount: draws, result });
    return result;
  }
`);

const redisStub = stub(`
  const store = new Map();
  const allowedKeys = new Set(['roulette:current_round', 'roulette:resolved_round', 'roulette:last_phase']);
  const isAllowedKey = (k) => allowedKeys.has(k) || k.startsWith('roulette:lock:');
  export const redis = {
    async get(key) {
      if (!isAllowedKey(key)) throw new Error('Unexpected redis.get key: ' + key);
      return store.get(key) ?? null;
    },
    async set(key, value, ...args) {
      if (!isAllowedKey(key)) throw new Error('Unexpected redis.set key: ' + key);
      const isNx = args.includes('NX');
      if (isNx && store.has(key)) {
        return null;
      }
      store.set(key, value);
      return 'OK';
    },
    async del(key) {
      if (!isAllowedKey(key)) throw new Error('Unexpected redis.del key: ' + key);
      const existed = store.delete(key) ? 1 : 0;
      return existed;
    },
  };
`);

const schemasStub = stub(`
  const hasShape = (val, fields) =>
    typeof val === 'object' && val !== null && fields.every(([k, t]) => typeof val[k] === t);
  const makeSchema = (fields) => ({
    parse(val) {
      if (!hasShape(val, fields)) throw new Error('Schema validation failed');
      return val;
    },
    safeParse(val) {
      return hasShape(val, fields)
        ? { success: true, data: val }
        : { success: false, error: new Error('Schema validation failed') };
    },
  });
  export const activeRoundSchema = makeSchema([['roundId', 'string'], ['startedAt', 'number']]);
  export const resolvedRoundSchema = makeSchema([['roundId', 'string'], ['startedAt', 'number'], ['result', 'number']]);
  export function safeParseRedisJson(raw, schema, fallback) {
    if (raw === null) return fallback;
    try {
      return schema.parse(JSON.parse(raw));
    } catch {
      return fallback;
    }
  }
`);

const validateEnumStub = stub(`
  export function validateEnum(value, valid, fallback) {
    return valid.has(value) ? value : fallback;
  }
`);

const socketStub = stub(`export const getIo = () => null;`);
const loggerStub = stub(`
  const fail = (level) => () => { throw new Error('Unexpected logger.' + level + ' call'); };
  export const logger = { info: fail('info'), warn: fail('warn'), error: fail('error'), debug: fail('debug') };
`);
const turnBankStub = stub(`
  export const spendPlayerTurnsTx = () => { throw new Error('Unexpected call: spendPlayerTurnsTx'); };
`);
const achievementStub = stub(`
  export const achievementCalls = [];
  export async function checkAchievements(playerId, opts) {
    achievementCalls.push({ playerId, opts });
    return [];
  }
  export const emitAchievementNotifications = () => {
    throw new Error('Unexpected call: emitAchievementNotifications');
  };
`);

const source = pinned(
  fileURLToPath(new URL('../game/', import.meta.url)),
  {
    service: [
      'apps/api/src/services/casinoService.ts',
      '4549b455a31b9dda15fd4742245bfadbccf73c257c244cdd3a45602afe3bf340',
    ],
  },
  {
    '@pocketrealm/database': database,
    '@pocketrealm/shared': sharedStub,
    '@pocketrealm/game-engine': engineStub,
    '../middleware/errorHandler': errors,
    './turnBankService': turnBankStub,
    '../redis': redisStub,
    '../socket': socketStub,
    '../logger': loggerStub,
    './achievementService': achievementStub,
    '../utils/jsonColumnSchemas': schemasStub,
    '../utils/validateEnum': validateEnumStub,
  },
);

const { placeBet, getCurrentRound } = await import(source.urls.service);
const { AppError } = await import(errors);
const { prisma } = await import(database);
const { obs } = await import(engineStub);
const { achievementCalls } = await import(achievementStub);
source.close();

// In-memory Prisma fixture
const db = {
  players: new Map([
    ['p1', { id: 'p1', username: 'Alice', gold: 10000 }],
    ['p2', { id: 'p2', username: 'Bob', gold: 500 }],
    ['p3', { id: 'p3', username: 'Carol', gold: 1000 }],
    ['p4', { id: 'p4', username: 'Dave', gold: 50 }],
    ['p5', { id: 'p5', username: 'Eve', gold: 50 }],
  ]),
  rounds: new Map(),
  bets: [],
  roundSeq: 0,
  betSeq: 0,
  debits: [],
  credits: [],
  peakGoldUpdates: [],
};

const makeTx = () => ({
  player: {
    async findUnique({ where }) {
      const p = db.players.get(where.id);
      return p ? { gold: p.gold, username: p.username } : null;
    },
    async update({ where, data }) {
      const p = db.players.get(where.id);
      assert.ok(p, 'Missing player: ' + where.id);
      if (data.gold?.decrement !== undefined) {
        p.gold -= data.gold.decrement;
        db.debits.push({ playerId: where.id, amount: data.gold.decrement });
        return { gold: p.gold };
      }
      if (data.gold?.increment !== undefined) {
        p.gold += data.gold.increment;
        db.credits.push({ playerId: where.id, amount: data.gold.increment });
        return { gold: p.gold };
      }
      throw new Error('Unexpected player.update payload');
    },
  },
  rouletteBet: {
    async count({ where }) {
      return db.bets.filter((b) => b.roundId === where.roundId && b.playerId === where.playerId).length;
    },
    async create({ data }) {
      const id = 'bet-' + ++db.betSeq;
      const row = { id, ...data, payout: null };
      db.bets.push(row);
      return { ...row };
    },
    async update({ where, data }) {
      const row = db.bets.find((b) => b.id === where.id);
      assert.ok(row, 'Missing bet: ' + where.id);
      Object.assign(row, data);
      return { ...row };
    },
  },
  rouletteRound: {
    async update({ where, data }) {
      const row = db.rounds.get(where.id);
      assert.ok(row, 'Missing round: ' + where.id);
      Object.assign(row, data);
      return { ...row };
    },
  },
});

Object.assign(prisma, {
  rouletteRound: {
    async create() {
      const id = 'round-' + ++db.roundSeq;
      const row = { id, result: null, resolvedAt: null };
      db.rounds.set(id, row);
      return { ...row };
    },
    async findUnique() {
      throw new Error('Unexpected rouletteRound.findUnique call');
    },
  },
  rouletteBet: {
    async findMany({ where }) {
      return db.bets
        .filter((b) => b.roundId === where.roundId)
        .map((b) => ({
          ...b,
          player: { username: db.players.get(b.playerId).username },
        }));
    },
  },
  player: {
    async findUnique({ where }) {
      const p = db.players.get(where.id);
      return p ? { gold: p.gold } : null;
    },
  },
  async $transaction(fn) {
    return fn(makeTx());
  },
  async $executeRaw(_strings, playerId, gold) {
    db.peakGoldUpdates.push({ playerId, gold });
    return 1;
  },
});

const origDateNow = Date.now;
const origMathRandom = Math.random;

async function withNow(ms, fn) {
  Date.now = () => ms;
  try {
    return await fn();
  } finally {
    Date.now = origDateNow;
  }
}

async function runPlacement(label, ms, playerId, betType, betValue, amount) {
  const preBalance = db.players.get(playerId).gold;
  const preBetCount = db.bets.filter((b) => b.playerId === playerId).length;
  try {
    const res = await withNow(ms, () => placeBet(playerId, betType, betValue, amount));
    const postBalance = db.players.get(playerId).gold;
    const postBetCount = db.bets.filter((b) => b.playerId === playerId).length;
    assert.equal(postBalance, preBalance - amount);
    assert.equal(res.goldRemaining, postBalance);
    assert.equal(postBetCount, preBetCount + 1);
    const stored = db.bets[db.bets.length - 1];
    assert.equal(stored.betValue, betValue);
    return {
      label,
      elapsedMs: ms - T0,
      playerId,
      betType,
      betValue,
      amount,
      accepted: true,
      code: 'OK',
      preBalance,
      postBalance,
      storedValue: stored.betValue,
    };
  } catch (err) {
    assert.ok(err instanceof AppError, 'Expected AppError, got ' + err);
    const postBalance = db.players.get(playerId).gold;
    const postBetCount = db.bets.filter((b) => b.playerId === playerId).length;
    assert.equal(postBalance, preBalance, 'No debit allowed on rejection');
    assert.equal(postBetCount, preBetCount, 'No bet stored on rejection');
    return {
      label,
      elapsedMs: ms - T0,
      playerId,
      betType,
      betValue,
      amount,
      accepted: false,
      code: err.code,
      status: err.status,
      preBalance,
      postBalance,
      storedValue: null,
    };
  }
}

const T0 = 1_700_000_000_000;
const { CASINO_CONSTANTS } = constants;
assert.equal(CASINO_CONSTANTS.BETTING_WINDOW_SECONDS, 50);
assert.equal(CASINO_CONSTANTS.ROUND_DURATION_SECONDS, 60);
assert.equal(CASINO_CONSTANTS.MAX_BETS_PER_ROUND, 12);

// Start active round at T0
const initialRound = await withNow(T0, () => getCurrentRound());
assert.equal(initialRound.roundId, 'round-1');
assert.equal(initialRound.phase, 'betting');
assert.equal(initialRound.timeRemainingMs, 60000);

// Isolate each active-round placement. The numerical projection's 60-second
// gate is checked separately because getOrCreateRound can settle a round.
const sweep = {calls:0, accepted:0};
for (let kind=0;kind<=9;kind++) for (const integer of [0,1]) for (const shape of [0,1])
for (const amount of [0,1,2,999,1000,1001]) {
  const args = input(kind,amount,integer,shape,1,2,4,5,1);
  const [reason] = decide(...args);
  for (const elapsed of [0,49999,50000]) for (const gold of [0,Math.max(0,amount-1),amount,amount+1,1000000000])
  for (const count of [0,11,12,13]) {
    db.players.get('p1').gold = gold;
    db.bets = Array.from({length:count},()=>({playerId:'p1',roundId:initialRound.roundId}));
    const result = await runPlacement('gate',T0+elapsed,'p1',args[0],args[1],args[2]);
    const code = reason ? 'INVALID_BET' : elapsed>=50000 ? 'BETTING_CLOSED' : gold<amount ?
      'INSUFFICIENT_GOLD' : count>=12 ? 'BET_LIMIT' : 'OK';
    assert.equal(result.code,code);
    sweep.calls++;
    sweep.accepted += Number(result.accepted);
  }
}
assert.equal(sweep.calls,14400);
assert.equal(db.debits.length,sweep.accepted);
assert.equal(obs.spinCalls.length,0);
db.players.get('p1').gold = 10000;
db.bets = [];
db.debits = [];
db.betSeq = 0;

const validationChecks = [
  await runPlacement('amount_below_min', T0 + 100, 'p1', 'straight', '12', 0),
  await runPlacement('amount_above_max', T0 + 200, 'p1', 'straight', '12', 1001),
  await runPlacement('amount_non_integer', T0 + 300, 'p1', 'straight', '12', 1.5),
  await runPlacement('value_invalid_straight', T0 + 400, 'p1', 'straight', '37', 10),
  await runPlacement('value_nonadjacent_split', T0 + 500, 'p1', 'split', '1,5', 10),
  await runPlacement('value_invalid_dozen', T0 + 600, 'p1', 'dozen', 'invalid', 10),
];
assert.ok(validationChecks.every((c) => !c.accepted && c.code === 'INVALID_BET'));

const conversionAndMixedBets = [
  await runPlacement('atypical_straight_decimal', T0 + 1000, 'p1', 'straight', '12.9', 10),
  await runPlacement('atypical_split_empty_token', T0 + 2000, 'p2', 'split', ',1', 20),
  await runPlacement('p1_red_win', T0 + 3000, 'p1', 'red', '', 25),
  await runPlacement('p1_odd_lose', T0 + 4000, 'p1', 'odd', '', 15),
  await runPlacement('p2_dozen_win', T0 + 5000, 'p2', 'dozen', '1-12', 30),
  await runPlacement('p3_black_lose', T0 + 6000, 'p3', 'black', '', 40),
];
assert.ok(conversionAndMixedBets.every((c) => c.accepted && c.code === 'OK'));

// 11 -> 12 entries -> 13th rejected, plus insufficient gold & limit precedence
const limitSteps = [];
for (let i = 1; i <= 11; i++) {
  const step = await runPlacement('p4_fill_' + i, T0 + 7000 + i * 10, 'p4', 'black', '', 1);
  assert.equal(step.accepted, true);
  if (i === 11) limitSteps.push(step);
}
const twelfthAccepted = await runPlacement('p4_twelfth_accepted', T0 + 8000, 'p4', 'black', '', 1);
assert.equal(twelfthAccepted.accepted, true);
limitSteps.push(twelfthAccepted);

const thirteenthLimitRejected = await runPlacement('p4_thirteenth_bet_limit', T0 + 8100, 'p4', 'straight', '0', 5);
assert.equal(thirteenthLimitRejected.accepted, false);
assert.equal(thirteenthLimitRejected.code, 'BET_LIMIT');
limitSteps.push(thirteenthLimitRejected);

const precedenceInsufficientOverLimit = await runPlacement(
  'p4_insufficient_before_limit',
  T0 + 8200,
  'p4',
  'straight',
  '0',
  40,
);
assert.equal(precedenceInsufficientOverLimit.accepted, false);
assert.equal(precedenceInsufficientOverLimit.code, 'INSUFFICIENT_GOLD');
limitSteps.push(precedenceInsufficientOverLimit);

const insufficientZeroBets = await runPlacement('p5_insufficient_gold', T0 + 8300, 'p5', 'straight', '12', 51);
assert.equal(insufficientZeroBets.accepted, false);
assert.equal(insufficientZeroBets.code, 'INSUFFICIENT_GOLD');
limitSteps.push(insufficientZeroBets);

// Exact 49999 / 50000 ms betting window boundary
const boundaryChecks = [
  await runPlacement('boundary_49999ms_accepted', T0 + 49999, 'p1', 'even', '', 10),
  await runPlacement('boundary_50000ms_rejected', T0 + 50000, 'p1', 'even', '', 10),
];
assert.equal(boundaryChecks[0].accepted, true);
assert.equal(boundaryChecks[1].accepted, false);
assert.equal(boundaryChecks[1].code, 'BETTING_CLOSED');

// Spinning phase before 60000ms
const spinningState = await withNow(T0 + 59999, () => getCurrentRound());
assert.equal(spinningState.phase, 'spinning');
assert.equal(spinningState.result, null);
assert.equal(spinningState.timeRemainingMs, 1);
assert.equal(obs.spinCalls.length, 0);

// Settlement at 60000ms with controlled draw 0.33 -> floor(0.33 * 37) = 12 (red, even, 1-12)
const preSettlementBalances = Object.fromEntries([...db.players.entries()].map(([id, p]) => [id, p.gold]));
assert.deepEqual(db.debits,db.bets.map(({playerId,amount})=>({playerId,amount})));
obs.drawQueue.push(0.33);
const late = process.argv[2] === '--late-placement';
if (late) {
  // A rejected submission from p5, who has no previous wagers, reaches
  // the clock boundary first. Observe whether the earlier wagers settle.
  const rejected = await runPlacement('closed',T0+60000,'p5','even','',1);
  assert.equal(rejected.code,'BETTING_CLOSED');
  assert.equal(obs.spinCalls.length,1);
  assert.equal(db.credits.length,2);
}
const settledState = await withNow(T0 + 60000, () => getCurrentRound());
assert.equal(settledState.phase, 'result');
assert.equal(settledState.result, 12);
assert.equal(settledState.timeRemainingMs, 0);
assert.equal(obs.spinCalls.length, 1);
assert.equal(obs.spinCalls[0].drawCount, 1);
assert.equal(obs.drawQueue.length, 0);

const postSettlementBalances = Object.fromEntries([...db.players.entries()].map(([id, p]) => [id, p.gold]));
assert.deepEqual(db.peakGoldUpdates,db.credits.map(({playerId})=>({playerId,gold:postSettlementBalances[playerId]})));
assert.deepEqual(postSettlementBalances, {
  p1: preSettlementBalances.p1 + 430, // straight '12.9' (360) + red (50) + even (20)
  p2: preSettlementBalances.p2 + 90,  // dozen '1-12' (90), split ',1' (0)
  p3: preSettlementBalances.p3,       // black (0)
  p4: preSettlementBalances.p4,       // 12x black (0)
  p5: preSettlementBalances.p5,       // no bets
});
assert.deepEqual(db.credits, [
  { playerId: 'p1', amount: 430 },
  { playerId: 'p2', amount: 90 },
]);
assert.deepEqual(
  achievementCalls.map((c) => c.playerId),
  ['p1', 'p2'],
);

// Repeated displayed result without a second generator call or second payout
const repeatedState = await withNow(T0 + 60500, () => getCurrentRound());
assert.equal(repeatedState.phase, 'result');
assert.equal(repeatedState.result, 12);
assert.equal(repeatedState.timeRemainingMs, 0);
assert.equal(obs.spinCalls.length, 1);
assert.equal(db.credits.length, 2);
assert.equal(db.peakGoldUpdates.length, 2);
assert.deepEqual(
  Object.fromEntries([...db.players.entries()].map(([id, p]) => [id, p.gold])),
  postSettlementBalances,
);

// Verify globals were restored
assert.equal(Date.now, origDateNow);
assert.equal(Math.random, origMathRandom);

const output = {
  sweep,
  revision,
  mockCoverage: {
    pinnedSource: 'apps/api/src/services/casinoService.ts',
    pinnedEngine: 'packages/game-engine/src/casino/roulette.ts',
    pinnedConstants: 'packages/shared/src/constants/gameConstants.ts',
    mockedCollaborators: [
      'prisma (in-memory players, rounds, bets, $transaction, $executeRaw)',
      'redis (in-memory key-value map)',
      'socket (getIo returning null)',
      'logger (fail-fast stub)',
      'achievementService (checkAchievements returning [], fail-fast emitAchievementNotifications)',
      'turnBankService (fail-fast stub)',
      'jsonColumnSchemas & validateEnum (in-process stubs)',
      'Date.now & Math.random (controlled and restored after checks)',
    ],
    globalsRestored: Date.now === origDateNow && Math.random === origMathRandom,
  },
  round: {
    roundId: initialRound.roundId,
    bettingWindowMs: CASINO_CONSTANTS.BETTING_WINDOW_SECONDS * 1000,
    roundDurationMs: CASINO_CONSTANTS.ROUND_DURATION_SECONDS * 1000,
    maxBetsPerRound: CASINO_CONSTANTS.MAX_BETS_PER_ROUND,
  },
  validationChecks,
  conversionAndMixedBets,
  limitAndBalanceChecks: limitSteps,
  boundaryChecks,
  settlement: {
    spinningElapsedMs: 59999,
    spinningPhase: spinningState.phase,
    settledElapsedMs: 60000,
    settledPhase: settledState.phase,
    draw: obs.spinCalls[0].draw,
    drawCount: obs.spinCalls[0].drawCount,
    result: settledState.result,
    totalSpinCalls: obs.spinCalls.length,
    creditCalls: db.credits,
    preSettlementBalances,
    postSettlementBalances,
    storedBets: db.bets.map((b) => ({
      id: b.id,
      playerId: b.playerId,
      betType: b.betType,
      betValue: b.betValue,
      amount: b.amount,
      payout: b.payout,
    })),
    repeatedDisplay: {
      elapsedMs: 60500,
      phase: repeatedState.phase,
      result: repeatedState.result,
      totalSpinCallsAfterRepeat: obs.spinCalls.length,
      creditCallsAfterRepeat: db.credits.length,
      balancesUnchanged: true,
    },
  },
};

console.log(JSON.stringify(output, null, 2));
