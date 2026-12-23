// Original pack decisions on synthetic rows. Run in a dedicated Node process
// because the original services share one Prisma client and system clock.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const game = new URL(process.platform === 'win32' ? '../../../turns-lab/' : '../../game/', import.meta.url);
const files = {
  shared,
  types: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  capacity: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
    '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  gem: ['packages/game-engine/src/gathering/gatheringCrit.ts',
    '754b6fdcb91442dd733065526d816925a3f8b936821bad4af826ba40dee470d7'],
  events: ['packages/game-engine/src/events/applyEventModifiers.ts',
    '6eb8d0c0974c111d6836ff448a85c1a7b4e18498ad658e5e517e26b05b047c83'],
  routes: ['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  router: ['apps/api/src/routes/inventory.ts',
    '7221b53dbab155ea5fccf5a75401a388a8c788e6a0deb61cb4a8c3592c1d6833'],
  stash: ['apps/api/src/services/stashService.ts',
    '6c313d2e04c4c122edc6d3c77d7b4b779848be21ee17e65ccf26ba626a5183df'],
  pending: ['apps/api/src/services/pendingLootService.ts',
    '6df6e42e5d100822e7c5b1bcc95af68fe8ccd459a7a08ee5daaec941561679d6'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  premium: ['apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  cache: ['apps/api/src/services/cacheLootService.ts',
    '34546e2bddd169d7fe0e9b0a681f73c6e2a4a5f422f8f9cddbbf799a9333200f'],
  gather: ['apps/api/src/services/gatheringRouteService.ts',
    'ae6d3b595659f734318fc3d4af3b4bb275a18afa32261fa58bab176c1e95383a'],
  details: ['apps/api/src/services/gatheringResult.ts',
    'adf042e569ba22cde61fa261c09362834b3433480065d36eebc39365b5f4f2b3'],
  helpers: ['apps/api/src/services/crafting/helpers.ts',
    '5c97614082087491ea8d793b76fe4d3251c7e165d7142de89d7e35b1ab9726fc'],
  craft: ['apps/api/src/services/crafting/craftRouteService.ts',
    '47cfe749203abaa8ce4b6452e4aa60fea7da4384dd7c30c17eee71a39f6c05f5'],
};
const reexport = (...keys) => keys.map(key => `export * from '${new URL(files[key][0], game)}';`).join('\n');

