// Synthetic in-memory client for the actual application service. No live I/O.
import assert from 'node:assert/strict';
import { database, errors, pinned, shared, stub } from './pinned.mjs';

const { urls, close } = pinned('game', {
  shared,
  engine: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
    '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
}, {
  '@pocketrealm/database': database,
  '@pocketrealm/game-engine': 'engine',
  '@pocketrealm/shared': 'shared',
  '../middleware/errorHandler': errors,
  './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = async db => db.champion;'),
});
const service = await import(urls.inventory);
const { getInventoryCapacity, getBackpackSlots } = await import(urls.engine);
const { ITEM_RARITY_CONSTANTS } = await import(urls.shared);
const { prisma } = await import(database);
close();

const owner = 'fixture', template = 'ore';
const orderBy = [{ createdAt: 'asc' }, { id: 'asc' }];
const stackId = n => 'item-' + n.toString().padStart(8, '0');
const compareId = (a, b) => a.id < b.id ? -1 : Number(a.id > b.id);

// Each scenario starts with new rows. Only the synthetic transaction wrapper
// can restore the original rows after an exception. Calls are serialized.
export async function consume(stacks, request, rollback) {
  const rows = stacks.map((quantity, i) => ({
    id: stackId(i), createdAt: i >> 1, quantity, ownerId: owner, templateId: template,
    inStash: i % 2 !== 0,
  })).reverse();
  rows.push({ id: 'other-owner', ownerId: 'other', templateId: template, quantity: 7 },
            { id: 'other-template', ownerId: owner, templateId: 'herb', quantity: 11 });
  const initial = new Map(rows.map(row => [row.id, row]));
  const store = new Map(initial);
  const stock = entries => [...entries.values()].reduce((n, row) => n + row.quantity, 0);
  const before = stock(initial);
  const deletes = [], updates = [];
  let locks = 0, reads = 0;
  const client = {
    async $queryRaw(query) {
      assert.equal(reads, 0);
      assert.deepEqual(query.values, [owner, template]);
      assert.match(query.strings.join('?'), /ORDER BY created_at ASC, id ASC\s+FOR UPDATE/);
      locks++;
      return [];
    },
    item: {
      async findMany(query) {
        assert.equal(locks, rollback);
        assert.deepEqual(query.where, { ownerId: owner, templateId: template });
        assert.deepEqual(query.orderBy, orderBy);
        reads++;
        return [...store.values()].filter(row => row.ownerId === query.where.ownerId &&
          row.templateId === query.where.templateId)
          .sort((a, b) => a.createdAt - b.createdAt || compareId(a, b))
          .map(({ id, quantity }) => ({ id, quantity }));
      },
      async delete({ where: { id } }) {
        assert.equal(reads, 1);
        assert.equal(id, stackId(deletes.length));
        assert.equal(updates.length, 0);
        assert.ok(store.delete(id));
        deletes.push(id);
      },
      async update({ where: { id }, data: { quantity } }) {
        assert.equal(reads, 1);
        assert.equal(id, stackId(deletes.length));
        assert.equal(updates.length, 0);
        assert.ok(quantity > 0 && quantity < store.get(id).quantity);
        store.set(id, { ...store.get(id), quantity });
        updates.push(id);
      },
    },
  };
  if (!rollback) Object.assign(prisma, client);
  let status = 0;
  try {
    const result = rollback
      ? await service.consumeItemsByTemplateTx(client, owner, template, request)
      : await service.consumeItemsByTemplate(owner, template, request);
    assert.deepEqual(result.fullyConsumedIds, deletes);
    assert.deepEqual(result.partiallyConsumedIds, updates);
  } catch (error) {
    if (error.code === 'INVALID_QUANTITY') status = 1;
    else if (error.code === 'INSUFFICIENT_ITEMS') status = 2;
    else throw error;
  }
  assert.equal(reads, Number(status !== 1));
  assert.equal(locks, rollback * reads);
  assert.equal(store.get('other-owner').quantity, 7);
  assert.equal(store.get('other-template').quantity, 11);
  const persisted = rollback && status !== 0 ? initial : store;
  const missing = status === 1 ? 0 : request - (before - stock(store));
  const partial = updates.length ? store.get(updates[0]).quantity : 0;
  return [status, deletes.length, partial, missing, initial.size - persisted.size, before - stock(persisted)];
}

export async function capacity(tier, rank, belt, champion, used) {
  const rarity = ITEM_RARITY_CONSTANTS.ORDER[rank];
  // Exercise the real empty-equipment path as well as a tier-zero row.
  const equipped = tier === 0 && rank === 0 && belt === 0 ? [] : [
    { slot: 'backpack', item: { rarity, template: { tier } } },
    { slot: 'belt', item: { bonusStats: { inventorySlots: belt } } },
  ];
  // Include two ignored rows, and a duplicate template that must use one slot.
  const rows = Array.from({ length: used }, (_, i) => ({
    ownerId: owner, templateId: i === 0 ? template : 'gear', inStash: false,
    equipped: false, template: { stackable: i === 0 },
  }));
  if (used) rows.push({ ...rows[0] });
  rows.push({ ownerId: owner, templateId: 'stash', inStash: true, equipped: false, template: { stackable: false } },
            { ownerId: owner, templateId: 'worn', inStash: false, equipped: true, template: { stackable: false } });
  Object.assign(prisma, {
    champion: Boolean(champion),
    playerEquipment: { async findMany({ where }) {
      assert.deepEqual(where, { playerId: owner, slot: { in: ['backpack', 'belt'] }, itemId: { not: null } });
      return equipped;
    } },
    item: { async findMany({ where }) {
      assert.deepEqual(where, { ownerId: owner, inStash: false, equipment: { none: {} } });
      return rows.filter(row => row.ownerId === where.ownerId && !row.inStash && !row.equipped);
    } },
  });
  const state = await service.getInventoryState(owner);
  assert.equal(state.usedSlots, used);
  assert.equal(state.capacity, getInventoryCapacity({ backpackTier: tier, backpackRarity: rarity,
    beltSlotBonus: belt, isChampion: Boolean(champion) }));
  let blocked = 0;
  try {
    await service.assertNotOverEncumbered(owner);
  } catch (err) {
    if (err.code !== 'OVER_ENCUMBERED') throw err;
    blocked = 1;
  }
  return [getBackpackSlots(tier, rarity), state.capacity, state.availableSlots, blocked];
}
