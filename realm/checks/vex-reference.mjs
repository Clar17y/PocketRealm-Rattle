// Node 24. The pinned exchange, stock, capacity and bestiary services on
// in-memory rows. Only the database, premium accounts and logs are replaced.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as smith} from './smith-reference.mjs';

const files = {
  shared,
  exchange: ['apps/api/src/services/vexExchangeService.ts',
    '170a5395a27c91266686255a19d575e45a5d694f4b67b5e43b46eef8537f2491'],
  definitions: ['apps/api/src/services/vexExchangeDefinitions.ts',
    '335a2523ddb60ad611273f4e4214d94690d6db6c384eab7a195335668e56d643'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  capacity: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
    '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  bosses: ['apps/api/src/services/bossBestiaryService.ts',
    '757203e426d2f16da247a5e635b50f95dee5f7882c61270edd054a8d06f7ffcf'],
  actions: ['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
};
const texts = {
  bestiary: ['apps/api/src/routes/bestiary.ts',
    '3b44cb8db0589a22a3f39591b56a3d5c66c9f46b3d551d303e0fe39caf0430b2'],
  screen: ['apps/web/src/components/screens/Bestiary.tsx',
    'ae7afc4d4da9cd41fdcff64a3cc2406632cbec92283be98e04d70eede315b76c'],
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const source_sha256 = hash(JSON.stringify({...files, ...texts}));
export const TRADER = 'trader';
export const TROPHIES = ['Alpha Wolf Fang', 'Spirit Essence'];
export const world = (gold, items, augments = [], equipment = []) => ({gold, items, augments, equipment});

function read(game, [path, digest]) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
  assert.equal(hash(bytes), digest, path);
  return bytes.toString();
}

// The bar and the two hints are computed by the page, not by the service.
function counters(game) {
  const source = read(game, texts.screen);
  const code = [/\{(Math\.min\(boss\.defeatCount, \d\))\}\/5</, /Defeat \{(\d - selectedBoss\.defeatCount)\} more to reveal stats/,
    /Defeat \{(\d - selectedBoss\.defeatCount)\} more to reveal rotation/].map(re => source.match(re)[1]);
  const run = compileFunction('return [' + code.join(',') + '];', ['boss', 'selectedBoss']);
  return defeatCount => run({defeatCount}, {defeatCount});
}

// The part of the monster list that hides the rounds nobody has survived.
function reveal(game, BOSS_TEMPLATES) {
  const source = read(game, texts.bestiary);
  const start = source.indexOf('bossRotation: (() => {'), end = source.indexOf('})(),', start);
  assert.ok(start >= 0 && end > start);
  const body = source.slice(start + 'bossRotation: '.length, end) + '})()';
  const run = compileFunction(stripTypeScriptTypes('const result = ' + body + ';') + 'return result;',
    ['mob', 'isHidden', 'rotationByMobId', 'BOSS_TEMPLATES']);
  return (name, survived) => run({id: 'mob', name, isBoss: true}, false, new Map([['mob', survived]]), BOSS_TEMPLATES);
}

const pick = (row, select) => Object.fromEntries(Object.keys(select).map(key => [key, row[key]]));

// Every query shape the services use, and an assertion for any other.
function client(store, templates) {
  const template = id => templates.get(id) ?? assert.fail(id);
  const joined = item => ({...item, template: template(item.templateId),
    itemAugments: store.augments.filter(a => a.itemId === item.id),
    equipment: store.equipment.filter(e => e.itemId === item.id)});
  const oldest = (a, b) => a.createdAt - b.createdAt || (a.id < b.id ? -1 : 1);
  const same = (item, where) => Object.entries(where).every(([key, value]) => {
    if (key === 'equipment') {
      assert.deepEqual(value, {none: {}});
      return !store.equipment.some(e => e.itemId === item.id);
    }
    assert.ok(Object.hasOwn(item, key) && typeof value !== 'object', key);
    return item[key] === value;
  });
  const one = id => store.items.find(i => i.id === id) ?? assert.fail(id);
  return {
    player: {
      findUnique: ({where}) => where.id === TRADER ? {gold: store.gold, seasonId: null} : null,
      updateMany({where, data}) {
        assert.deepEqual([where.id, where.gold.gte], [TRADER, data.gold.decrement]);
        if (store.gold < where.gold.gte) return {count: 0};
        store.gold -= data.gold.decrement;
        return {count: 1};
      },
    },
    itemTemplate: {
      findMany({where, take}) {
        assert.deepEqual([where.seasonId, take], [null, 1]);
        return [...templates.values()].filter(t => t.name === where.name)
          .sort((a, b) => a.id < b.id ? -1 : 1).slice(0, 1);
      },
    },
    item: {
      findMany: ({where, orderBy}) => {
        const rows = store.items.filter(i => same(i, where)).map(joined);
        if (!orderBy) return rows;
        assert.deepEqual(orderBy, [{createdAt: 'asc'}, {id: 'asc'}]);
        return rows.sort(oldest);
      },
      findUnique({where}) {
        const item = store.items.find(i => i.id === where.id);
        return item ? joined(item) : null;
      },
      update: ({where, data}) => Object.assign(one(where.id), data),
      updateMany({where, data}) {
        const rows = store.items.filter(i => same(i, where));
        for (const row of rows) Object.assign(row, data);
        return {count: rows.length};
      },
      create({data}) {
        const item = {id: 'made-' + store.items.length, createdAt: 1e6, inStash: false, bonusStats: null, ...data};
        store.items.push(item);
        return item;
      },
      delete({where}) { store.items.splice(store.items.indexOf(one(where.id)), 1); },
    },
    itemAugment: {
      create({data}) {
        if (store.augments.some(a => a.itemId === data.itemId && a.augmentType === data.augmentType)) {
          throw Object.assign(Error('unique'), {code: 'P2002'});
        }
        store.augments.push(data);
      },
    },
    playerEquipment: {
      findMany({where}) {
        assert.deepEqual(where.slot, {in: ['backpack', 'belt']});
        return store.equipment.filter(e => where.slot.in.includes(e.slot))
          .map(e => ({slot: e.slot, item: joined(one(e.itemId))}));
      },
    },
    $queryRaw: () => [],
  };
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  // Gives the native template numbers, which the seed itself does not have.
  const {recipes} = await smith(game);
  const cache = stub('export const mobs = {rows: []}; export const getCachedBossMobTemplates = () => mobs.rows;');
  const worn = stub('export const calls = []; export const invalidateEquipmentCache = id => { calls.push(id); };');
  const {urls, close} = pinned(game, files, {
    '@pocketrealm/database': database, '@pocketrealm/shared': 'shared', '@pocketrealm/game-engine': 'capacity',
    '@pocketrealm/shared/constants/bossTemplateDefinitions': 'actions', './gameConstants': 'shared',
    '../middleware/errorHandler': errors, './equipmentService': worn, './inventoryService': 'inventory',
    './vexExchangeDefinitions': 'definitions', './staticDataCacheService': cache, './ids': 'ids',
    './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = tx => tx.champion;'),
  });
  let exchange, inventory, bestiary, shown, catalogue, monsters, constants, VEX_EXCHANGES;
  try {
    exchange = await import(urls.exchange);
    inventory = await import(urls.inventory);
    bestiary = await import(urls.bosses);
    shown = reveal(game, (await import(urls.actions)).BOSS_TEMPLATES);
    catalogue = (await import(urls.items)).getAllItemTemplates();
    monsters = (await import(urls.mobs)).getAllMobTemplates().filter(m => m.isBoss);
    constants = (await import(urls.shared)).BESTIARY_UNLOCK_CONSTANTS;
    ({VEX_EXCHANGES} = await import(urls.definitions));
  } finally {
    close();
  }
  const {prisma, Prisma} = await import(database);
  Prisma.DbNull = null;
  const {mobs} = await import(cache);
  const {calls} = await import(worn);
  const {AppError} = await import(errors);
  const templates = new Map(catalogue.map(t => [t.id, t]));
  const crafted = new Map(recipes.filter(r => r.kind <= 36).map(r => [r.kind, r.resultTemplate]));
  const first = new Set([...crafted.values()].map(t => t.id));
  const rest = catalogue.filter(t => ['weapon', 'armor'].includes(t.itemType) && !first.has(t.id));
  assert.equal(rest.length, 126);
  const gear = kind => crafted.get(kind) ?? rest[kind - 37];
  const named = name => {
    const found = catalogue.filter(t => t.name === name);
    assert.equal(found.length, 1, name);
    return found[0];
  };

  // Other references share the substitute, so leave it empty after each call.
  async function using(own, run) {
    assert.deepEqual(Object.keys(prisma), [], 'Expected an idle fixture client');
    Object.assign(prisma, own);
    calls.length = 0;
    try {
      return await run();
    } finally {
      for (const key of Object.keys(own)) delete prisma[key];
    }
  }
  const on = (store, run) => using({...client(store, templates), champion: false, async $transaction(change) {
    const draft = structuredClone(store);
    const result = await change(client(draft, templates));
    Object.assign(store, draft);
    return result;
  }}, run);

  let made = 0;
  function piece(kind, more = {}) {
    const t = gear(kind);
    return {id: 'piece-' + made++, ownerId: TRADER, templateId: t.id, rarity: 'rare', quantity: 1, inStash: false,
      currentDurability: Math.min(7, t.maxDurability), maxDurability: t.maxDurability, bonusStats: null,
      isSoulbound: false, createdAt: 50, ...more};
  }
  // One stash row between the carried units that are older and newer than it.
  function trophies(name, [carried, stored, older]) {
    const templateId = named(name).id;
    return [[older, false], [stored, true], [carried - older, false]].map(([quantity, inStash], createdAt) =>
      ({id: 'trophy-' + createdAt, ownerId: TRADER, templateId, rarity: 'common', quantity, inStash, createdAt,
        currentDurability: null, maxDurability: null, bonusStats: null, isSoulbound: false}))
      .filter(r => r.quantity > 0);
  }

  return {
    piece, trophies, keys: VEX_EXCHANGES.map(e => e.key), catalogue, constants, gear, named, monsters, shown, counters: counters(game),
    async list(store) {
      const before = structuredClone(store);
      const {exchanges, gold} = await on(store, () => exchange.listVexExchanges(TRADER));
      assert.deepEqual(store, before);
      assert.equal(gold, store.gold);
      return exchanges;
    },
    free: async store => (await on(store, () => inventory.getInventoryState(TRADER))).availableSlots,
    // A refusal must leave every row alone and must not be a crash.
    async buy(store, key, targetItemId) {
      const before = structuredClone(store);
      try {
        const result = await on(store, () => exchange.purchaseVexExchange(TRADER, key, {targetItemId}));
        assert.deepEqual(calls, result.invalidatesEquipment ? [TRADER] : []);
        return {result};
      } catch (e) {
        if (!(e instanceof AppError)) throw e;
        assert.deepEqual([store, calls], [before, []]);
        return {error: e.code, message: e.message};
      }
    },
    async bosses(encounters) {
      mobs.rows = monsters;
      const bossParticipant = {findMany({where}) {
        assert.deepEqual(where, {playerId: TRADER});
        return encounters.map((encounter, i) => ({encounterId: 'fight-' + i, encounter}));
      }};
      return (await using({bossParticipant}, () => bestiary.getWorldBossBestiary(TRADER))).bosses;
    },
  };
}