// Capture handlers without HTTP. Bypass schema validation on typed fixtures.
// Keep the original slot, premium, item, turn-cost and gem decisions. Supply
// neutral guild/event/HP state and observe spending and XP at their boundaries.
const local = stub(`
  import {prisma} from '${database}';
  export const redis = {};
  let serial = 0;
  export const randomUUID = () => 'session-' + ++serial;
  const chain = () => z;
  export const z = {object:chain, string:chain, uuid:chain, number:chain, int:chain,
    positive:chain, optional:chain, array:chain, min:chain, max:chain, default:chain,
    trim:chain, toLowerCase:chain, regex:chain, refine:chain, parse:x => x};
  z.coerce = z;
  export const pendingLootArraySchema = z, safeParseRedisJson = JSON.parse;
  export const Router = () => ({
    use() {}, get() {}, post(path, run) { this[path] = run; }, delete(path, run) { this[path] = run; }
  });
  export const asyncHandler = x => x, routeJson = x => x, logger = {info() {}};
  export const getHpState = () => ({isRecovering:false}), getSkillLevel = () => 1;
  export const getEquipmentStats = () => ({luck:0}), getBuffValue = () => 0;
  export const getPlayerGuildModifiers = () => ({gatheringYield:0}), getPlayerGuildId = () => null;
  export const computeZoneModifiers = () => ({resourceYieldMultiplier:1});
  export const getPlayerTaxRateTx = () => ({taxRate:0}), calculateInflatedCost = x => x;
  export const calculateEffectiveTurns = x => x, applyGuildTaxTx = () => null, taxInfoFromResult = () => null;
  export const spendPlayerTurnsTx = (tx, id, n) => tx.spend(id, n);
  export const spendWithTaxTx = (tx, id, n) => ({turnSpend:tx.spend(id, n), taxResult:null});
  export const grantSkillXp = (id, skill, raw) => ({xpResult:{raw}});
  export const createActivityLog = () => ({id:'log'}), buildInventoryStateUpdates = x => x;
  export const fetchItemDTOs = ids => ids, fetchInventoryMeta = () => ({});
  const empty = () => [];
  export {empty as checkActivityLockout, empty as incrementStats, empty as checkAchievements,
    empty as trackProgress, empty as fetchSkillDTOs, empty as fetchCharacterProgression,
    empty as fetchResourceState, empty as fetchMaterialTotals, empty as computeEventSummaries,
    empty as getActiveEventsForZone, empty as getActiveWorldWideEvents};
  const excluded = () => {throw Error('Unexpected pack dependency');};
  export {excluded as authenticate, excluded as buildStateUpdates, excluded as useConsumable,
    excluded as repairAllEquipped, excluded as repairTurnCost, excluded as repairItemDurability,
    excluded as invalidateEquipmentCache, excluded as sellItem, excluded as sellBulk,
    excluded as getEventModifiersForEntity, excluded as addGuildXp, excluded as consumeBuffStandalone,
    excluded as broadcastCraftActivity, excluded as emitAchievementNotifications,
    excluded as respawnToHomeTown, excluded as setHp, excluded as enterRecoveringState};
`);
const aliases = {
  '@pocketrealm/database': database,
  '@pocketrealm/shared': stub(reexport('shared', 'types') + `
    export function isRarityAtLeast() { throw Error('Unexpected non-stack craft'); }`),
  '@pocketrealm/game-engine': stub(reexport('capacity', 'events', 'gem') + `
    const excluded = () => {throw Error('Unexpected gear craft or combat');};
    export {excluded as calculateCraftingCrit, excluded as rollBonusStatsForRarity,
      excluded as calculateCraftingTurnDiscount, excluded as calculateFleeResult};`),
  crypto: local, zod: local, express: local, '../redis': local, '../../logger': local,
  '../middleware/auth': local, '../utils/asyncHandler': local, '../utils/jsonColumnSchemas': local,
  '../middleware/errorHandler.js': errors, '../utils/random': 'random',
  './inventoryService': 'inventory', '../services/inventoryService.js': 'inventory',
  './premiumEntitlement': 'premium', './gatheringResult': 'details', './helpers': 'helpers',
  '../services/stashService': 'stash', '../services/pendingLootService': 'pending',
};
for (const prefix of ['../', '../../']) {
  aliases[prefix+'middleware/errorHandler'] = errors;
  aliases[prefix+'utils/routeHelpers.js'] = 'routes';
  aliases[prefix+'utils/routeServiceResponse'] = local;
  aliases[prefix+'services/inventoryService'] = 'inventory';
  aliases[prefix+'services/premiumEntitlement'] = 'premium';
  for (const key of ['activityLogService','chatActivityService','turnBankService','xpService',
    'combatStatsService.js','equipmentService.js','equipmentService','stateUpdateHelpers.js',
    'stateUpdateHelpers','worldEventService','guildService','guildTaxService','guildUpgradeService',
    'buffService','progressService','expeditionLockoutService','hpService.js','statsService.js',
    'achievementService.js','zoneDiscoveryService.js','consumableService','repairService','sellService']) {
    aliases[prefix+'services/'+key] = local;
  }
}
const {urls, close} = pinned(fileURLToPath(game), files, aliases);
const {prisma} = await import(database);
const {redis} = await import(local);
const {getInventoryState, consumeItemsByTemplateTx} = await import(urls.inventory);
const {assertCanAct} = await import(urls.routes);
const {inventoryRouter} = await import(urls.router);
const stash = await import(urls.stash);
const {storePendingLoot, getPendingLoot, claimPendingLoot} = await import(urls.pending);
const {grantCacheLootTx} = await import(urls.cache);
const {mineResourceNode} = await import(urls.gather);
const {craftItem} = await import(urls.craft);
close();

const playerId = 'fixture', player = {playerId}, epoch = 1_800_000_000_000;
const template = id => ({id, name:id, stackable:id !== 'gear',
  itemType:id === 'gear' ? 'armor' : 'resource', maxDurability:id === 'gear' ? 60 : null});
