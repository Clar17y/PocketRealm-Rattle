// Non-networked fixture for the actual price calculator and both sale operations.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, shared } from '../inventory/pinned.mjs';

const sources = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  engine: ['packages/game-engine/src/inventory/sellPrice.ts',
    '8c03310bb677e95d9f5da342d141928b78b41d6e63d0b8f41b0b88097efc3ccf'],
  service: ['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
}, {
  '@pocketrealm/database': database,
  '@pocketrealm/game-engine': 'engine',
  '@pocketrealm/shared': 'shared',
  '../middleware/errorHandler': errors,
});
const { sellItem, sellBulk } = await import(sources.urls.service);
const { calculateSellPrice } = await import(sources.urls.engine);
const { ITEM_RARITY_CONSTANTS } = await import(sources.urls.shared);
const { prisma } = await import(database);
sources.close();

export const INT_MAX = 2_147_483_647;
const playerId = 'fixture';
const codes = ['OK', 'NOT_FOUND', 'ITEM_EQUIPPED', 'ITEM_STASHED', 'ITEM_SOULBOUND',
  'NOT_SELLABLE', 'INVALID_QUANTITY'];

export function quote(base, rank, current, maximum) {
  return calculateSellPrice({ baseSellPrice: base, rarity: ITEM_RARITY_CONSTANTS.ORDER[rank],
    currentDurability: current === 65536 ? null : current, maxDurability: maximum });
}

// A fresh copy on each invocation prevents state leaking between samples.
// Commit the cloned map and wallet only after the callback has returned.
function fixture(items, gold, enforceInt = false) {
  const state = { items: new Map(items), gold, attempts: [], lookups: [], credits: [] };
  prisma.$transaction = async callback => {
    const staged = new Map(state.items);
    let balance = state.gold;
    const result = await callback({
      item: {
        async findUnique({ where: { id } }) {
          state.lookups.push(id);
          return staged.get(id) ?? null;
        },
        async delete({ where: { id } }) {
          assert.ok(staged.delete(id));
          state.attempts.push([id, 0]);
        },
        async update({ where: { id }, data: { quantity } }) {
          const old = staged.get(id);
          assert.ok(quantity > 0 && quantity < old.quantity);
          staged.set(id, { ...old, quantity });
          state.attempts.push([id, quantity]);
        },
      },
      player: {
        async update({ where: { id }, data }) {
          assert.equal(id, playerId);
          const amount = data.gold.increment;
          state.credits.push(amount);
          balance += amount;
          assert.ok(Number.isSafeInteger(balance) && balance >= state.gold);
          if (enforceInt && balance > INT_MAX) throw new RangeError('synthetic int32 overflow');
          return { gold: balance };
        },
      },
    });
    state.items = staged;
    state.gold = balance;
    return result;
  };
  return state;
}

export function item(fields) {
  const [owned, equipped, stashed, bound, base, rank, current, maximum, stock] = fields;
  return { ownerId: owned ? playerId : 'other', equipment: equipped ? [{}] : [],
    inStash: Boolean(stashed), isSoulbound: Boolean(bound), template: { sellPrice: base },
    rarity: ITEM_RARITY_CONSTANTS.ORDER[rank], currentDurability: current === 65536 ? null : current,
    maxDurability: maximum, quantity: stock };
}

export async function single(fields, { absent = false, enforceInt = false } = {}) {
  const [, , , , , , , , stock, quantity, whole, gold] = fields;
  const state = fixture(absent ? [] : [['item', item(fields)]], gold, enforceInt);
  let status = 0, earned = 0;
  try {
    const answer = await sellItem(playerId, 'item', whole ? undefined : quantity);
    earned = answer.goldEarned;
    assert.equal(answer.newGold, state.gold);
    assert.deepEqual(state.credits, [earned]);
    assert.equal(state.attempts.length, 1);
  } catch (err) {
    if (err instanceof RangeError && enforceInt && err.message === 'synthetic int32 overflow') {
      assert.equal(state.gold, gold);
      assert.equal(state.items.get('item').quantity, stock);
      assert.equal(state.attempts.length, 1);
      assert.equal(state.credits.length, 1);
      return null;
    }
    status = codes.indexOf(err.code);
    if (status <= 0) throw err;
    assert.equal(state.gold, gold);
    assert.equal(state.attempts.length + state.credits.length, 0);
  }
  const remaining = absent ? stock : state.items.get('item')?.quantity ?? 0;
  return [status, stock - remaining, remaining, earned, state.gold, status ? 0 : remaining ? 1 : 2,
    Number(state.gold <= INT_MAX)];
}

export async function bulk(items, ids, gold, enforceInt = false) {
  const state = fixture(items, gold, enforceInt);
  let result;
  try {
    result = await sellBulk(playerId, ids);
  } catch (err) {
    if (!(err instanceof RangeError && enforceInt && err.message === 'synthetic int32 overflow')) throw err;
    assert.equal(state.gold, gold);
    assert.deepEqual(state.items, new Map(items));
    assert.equal(state.credits.length, 1);
    return null;
  }
  assert.deepEqual(state.lookups, ids);
  assert.deepEqual(state.credits, [result.totalGoldEarned]);
  assert.equal(result.soldCount, state.attempts.length);
  assert.equal(result.newGold, state.gold);
  return { ...result, removed: state.attempts.map(([id, quantity]) => {
    assert.equal(quantity, 0);
    assert.ok(!state.items.has(id));
    return id;
  }) };
}
