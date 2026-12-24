// Node 24, offline. Call equip and stats serially, as both use the services'
// Prisma singleton. They take wire numbers and return unformatted results.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as relics} from './relics-reference.mjs';

const slots = ['main_hand','off_hand','head','chest','legs','boots','gloves','belt',
  'ring','neck','charm','backpack'];
const skills = [null,'melee','ranged','magic'];
const statNames = ['attack','rangedPower','magicPower','accuracy','armor','magicDefence',
  'health','dodge','luck','critChance','critDamage','inventorySlots'];
const playerId = 'fixture', itemId = 'piece', cacheKey = 'equipment:stats:' + playerId;

function range(x, min, max) {
  assert.ok(Number.isInteger(x) && min <= x && x <= max, `Expected ${min}..${max}, got ${x}`);
  return x;
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  // Load the seed once with stable IDS paths. Inventory, capacity and the
  // Champion stub are shared with relics via Node's module cache.
  const {gear, byId} = await relics(game);
  const ids = new Set(gear);
  for (const t of byId.values()) {
    if (t.itemType === 'weapon' || t.itemType === 'armor') ids.add(t.id);
  }
  const templates = [...ids].map(id => byId.get(id));
  assert.deepEqual([gear.length, templates.length], [36,162]);
  assert.deepEqual(templates.slice(0,36).map(t => t.id), gear);
  assert.deepEqual(new Set(templates.map(t => t.slot)), new Set(slots));
  for (const t of templates) {
    assert.equal(t.itemType, t.slot === 'main_hand' ? 'weapon' : 'armor');
    assert.equal(t.maxDurability === 0, t.slot === 'backpack');
    assert.equal(t.stackable, false);
    if (t.itemType === 'weapon') range(skills.indexOf(t.requiredSkill),1,3);
    else assert.equal(t.requiredSkill,null);
    range(t.requiredLevel, 1, 100);
  }

  const files = {
    shared,
    player:['packages/shared/src/types/player.types.ts',
      'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
    equipment:['apps/api/src/services/equipmentService.ts',
      'a6ed7666b9df257ddbe706a4d0d17daedc38a23f3d62eb4311e147f10e62312c'],
    inventory:['apps/api/src/services/inventoryService.ts',
      '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
    capacity:['packages/game-engine/src/inventory/inventoryCapacity.ts',
      '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  };
  const reexport = key => 'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';';
  const cache = stub(`
    import {prisma} from ${JSON.stringify(database)};
    export const cachedQuery = (...args) => prisma.readCache(...args);
    export const invalidateCache = key => prisma.invalidate(key);
  `);
  const {urls, close} = pinned(game, files, {
    '@pocketrealm/database':database, '../middleware/errorHandler':errors,
    '@pocketrealm/shared':stub(reexport('shared') + reexport('player')),
    '@pocketrealm/game-engine':'capacity', './cacheService':cache,
    './premiumEntitlement':stub('export const getHasActivePremiumEntitlement = tx => tx.champion;'),
  });
  const {prisma} = await import(database);
  const {AppError} = await import(errors);
  const {ALL_EQUIPMENT_SLOTS} = await import(urls.player);
  const {ITEM_RARITY_CONSTANTS:{ORDER:rarities}} = await import(urls.shared);
  const {equipItem, getEquipmentStats} = await import(urls.equipment);
  const {getInventoryState} = await import(urls.inventory);
  close();
  assert.deepEqual([...ALL_EQUIPMENT_SLOTS].sort(), [...slots].sort());

  async function withClient(client, run) {
    assert.deepEqual(Object.keys(prisma), [], 'Expected an idle fixture client');
    Object.assign(prisma, client);
    try {
      return await run();
    } finally {
      for (const key of Object.keys(client)) delete prisma[key];
    }
  }

  const templateFor = kind => templates[range(kind, 1, templates.length)-1];
  async function equip(kind, requested, character, melee, ranged, magic, owned, quantity) {
    const template = templateFor(kind), slot = slots[range(requested,1,12)-1];
    const levels = [character,melee,ranged,magic];
    for (const level of levels) range(level,1,100);
    const ownerId = range(owned,0,1) ? playerId : 'other';
    const row = {id:itemId, ownerId, quantity:range(quantity,1,2), template};
    const calls = [];
    const client = {
      item:{findUnique(args) {
        assert.deepEqual(args, {where:{id:itemId}, include:{template:true}});
        calls.push('item');
        return structuredClone(row);
      }},
      player:{findUnique(args) {
        assert.equal(template.itemType, 'armor');
        assert.deepEqual(args, {where:{id:playerId}, select:{characterLevel:true}});
        calls.push('level');
        return {characterLevel:character};
      }},
      playerSkill:{findUnique(args) {
        assert.equal(template.itemType, 'weapon');
        const skillType = template.requiredSkill;
        assert.deepEqual(args, {where:{playerId_skillType:{playerId,skillType}}, select:{level:true}});
        calls.push('level');
        return {level:levels[skills.indexOf(skillType)]};
      }},
      playerEquipment:{
        findMany(args) {
          assert.deepEqual(args, {where:{playerId}, select:{slot:true}});
          calls.push('slots');
          return slots.map(slot => ({slot}));
        },
        updateMany(args) {
          assert.deepEqual(args, {where:{playerId,itemId}, data:{itemId:null}});
          calls.push('clear');
          return {count:0};
        },
        upsert(args) {
          assert.deepEqual(args, {where:{playerId_slot:{playerId,slot}},
            create:{playerId,slot,itemId}, update:{itemId}});
          calls.push('equip');
          return {playerId,slot,itemId};
        },
      },
      invalidate(key) {
        assert.equal(key, cacheKey);
        calls.push('invalidate');
      },
    };
    try {
      await withClient(client, () => equipItem(playerId, itemId, slot));
    } catch (error) {
      if (!(error instanceof AppError)) throw error;
      assert.ok(['NOT_FOUND','INVALID_SLOT','INVALID_STACK','INSUFFICIENT_LEVEL'].includes(error.code));
      // Even a clear affecting zero rows or a cache invalidation fails a refusal.
      assert.deepEqual(calls, error.code === 'INSUFFICIENT_LEVEL' ? ['slots','item','level'] : ['slots','item']);
      return error.code;
    }
    assert.deepEqual(calls, ['slots','item','level','clear','equip','invalidate']);
    return 'OK';
  }

  async function stats(champion, used, pieces) {
    range(champion,0,1);
    range(used,0,500);
    range(pieces.length,0,12);
    let last = -1;
    const equipped = pieces.map(([kind,rank,working,...bonus]) => {
      const template = templateFor(kind), {slot,maxDurability} = template;
      const index = slots.indexOf(slot);
      assert.ok(index > last, 'Expected unique pieces in slot order');
      last = index;
      const rarity = rarities[range(rank,1,5)-1];
      const currentDurability = range(working,0,Number(maxDurability > 0)) ? maxDurability : 0;
      assert.equal(bonus.length, statNames.length);
      const bonusStats = Object.fromEntries(statNames.map((name,i) => {
        const n = range(bonus[i],0,name === 'inventorySlots' ? 8 : 50);
        return [name, name === 'critChance' || name === 'critDamage' ? n/100 : n];
      }));
      return {slot, item:{template, currentDurability, rarity, bonusStats}};
    });
    const reads = [];
    const client = {
      champion:!!champion,
      readCache(key, read, ttl) {
        assert.deepEqual([key,ttl], [cacheKey,600]);
        reads.push('cache');
        return read();
      },
      playerEquipment:{findMany(args) {
        const filter = {playerId, itemId:{not:null}};
        if (args.where.slot) {
          assert.deepEqual(args, {where:{...filter, slot:{in:['backpack','belt']}},
            select:{slot:true, item:{select:{rarity:true, bonusStats:true,
              template:{select:{tier:true}}}}}});
          reads.push('capacity');
          return equipped.filter(row => args.where.slot.in.includes(row.slot));
        }
        assert.deepEqual(args, {where:filter, select:{slot:true,
          item:{select:{currentDurability:true, bonusStats:true,
            template:{select:{baseStats:true,maxDurability:true}}}}}});
        reads.push('stats');
        return equipped;
      }},
      item:{findMany(args) {
        assert.deepEqual(args, {where:{ownerId:playerId,inStash:false,equipment:{none:{}}},
          select:{templateId:true,template:{select:{stackable:true}}}});
        reads.push('used');
        // Occupancy only. Each selected row is a non-stackable, unequipped item.
        return Array(used).fill({templateId:templates[0].id, template:templates[0]});
      }},
    };
    return withClient(client, async () => {
      const totals = await getEquipmentStats(playerId);
      const inventory = await getInventoryState(playerId);
      assert.deepEqual(reads, ['cache','stats','used','capacity']);
      assert.equal(inventory.usedSlots, used);
      return {totals, ...inventory};
    });
  }
  return {templates, slots, skills, statNames, rarities, equip, stats};
}