function loot(templateId, quantity = 1, rarity = 'common') {
  const {name, maxDurability} = template(templateId);
  return {templateId, templateName:name, quantity, rarity, bonusStats:null,
    currentDurability:maxDurability, maxDurability};
}

// Only implement queries made by the selected paths. Reads return snapshots
// and batch fetch order deliberately differs from request order.
function fixture(clock) {
  const rows = new Map(), sessions = new Map();
  const state = {zone:'town', until:epoch, spent:0, failCreate:0, rolls:[], pool:['ore']};
  let serial = 0;
  function put(id, templateId, quantity = 1, inStash = false, extra = {}) {
    assert.ok(!rows.has(id) && quantity > 0);
    const row = {id, ownerId:playerId, ...loot(templateId, quantity), template:template(templateId),
      createdAt:epoch-10, equipment:[], inStash, ...extra};
    rows.set(id, row);
    return row;
  }
  function findMany({where, orderBy}) {
    const matches = [...rows.values()].filter(row => Object.entries(where).every(([key, value]) => {
      if (key === 'equipment') {
        assert.deepEqual(value, {none:{}});
        return !row.equipment.length;
      }
      assert.ok(['ownerId','templateId','inStash','id'].includes(key));
      return value.in ? value.in.includes(row[key]) : row[key] === value;
    }));
    if (orderBy) {
      assert.deepEqual(orderBy, [{createdAt:'asc'}, {id:'asc'}]);
      matches.sort((a,b) => a.createdAt-b.createdAt || (a.id < b.id ? -1 : Number(a.id > b.id)));
    }
    return matches.map(row => ({...row}));
  }
  const item = {
    findMany, findFirst: query => findMany(query)[0] ?? null,
    findUnique: ({where:{id}}) => rows.has(id) ? {...rows.get(id)} : null,
    create({data}) {
      assert.equal(data.ownerId, playerId);
      if (state.failCreate && --state.failCreate === 0) throw Error('Injected write failure');
      return put('new-' + ++serial, data.templateId, data.quantity, false, {...data, createdAt:clock.now});
    },
    update({where:{id}, data}) {
      const row = rows.get(id);
      assert.equal(row.ownerId, playerId);
      const updated = {...row, ...data};
      assert.ok(updated.quantity > 0);
      rows.set(id, updated);
      return updated;
    },
    delete({where:{id}}) {
      assert.equal(rows.get(id).ownerId, playerId);
      assert.ok(rows.delete(id));
    },
  };
  const node = {zoneId:'field', zone:{name:'field'}, resourceType:'ore',
    skillRequired:'mining', levelRequired:1, baseYield:2};
  const recipe = id => ({resultTemplateId:id, resultTemplate:template(id),
    materials:[{templateId:'raw', quantity:2}]});
  Object.assign(prisma, {
    item,
    player:{findUnique({where}) {
      assert.deepEqual(where, {id:playerId});
      return {currentZoneId:state.zone, account:{isPremium:true, premiumExpiresAt:new Date(state.until)}};
    }},
    zone:{findUnique:({where}) => ({zoneType:where.id === 'town' ? 'town' : 'wild', maxCraftingLevel:20})},
    playerEquipment:{
      findFirst:({where}) => rows.get(where.itemId)?.equipment[0] ?? null,
      findMany({where}) {
        assert.deepEqual(where, {playerId, slot:{in:['backpack','belt']}, itemId:{not:null}});
        return [];
      },
    },
    playerResourceNode:{
      findUnique:() => ({id:'node', playerId, resourceNode:node, discoveredAt:new Date(),
        remainingCapacity:100, decayedCapacity:0}),
      updateMany:() => ({count:1}),
    },
    resourceNode:{findMany:() => state.pool.length ? [node] : []},
    itemTemplate:{
      findUnique:({where}) => template(where.id),
      findMany:({where}) => where.name ? [{id:'raw', name:'Rough Ruby'}] : [template('ore')],
      findFirst:({where}) => {
        assert.equal(where.name, 'Rough Ruby');
        return {id:'raw'};
      },
    },
    craftingRecipe:{
      findUnique:() => ({...recipe('ore'), id:'recipe', requiredLevel:1, skillType:'refining',
        turnCost:5, xpReward:8}),
      findMany({where}) {
        if (where.skillType === 'refining') return state.pool.map(recipe);
        // One family recipe, no additional zone fallback recipes.
        return where.mobFamilyId ? [recipe('gear')] : [];
      },
    },
    spend(id, spent) {
      assert.equal(id, playerId);
      state.spent += spent;
      return {spent};
    },
    $queryRaw({strings, values}) {
      assert.equal(values[0], playerId);
      assert.match(strings.join('?'), /ORDER BY created_at ASC, id ASC\s+FOR UPDATE/);
      return [];
    },
    async $transaction(run) {
      const before = new Map(rows), spent = state.spent;
      try {
        return await run(prisma);
      } catch (error) {
        rows.clear();
        for (const [id,row] of before) rows.set(id,row);
        state.spent = spent;
        throw error;
      }
    },
  });

  // Redis EX is relative to the write. BigInt keeps milliseconds exact even
  // for probe times outside Date's range. Reads never extend the deadline.
  Object.assign(redis, {
    set(key, data, mode, seconds) {
      assert.equal(mode, 'EX');
      assert.equal(seconds, 600);
      sessions.set(key, {data, expires:BigInt(clock.now) + BigInt(seconds)*1000n});
    },
    get(key) {
      const entry = sessions.get(key);
      if (entry && BigInt(clock.now) < entry.expires) return entry.data;
      sessions.delete(key);
      return null;
    },
    getdel(key) {
      const data = this.get(key);
      sessions.delete(key);
      return data;
    },
  });

  function stock(id = 'ore') {
    return [false,true].map(inStash => findMany({where:{ownerId:playerId, templateId:id, inStash}})
      .reduce((n,r) => n+r.quantity, 0));
  }
  const inventory = () => getInventoryState(playerId);
  async function fill(used, champion = 0) {
    state.until = epoch + champion;
    const start = (await inventory()).usedSlots;
    assert.ok(start <= used && used <= 1024);
    for (let i = start; i < used; i++) put('pad-'+i, 'gear', 1, false, {currentDurability:i%2 ? 0 : 1});
    assert.equal((await inventory()).usedSlots, used);
  }
  async function route(path, body) {
    let result;
    await inventoryRouter[path]({player, body, params:body, query:body}, {json:r => {result = r;}});
    assert.ok(result);
    return result;
  }
  async function cache(free, pool, rolls) {
    state.pool = pool;
    state.rolls = rolls;
    const result = await prisma.$transaction(tx => grantCacheLootTx(tx,
      {playerId, zoneId:'field', mobFamilyId:'family', luck:0, availableSlots:free}));
    assert.equal(state.rolls.length, 0);
    return result;
  }
  const consume = (amount, id = 'ore') => prisma.$transaction(tx =>
    consumeItemsByTemplateTx(tx, playerId, id, amount));
  const gather = () => mineResourceNode({player, body:{playerNodeId:'node', turns:30}});
  const craft = () => craftItem({player, body:{recipeId:'recipe', quantity:1}});
  return {put, rows, state, stock, inventory, fill, route, cache, consume, gather, craft};
}

