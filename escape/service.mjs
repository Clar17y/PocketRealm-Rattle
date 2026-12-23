// Serial fixture. Only these in-memory methods are reachable by the loaded code.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, shared, stub } from '../inventory/pinned.mjs';
import { flee, mob, outcomes } from './game.mjs';

const client = stub(`
  export const state = {};
  const chain = () => z;
  export const z = { coerce: {number: chain}, int: chain, min: chain, max: chain, default: chain };
  export const getHpState = () => { throw Error("Unexpected HP read"); };
  export const assertNotOverEncumbered = () => { throw Error("Unexpected inventory call"); };
  export const setHp = async (id, value) => state.hp(id, value);
  export const enterRecoveringState = async (id, cap) => state.recover(id, cap);
  export const respawnToHomeTown = async id => state.respawn(id);
  export const incrementStats = async (id, counters) => state.death(id, counters);
  export const checkAchievements = async () => [];
  export const emitAchievementNotifications = () => { throw Error("Unexpected notification"); };
`);
const engine = stub(`import { flee, mob } from ${JSON.stringify(new URL('./game.mjs', import.meta.url).href)};
  export const { calculateFleeResult } = flee;
  export const { calculatePersistedMobHp } = mob;`);
const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  route: ['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  persisted: ['apps/api/src/services/persistedMobService.ts',
    '145e38c54809731d460f6cb648c869d96417e5ab01c168cac6bd0cbe50207143'],
}, {
  '@pocketrealm/database': database, '@pocketrealm/shared': 'shared', '@pocketrealm/game-engine': engine,
  '../middleware/errorHandler.js': errors, zod: client, '../services/hpService.js': client,
  '../services/inventoryService.js': client, '../services/statsService.js': client,
  '../services/achievementService.js': client, '../services/zoneDiscoveryService.js': client,
});
const { handleCombatDefeat } = await import(source.urls.route);
const persisted = await import(source.urls.persisted);
const { prisma } = await import(database);
const { state } = await import(client);
source.close();

const playerId = 'P', zoneId = 'Z', mobTemplateId = 'M';
const owner = { playerId, mobTemplateId, zoneId };
const NativeDate = Date;
let now = 0, stored = null, deleted = false;
let trace, balance, hp, recovery, debit;

function player(id, digit) {
  assert.equal(id, playerId);
  trace = 10*trace + digit;
}
prisma.player = {
  async findUnique({ where }) { player(where.id, 1); return { gold: balance }; },
  async update({ where, data }) {
    player(where.id, 3);
    debit = data.gold.decrement;
    assert.ok(debit > 0 && debit <= balance);
    balance -= debit;
  },
};
state.hp = (id, amount) => { player(id, 4); hp = amount; };
state.recover = (id, cap) => { player(id, 5); recovery = cap; hp = 0; };
state.respawn = id => { player(id, 6); return { townId: 'home', townName: 'Home' }; };
state.death = (id, counters) => { player(id, 7); assert.deepEqual(counters, { totalDeaths: 1 }); };

prisma.persistedMob = {
  async findFirst({ where }) {
    assert.deepEqual(where, owner);
    return stored && { ...stored };
  },
  async delete({ where }) {
    assert.equal(where.id, stored.id);
    deleted = true;
    stored = null;
  },
  async deleteMany({ where }) {
    assert.deepEqual(where, owner);
    stored = null;
  },
  async create({ data }) {
    assert.equal(stored, null);
    stored = { ...data, id: 'mob', damagedAt: new Date() };
  },
  async update({ where, data }) {
    assert.equal(where.id, stored.id);
    stored = { ...stored, ...data };
  },
};

export async function fixture(run) {
  const original = Math.random;
  const previous = globalThis.Date;
  let draw, calls;
  class Clock extends NativeDate {
    constructor(...args) { super(...(args.length ? args : [now])); }
    static now() { return now; }
  }
  const choose = (value, isDefeat) => {
    calls = 0;
    draw = () => {
      assert.equal(calls++, 0);
      if (isDefeat) player(playerId, 2);
      return value;
    };
  };
  async function defeat([evasionLevel, mobLevel, maxHp, gold, roll]) {
    trace = debit = recovery = 0;
    hp = null;
    balance = gold;
    choose(roll, true);
    const { fleeResult: result, respawnedTo } = await handleCombatDefeat(playerId,
      { evasionLevel, mobLevel, maxHp });
    assert.equal(calls, 1);
    const chance = flee.calculateFleeChance(evasionLevel, mobLevel);
    const code = outcomes.indexOf(result.outcome);
    assert.equal(result.outcome, flee.determineFleeOutcome(roll, chance));
    assert.equal(result.remainingHp, hp);
    assert.equal(result.recoveryCost, recovery || null);
    assert.equal(result.goldLost, debit);
    assert.equal(Boolean(respawnedTo), code === 0);
    return [chance, code, hp, recovery, debit, balance, trace];
  }
  async function read(at, roll) {
    now = at;
    choose(roll, false);
    deleted = false;
    const before = stored;
    const result = await persisted.checkPersistedMobReencounter(playerId, zoneId, mobTemplateId);
    if (!deleted) assert.equal(stored, before);
    if (result) assert.equal(result.damagedAt, before.damagedAt.toISOString());
    const status = !before ? 0 : deleted ? 1 : result ? 3 : 2;
    return [status, Number(deleted), calls, result?.currentHp ?? 0];
  }
  async function encounter([exists, saved, cap, injury, at, roll]) {
    const damagedAt = new Date(injury);
    stored = exists ? { ...owner, id: 'mob', currentHp: saved, maxHp: cap, damagedAt } : null;
    const current = mob.calculatePersistedMobHp(saved, cap, damagedAt, new Date(at));
    return [current, ...await read(at, roll)];
  }
  async function sequence() {
    stored = null;
    now = 1000;
    const save = (hp, cap) => persisted.persistMobHp(playerId, mobTemplateId, zoneId, hp, cap);
    await save(1, 10);
    const first = await read(61000, 0.3);
    const again = await read(121000, 0);
    assert.equal(stored.currentHp, 1);
    assert.equal(stored.damagedAt.getTime(), 1000);
    await save(6, 10);
    const overwritten = await read(121000, 0.31);
    assert.equal(stored.currentHp, 6);
    assert.equal(stored.damagedAt.getTime(), 121000);
    const healed = await read(2521000, 0);
    const absent = await read(2521001, 0);
    await save(1, 10);
    await save(10, 10);
    const savedFull = await read(2521002, 0);
    return { first, again, overwritten, healed, absent, savedFull };
  }
  try {
    globalThis.Date = Clock;
    Math.random = () => draw();
    return await run({ defeat, encounter, sequence });
  } finally {
    Math.random = original;
    globalThis.Date = previous;
  }
}
