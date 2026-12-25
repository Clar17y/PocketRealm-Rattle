// Node 24, offline. Use the same template order and Prisma singleton as outfit.
// Only the transaction boundary, cache and turn bank are simulated.
import assert from 'node:assert/strict';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as outfit} from './outfit-reference.mjs';

const playerId = 'fixture', id = 'instance';

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const {templates, rarities} = await outfit(game);
  const files = {
    shared,
    costs:['packages/shared/src/utils/repairUtils.ts',
      'bc9241a66588b3be04e08100b9e0fb97d47a69602f91be19fa64cbcd1ec205d2'],
    durability:['apps/api/src/services/durabilityService.ts',
      'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
    repair:['apps/api/src/services/repairService.ts',
      'dd00afddf334c2bdb43bc7d6dfc2550410d219cdf55ebc135875e50c45cf19cf'],
    engine:['packages/game-engine/src/inventory/sellPrice.ts',
      '8c03310bb677e95d9f5da342d141928b78b41d6e63d0b8f41b0b88097efc3ccf'],
    sale:['apps/api/src/services/sellService.ts',
      '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
  };
  const reexport = key => 'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';';
  const {urls, close} = pinned(game, files, {
    '@pocketrealm/database':database, '../middleware/errorHandler':errors,
    '@pocketrealm/shared':stub(reexport('shared') + reexport('costs')),
    '../constants/gameConstants':'shared', '@pocketrealm/game-engine':'engine',
    './equipmentService':stub('export function invalidateEquipmentCache() {}'),
    './turnBankService':stub('export const spendPlayerTurnsTx = (tx, player, n) => tx.spend(player, n);'),
  });
  const {prisma} = await import(database);
  const {repairTurnCost, repairAllEquipped} = await import(urls.repair);
  const {degradeEquippedDurabilityByHits, resolveExplorationDurabilityMultiplier} = await import(urls.durability);
  const {calculateSellPrice} = await import(urls.engine);
  const {sellItem} = await import(urls.sale);
  close();
  const factors = ['trash','elite'].map(role => resolveExplorationDurabilityMultiplier(null, role));
  assert.deepEqual(factors, [1,1.5]);

  // A workshop or Vex can make a piece stronger than its template.
  function instance(kind, current, maximum, rarity = 1, percent = 100) {
    const template = templates[kind-1];
    assert.ok(template && rarities[rarity-1]);
    assert.ok(maximum * 100 <= template.maxDurability * percent && current <= maximum * 100);
    assert.equal(maximum === 0, template.maxDurability === 0);
    return {id, ownerId:playerId, template, quantity:1, rarity:rarities[rarity-1],
      currentDurability:current / 100, maxDurability:maximum};
  }

  function equipped(item) {
    return {findMany({where}) {
      assert.deepEqual(where, {playerId, itemId:{not:null}});
      return [{slot:item.template.slot, item}];
    }};
  }

  // The service imports a singleton. Serialize requests and release it on errors.
  async function withClient(client, run) {
    assert.deepEqual(Object.keys(prisma), []);
    Object.assign(prisma, client);
    try {
      return await run();
    } finally {
      for (const key of Object.keys(client)) delete prisma[key];
    }
  }

  function terms(kind) {
    const {maxDurability, tier} = templates[kind-1];
    return [maxDurability, repairTurnCost(tier, false), repairTurnCost(tier, true)];
  }

  async function repair(kind, current, maximum, rarity, word, unpaid = false, percent = 100) {
    const item = instance(kind, current, maximum, rarity, percent);
    const events = [];
    const denied = Error('Turn debit refused');
    const tx = {
      spend(player, n) {
        assert.equal(player, playerId);
        events.push(['spend',n]);
        if (unpaid) throw denied;
        return {spent:n};
      },
      playerEquipment:{...equipped(item), updateMany({where, data}) {
        assert.deepEqual(where, {itemId:id});
        events.push(['clear',data.itemId]);
      }},
      item:{
        delete({where}) { events.push(['delete',where.id]); },
        updateMany({where, data}) {
          assert.deepEqual(where, {id, ownerId:playerId, currentDurability:current/100, maxDurability:maximum});
          events.push(['refill',data.currentDurability,data.maxDurability]);
          return {count:1};
        },
      },
    };
    let draws = 0;
    const run = () => repairAllEquipped(tx, playerId, () => {
      events.push(['draw',++draws]);
      return word / 2**32;
    });
    const cost = repairTurnCost(item.template.tier, current === 0);
    if (unpaid) {
      await assert.rejects(run(), e => e === denied);
      assert.deepEqual(events, [['spend',cost]]);
      return;
    }
    const result = await run();
    if (current === maximum * 100) {
      assert.deepEqual(result, {repaired:false, totalTurnCost:0, items:[]});
      assert.deepEqual(events, []);
      return [0,draws,current,maximum,0];
    }
    assert.equal(result.repaired, true);
    assert.equal(result.totalTurnCost, cost);
    assert.equal(result.items.length, 1);
    const row = result.items[0], next = row.maxDurability;
    assert.equal(row.itemId, id);
    assert.equal(row.currentDurability, next);
    assert.equal(row.turnCost, cost);
    assert.equal(row.destroyed, next === 0);
    assert.ok(next < maximum && maximum - next <= 6 - rarity);
    const writes = row.destroyed ? [['clear',null],['delete',id]] : [['refill',next,next]];
    assert.deepEqual(events, [['spend',cost],['draw',1],...writes]);
    return [result.totalTurnCost,draws,row.currentDurability*100,next,Number(row.destroyed)];
  }

  async function wear(kind, current, maximum, playerHits, mobHits, enhanced) {
    const item = instance(kind, current, maximum, 1, 145);
    const writes = [];
    const client = {playerEquipment:equipped(item), $transaction:run => run({item:{
      update({where, data}) {
        assert.equal(where.id, id);
        writes.push(data);
      },
    }})};
    const losses = await withClient(client, () =>
      degradeEquippedDurabilityByHits(playerId, playerHits, mobHits, factors[enhanced]));
    const hits = item.template.itemType === 'weapon' ? playerHits : mobHits;
    assert.equal(losses.length, Number(hits > 0));
    const [loss] = losses;
    const left = loss?.newDurability ?? item.currentDurability;
    assert.deepEqual(writes, left === item.currentDurability ? [] : [{currentDurability:left}]);
    const remaining = Math.round(left * 100);
    assert.equal(remaining, Math.max(0, current - Math.round((loss?.amount ?? 0) * 100)));
    const warning = Number(loss?.crossedWarningThreshold ?? false);
    const broken = Number(loss?.isBroken ?? false);
    assert.equal(broken, Number(current > 0 && remaining === 0));
    assert.ok(!warning || remaining > 0);
    return [remaining,warning,broken];
  }

  async function price(kind, current, maximum, rarity) {
    const item = instance(kind, current, maximum, rarity);
    const gold = calculateSellPrice({baseSellPrice:item.template.sellPrice, rarity:item.rarity,
      currentDurability:item.currentDurability, maxDurability:maximum});
    const writes = [];
    const client = {$transaction:run => run({
      item:{
        findUnique:() => ({...item, equipment:[], inStash:false, isSoulbound:false}),
        delete({where}) { writes.push(['delete',where.id]); },
      },
      player:{update({where, data}) {
        writes.push(['gold',where.id,data.gold.increment]);
        return {gold:data.gold.increment};
      }},
    })};
    await withClient(client, async () => {
      if (gold === 0) {
        await assert.rejects(sellItem(playerId,id), {code:'NOT_SELLABLE'});
        assert.deepEqual(writes, []);
      } else {
        assert.deepEqual(await sellItem(playerId,id), {goldEarned:gold, newGold:gold});
        assert.deepEqual(writes, [['delete',id],['gold',playerId,gold]]);
      }
    });
    return [gold];
  }
  return {templates, terms, repair, wear, price};
}