let busy = false;
async function isolated(run) {
  assert.ok(!busy, 'Await the previous pack request');
  busy = true;
  const original = Date, random = Math.random, clock = {now:epoch};
  try {
    const lab = fixture(clock);
    globalThis.Date = class extends original {
      constructor(...args) { super(...(args.length ? args : [clock.now])); }
      static now() { return clock.now; }
    };
    Math.random = () => {
      assert.ok(lab.state.rolls.length, 'Unexpected random draw');
      return lab.state.rolls.shift();
    };
    return await run(lab, clock);
  } finally {
    globalThis.Date = original;
    Math.random = random;
    busy = false;
  }
}

// Force repeated draws of a single material so the second grant also tests
// whether the first grant, or its overflow, used the last free slot.
async function grant(lab, free, carried, champion = 0) {
  const n = champion ? 3 : 2;
  const before = lab.stock()[0];
  assert.equal(Boolean(before), !!carried);
  const result = await lab.cache(free, ['ore'], [0, ...Array(n).fill(0), 0.99]);
  const give = Number(result.materials.length > 0);
  assert.equal(lab.stock()[0]-before, give*n);
  assert.deepEqual(result.overflow, give ? [] : [loot('ore', n)]);
  return [give, free-result.slotsConsumed];
}

async function guard(run) {
  try {
    await run();
    return 0;
  } catch (error) {
    if (error.code === 'OVER_ENCUMBERED') return 1;
    if (error.code === 'BACKPACK_FULL') return 2;
    throw error;
  }
}

