import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, shared, stub } from '../inventory/pinned.mjs';

const playerId = 'fixture';
const sources = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  engine: ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  service: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
}, {
  '@pocketrealm/database': database, '@pocketrealm/game-engine': 'engine',
  '@pocketrealm/shared': 'shared', '../middleware/errorHandler': errors,
  './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = async (db, id, now) => db.entitled(id, now);'),
});
const service = await import(sources.urls.service);
export const calculator = await import(sources.urls.engine);
const { prisma } = await import(database);
sources.close();
const codes = ['OK', 'INVALID_TURNS', 'NOT_FOUND', 'INSUFFICIENT_TURNS', 'TURN_STATE_CHANGED'];
const now = new Date('2026-12-01T12:00:00.371Z');

// The input supplies a possible next row after each failed comparison. An
// accepted write ends the operation. No real clocks or storage are involved.
export async function observe(tier, refund, amount, snapshots) {
  let configCalls = 0, reads = 0, current = null, written = null;
  const attempts = [];
  const client = {
    async entitled(id, instant) {
      assert.equal(id, playerId);
      assert.equal(instant, now);
      configCalls++;
      return tier === 1;
    },
    turnBank: {
      async findUnique({ where }) {
        assert.equal(where.playerId, playerId);
        assert.ok(!written && reads < 3 && (reads === 0 || attempts.length === reads));
        const [present, stored, carry, elapsed] = snapshots[reads++];
        current = present ? { currentTurns: stored, regenProgress: carry, lastRegenAt: new Date(+now - elapsed) } : null;
        return current && { ...current };
      },
      async updateMany({ where, data }) {
        assert.ok(current && !written && attempts.length === reads - 1);
        assert.deepEqual(where, { playerId, ...current });
        assert.deepEqual(Object.keys(data).sort(), ['currentTurns', 'lastRegenAt', 'regenProgress']);
        assert.equal(data.lastRegenAt.getTime(), now.getTime());
        const matched = snapshots[reads - 1][4];
        attempts.push([data.currentTurns, data.regenProgress, matched]);
        if (matched) written = { ...data };
        return { count: matched };
      },
    },
  };
  const method = refund ? service.refundPlayerTurnsTx : service.spendPlayerTurnsTx;
  let answer;
  try {
    const receipt = await method(client, playerId, amount, now);
    assert.ok(written);
    assert.equal(receipt.lastRegenAt, now.toISOString());
    assert.equal(receipt.currentTurns, written.currentTurns);
    answer = [0, reads, attempts.length, receipt.previousTurns, written.currentTurns, written.regenProgress,
      refund ? receipt.refunded : receipt.spent, receipt.timeToCapMs ?? -1];
  } catch (err) {
    const code = codes.indexOf(err.code);
    if (code < 1) throw err;
    assert.equal(err.status, [0, 400, 404, 400, 409][code]);
    assert.equal(written, null);
    answer = [code, reads, attempts.length, 0, 0, 0, 0, -1];
  }
  assert.equal(configCalls, Number(Number.isInteger(amount) && amount > 0));
  return { answer, attempts };
}

// Reuse a stored row across tier changes. Mutable membership is scoped to
// this process and calls never run concurrently.
export async function expiryProbe() {
  const row = { currentTurns: 95040, regenProgress: 0, lastRegenAt: now };
  let champion = true;
  Object.assign(prisma, {
    entitled: async () => champion,
    turnBank: {
      findUnique: async () => ({ ...row }),
      async updateMany({ where, data }) {
        assert.deepEqual(where, { playerId, ...row });
        Object.assign(row, data);
        return { count: 1 };
      },
    },
  });
  const read = async () => (await service.getTurnState(playerId, now)).currentTurns;
  const initial = await read();
  champion = false;
  const downgraded = await read(), storedAfterRead = row.currentTurns;
  await assert.rejects(service.spendPlayerTurns(playerId, 64801, now), { code: 'INSUFFICIENT_TURNS' });
  const storedAfterRejection = row.currentTurns;
  champion = true;
  const restoredBeforeWrite = await read();
  champion = false;
  const { previousTurns, currentTurns } = await service.spendPlayerTurns(playerId, 1, now);
  champion = true;
  const restoredAfterWrite = await read();
  const result = { initial, downgraded, storedAfterRead, storedAfterRejection,
    restoredBeforeWrite, previousTurns, currentTurns, restoredAfterWrite };
  assert.deepEqual(Object.values(result), [95040, 64800, 95040, 95040, 95040, 64800, 64799, 64799]);
  return result;
}