async function admission(lab, used, champion, action, carried) {
  assert.ok(champion <= 1 && carried <= 1 && used >= carried);
  const {put, state, inventory, route, stock} = lab;
  if (carried) {
    put('first','ore',3);
    put('duplicate','ore',4);
  }
  put('stored','ore',5,true);
  put('foreign','ore',6,false,{ownerId:'other'});
  put('worn','gear',1,false,{equipment:[playerId]});
  put('raw','raw',2,used === carried);
  await lab.fill(used, champion);
  const {capacity, availableSlots} = await inventory();
  const blocked = await guard(() => assertCanAct(playerId));
  const before = stock()[0], raw = stock('raw');
  async function run() {
    switch (action) {
      case 0: return blocked;
      case 1:
        state.zone = 'field';
        state.rolls = [0.99];
        return guard(async () => {
          const {results} = await lab.gather();
          assert.equal(stock()[0], before + results.totalYield);
          assert.equal(state.rolls.length, 0);
        });
      case 2:
        return guard(async () => {
          const {crafted} = await lab.craft();
          assert.equal(stock()[0], before + crafted.quantity);
          assert.deepEqual(stock('raw'), [0,0]);
        });
      case 3:
        return guard(() => route('/stash/withdraw', {itemId:'stored'}));
      case 4: {
        const {withdrawnCount} = await route('/stash/withdraw/batch', {itemIds:['stored','stored']});
        return withdrawnCount ? 0 : 2;
      }
      case 5: return (await grant(lab, availableSlots, carried, champion))[0] ? 0 : 2;
      default: return 3; // Probe protocol only.
    }
  }
  const code = await run();
  if (code) {
    assert.deepEqual(stock(), [before,5]);
    assert.deepEqual(stock('raw'), raw);
    assert.equal((await inventory()).usedSlots, used);
    assert.equal(state.spent, 0);
  } else {
    if (action === 3 || action === 4) assert.deepEqual(stock(), [before+5,0]);
    if (action === 1 || action === 2) assert.ok(state.spent > 0);
  }
  return [capacity, availableSlots, blocked, code];
}

async function consume(lab, carried, stored, stashFirst, quantity) {
  assert.ok(stashFirst <= 1);
  if (stored) lab.put('s','ore',stored,true,{createdAt:epoch-stashFirst});
  if (carried) lab.put('c','ore',carried,false,{createdAt:epoch-1+stashFirst});
  lab.put('foreign','ore',7,false,{ownerId:'other'});
  lab.put('other','raw',11);
  try {
    await lab.consume(quantity);
    const left = lab.stock();
    assert.equal(left[0]+left[1]+quantity, carried+stored);
    return [0,...left];
  } catch (error) {
    assert.equal(error.code, quantity ? 'INSUFFICIENT_ITEMS' : 'INVALID_QUANTITY');
    assert.deepEqual(lab.stock(), [carried,stored]);
    return [1,0,0];
  }
}

const limit = 1_000_000;
async function transfer(lab, from, to, quantity) {
  // Local save bounds do not exist in PocketRealm. Check the projected
  // destination after the service runs, before publishing the draft.
  if (from > limit || to > limit) return [1,0,0];
  if (from) lab.put('source','ore',from);
  if (to) lab.put('target','ore',to,true);
  try {
    await stash.depositItem(playerId, 'source', quantity);
  } catch (error) {
    assert.equal(error.code, from ? 'INVALID_QUANTITY' : 'NOT_FOUND');
    assert.deepEqual(lab.stock(), [from,to]);
    return [1,0,0];
  }
  const [left, moved] = lab.stock();
  assert.equal(left + moved, from + to);
  return moved > limit ? [1,0,0] : [0,left,moved];
}

async function active(clock, created, now) {
  // A session cannot yet exist before its local creation time.
  if (now < created) return [0];
  clock.now = created;
  const id = await storePendingLoot(playerId, [loot('ore')]);
  clock.now = now;
  return [Number((await getPendingLoot(playerId, id)) !== null)];
}

async function selection(lab, count, free, picks) {
  assert.ok(count <= 1024 && free <= 32);
  await lab.fill(32-free, 1);
  const items = Array.from({length:count}, (_,i) => loot('pick-'+i, i+1));
  const id = await storePendingLoot(playerId, items);
  const {claimedItemIds} = await claimPendingLoot(playerId, id, picks);
  const indices = claimedItemIds.map(key => {
    const {quantity, templateId} = lab.rows.get(key);
    assert.equal(templateId, items[quantity-1].templateId);
    return quantity-1;
  });
  assert.equal(await getPendingLoot(playerId, id), null);
  assert.equal((await lab.inventory()).availableSlots, free-indices.length);
  return [indices.length, ...indices];
}

// Numeric protocol shared by the deterministic transcript and focused checks.
// Only materialized fixture sizes are bounded. Use bigint for u64 timestamps.
export async function pack(op, ...args) {
  assert.ok(Number.isInteger(op) && op >= 0 && op <= 5);
  if (op === 3) {
    assert.ok(args.every(x => (typeof x === 'bigint' || Number.isSafeInteger(x)) &&
      x >= 0 && x <= 0xffffffffffffffffn));
  } else assert.ok(args.every(x => x === (x >>> 0)));
  const [a,b,n,...picks] = args;
  assert.equal(args.length, op === 4 ? 3+n : [4,4,3,2,null,2][op]);
  return isolated(async (lab,clock) => {
    switch (op) {
      case 0: return admission(lab, ...args);
      case 1: return consume(lab, ...args);
      case 2: return transfer(lab, ...args);
      case 3: return active(clock, a, b);
      case 4: return selection(lab, a, b, picks);
      case 5: {
        assert.ok(b <= 1);
        if (b) lab.put('ore','ore');
        const [give, remaining] = await grant(lab, a, b);
        if (!b) {
          // Independently give the same initial budget to another gear copy.
          lab.put('existing','gear');
          const gear = await lab.cache(a, [], [0,0,0]);
          assert.equal(a-gear.slotsConsumed, remaining);
          assert.equal(gear.newItemIds.length, give);
          assert.deepEqual(gear.overflow, give ? [] : [loot('gear')]);
        }
        return [give, remaining];
      }
    }
  });
}

// Stateful observations supplement the independent scalar probe requests.
async function transfers({put, rows, stock, route, consume, state}, clock) {
  put('old','ore',10);
  put('worn','gear',1,false,{equipment:[playerId]});
  put('broken','gear',1,false,{currentDurability:0});
  put('foreign','ore',4,false,{ownerId:'other'});
  const deposit = (itemId, quantity) => route('/stash/deposit', {itemId, quantity});
  const withdraw = (itemId, quantity) => route('/stash/withdraw', {itemId, quantity});
  state.zone = 'field';
  await assert.rejects(deposit('old',4), {code:'NOT_IN_TOWN'});
  await assert.rejects(withdraw('old'), {code:'NOT_IN_TOWN'});
  await assert.rejects(route('/:id',{id:'worn'}), {code:'ITEM_EQUIPPED'});
  state.zone = 'town';
  await assert.rejects(deposit('worn'), {code:'ITEM_EQUIPPED'});
  await assert.rejects(deposit('foreign'), {code:'NOT_FOUND'});
  await assert.rejects(withdraw('old'), {code:'NOT_IN_STASH'});
  await deposit('old',4);
  const [split] = await stash.listStash(playerId);
  assert.equal(split.createdAt, epoch);
  await assert.rejects(deposit(split.id), {code:'ALREADY_STASHED'});
  await assert.rejects(withdraw(split.id,5), {code:'INVALID_QUANTITY'});
  clock.now++;
  await withdraw(split.id,2);
  assert.equal(rows.get('old').createdAt, epoch-10);
  assert.deepEqual(stock(), [8,2]);
  await deposit('old',3);
  assert.equal(rows.get(split.id).createdAt, epoch);
  assert.deepEqual(stock(), [5,5]);
  await assert.rejects(consume(11), {code:'INSUFFICIENT_ITEMS'});
  assert.deepEqual(stock(), [5,5]);
  const forward = await consume(6);
  assert.deepEqual(forward, {fullyConsumedIds:['old'], partiallyConsumedIds:[split.id]});
  await withdraw(split.id,2);
  const reverse = await consume(3);
  assert.deepEqual(reverse.fullyConsumedIds, [split.id]);
  assert.deepEqual(stock(), [1,0]);
  const batch = await route('/stash/deposit/batch', {
    itemIds:['missing','worn','foreign','broken','broken',...reverse.partiallyConsumedIds]});
  assert.equal(batch.depositedCount, 2);
  await withdraw('broken');
  assert.deepEqual([rows.get('broken').currentDurability, rows.get('broken').inStash], [0,false]);
  assert.deepEqual(stock(), [0,1]);
  state.zone = 'field';
  put('supply','raw',5);
  assert.equal((await route('/:id',{id:'supply',quantity:2})).remainingQuantity, 3);
  assert.equal((await route('/:id',{id:'supply'})).destroyed, true);
  assert.ok(!rows.has('supply'));
  return {deposited:batch.depositedCount, consumed:[6,3], left:stock(), brokenReturned:true};
}

async function batch({put, rows, stock, fill, route, inventory}, clock) {
  put('last','ore',2,true);
  put('first','ore',3,true,{createdAt:epoch-20});
  put('skip','gear',1,true);
  put('later','raw',5,true);
  put('carry','raw',4);
  put('foreign','gear',1,true,{ownerId:'other'});
  await fill(31,1);
  const withdraw = itemIds => route('/stash/withdraw/batch',{itemIds});
  const first = await withdraw(['carry','foreign','missing','first','first','last','skip','later']);
  assert.equal(first.withdrawnCount,2);
  assert.deepEqual(stock(), [5,0]);
  assert.equal(rows.get('first').createdAt,epoch-20);
  assert.deepEqual(stock('raw'), [4,5]);
  assert.equal((await inventory()).availableSlots,0);
  await assert.rejects(route('/stash/withdraw',{itemId:'later'}), {code:'BACKPACK_FULL'});
  const full = await inventory();
  clock.now++;
  const expired = await inventory();
  assert.deepEqual([full.usedSlots,full.capacity,expired.usedSlots,expired.capacity], [32,32,32,24]);
  await assert.rejects(assertCanAct(playerId), {code:'OVER_ENCUMBERED'});
  assert.equal((await withdraw(['later','skip'])).withdrawnCount,1);
  assert.deepEqual(stock('raw'), [9,0]);
  assert.ok(rows.get('skip').inStash);
  return {used:expired.usedSlots, limits:[full.capacity,expired.capacity], merged:stock('raw')[0]};
}

async function work({put, fill, inventory, state, gather, craft, stock, route}) {
  put('old','raw',1,true,{createdAt:epoch-20});
  put('new','raw',1);
  await fill(24);
  await assert.rejects(craft(), {code:'BACKPACK_FULL'});
  assert.deepEqual(stock('raw'), [1,1]);
  assert.equal(state.spent,0);
  await route('/stash/deposit',{itemId:'pad-1'});
  const result = await craft();
  assert.deepEqual(result.stateUpdates.removed, ['old','new']);
  assert.deepEqual(stock('raw'), [0,0]);
  assert.deepEqual(stock(), [1,0]);
  put('extra','gear');
  assert.equal((await inventory()).usedSlots,24);
  state.zone = 'field';
  state.rolls = [0,0.99];
  const crit = await gather();
  assert.equal(crit.gemCrit.gemsFound,1);
  assert.equal((await inventory()).usedSlots,25);
  const over = await gather();
  assert.equal(state.rolls.length,0);
  assert.equal(over.results.totalYield,crit.results.totalYield);
  assert.equal(over.xp.raw,crit.xp.raw);
  assert.deepEqual(stock(), [1 + 2*crit.results.totalYield,0]);
  assert.deepEqual(stock('raw'), [1,0]);
  return {craftRemoved:result.stateUpdates.removed, gem:crit.gemCrit.gemsFound,
    used:(await inventory()).usedSlots, yield:over.results.totalYield, rawXp:over.xp.raw};
}

async function pending({put, state, rows, stock, fill, inventory, route}, clock) {
  put('carried','ore',3);
  await fill(22);
  const gear = loot('gear'), rare = loot('ore',1,'rare');
  const items = [loot('ore'),gear,rare,loot('ore',4),gear];
  const id = await storePendingLoot(playerId,items);
  const expires = await storePendingLoot(playerId,items);
  assert.notEqual(id,expires);
  const read = key => getPendingLoot(playerId,key);
  const claim = (sessionId,selectedIndices) => route('/loot/claim',{sessionId,selectedIndices});
  const missing = {code:'LOOT_EXPIRED'};
  const expected = [loot('ore',5),gear,rare,gear];
  assert.deepEqual(await read(id), expected);
  assert.equal(await getPendingLoot('foreign',id),null);
  await assert.rejects(claimPendingLoot('foreign',id,[0]),missing);
  await assert.rejects(claim('missing',[1]),missing);
  state.failCreate = 2;
  await assert.rejects(claim(id,[0,1]), /Injected write failure/);
  assert.deepEqual(stock(), [3,0]);
  assert.deepEqual(await read(id),expected);
  clock.now += 599999;
  assert.deepEqual(await read(expires),expected);
  // A merge takes a provisional slot. The service creates a separate row
  // and its actual occupied-slot count collapses duplicate templates.
  const result = await claim(id,[9,0,0,3,2]);
  const picked = result.stateUpdates.inventoryAdded.map(key => rows.get(key).templateId);
  assert.deepEqual(picked,['ore','gear']);
  assert.equal((await inventory()).usedSlots,23);
  await assert.rejects(claim(id,[0]),missing);
  assert.deepEqual(stock(), [8,0]);
  clock.now++;
  assert.equal(await read(expires),null);
  await assert.rejects(claim(expires,[1]),missing);
  const empty = await storePendingLoot(playerId,items);
  assert.deepEqual((await claim(empty,[])).stateUpdates.inventoryAdded,[]);
  await assert.rejects(claim(empty,[0]),missing);
  const full = await storePendingLoot(playerId,items);
  put('full','gear');
  assert.deepEqual((await claim(full,[0])).stateUpdates.inventoryAdded,[]);
  await assert.rejects(claim(full,[0]),missing);
  return {aggregated:expected.map(x => x.quantity), picked, remaining:stock()[0], expiredAtMs:clock.now-epoch};
}

async function caches({cache, stock, inventory, fill}) {
  await fill(23);
  const pool = ['ore','resin'];
  // Four material draws and one gear drop. Repeat with the remaining
  // budget and the first cache's persisted stack, then store one session.
  const open = (await inventory()).availableSlots;
  const first = await cache(open, pool, [0.99,0,0.9,0,0.9,0,0,0]);
  const second = await cache(open-first.slotsConsumed, pool, [0.99,0,0.9,0,0.9,0,0,0]);
  assert.deepEqual([first.slotsConsumed,second.slotsConsumed], [1,0]);
  assert.deepEqual(stock(), [4,0]);
  assert.deepEqual(stock('resin'), [0,0]);
  assert.equal((await inventory()).usedSlots,24);
  const id = await storePendingLoot(playerId,[...first.overflow,...second.overflow]);
  const saved = await getPendingLoot(playerId,id);
  assert.deepEqual(saved,[loot('resin',4),loot('gear'),loot('gear')]);
  return {granted:stock()[0], overflow:saved.map(x => [x.templateId,x.quantity])};
}

// Use the pinned pending service to fold a real stream of overflow
// rows, keeping distinct equipment in its original position.
export async function grouped(drops) {
  if (!drops.length) return [];
  return isolated(async () => {
    const entries = drops.map(([code, quantity]) => {
      const row = loot(String(code), quantity);
      if (code > 18) row.currentDurability = row.maxDurability = code > 33 ? 90 : 60;
      return row;
    });
    const id = await storePendingLoot(playerId, entries);
    const result = await getPendingLoot(playerId, id);
    return result.map(row => [Number(row.templateId), row.quantity]);
  });
}

export async function packScenarios() {
  return {transfers:await isolated(transfers), batch:await isolated(batch), work:await isolated(work),
    pending:await isolated(pending), caches:await isolated(caches)};
}
