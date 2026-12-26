// Node 24. The pinned expedition services and routes over tables in memory,
// with a supplied clock and supplied draws. What a player brings to a fight and
// how a round ends are supplied as well. raid-world.mjs takes both from the
// original.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

const service = (name, hash) => [`apps/api/src/services/${name}.ts`, hash];
const files = {
  shared,
  definitions:['packages/shared/src/constants/expeditionDefinitions.ts',
    '0da8159fff86d619dc5c6d2ad8938d72410e9a463174fc75888e125c67ed5864'],
  generator:['packages/game-engine/src/expedition/roomGenerator.ts',
    'ba01be80d886cc66efa6f2de5927e0b7a7792f3e1282ba7dc1a69157aac0c5c4'],
  calculator:['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  columns:['apps/api/src/utils/jsonColumnSchemas.ts',
    '0881f758023058e15b7e69788de7cefc3690650b5f2350e8fd0b121354c5564a'],
  enums:['apps/api/src/utils/validateEnum.ts',
    '9edecb0a8458ca33dcc911686ebc9878487128d4be1aa02a9220bf40f181ee10'],
  routes:['apps/api/src/routes/expedition.ts',
    '99e74cbd7e421f9ae19ad12f6e887cf752b2cf65eabfa09e36ae71f37c05a967'],
  turns:service('turnBankService','e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'),
  main:service('expeditionService','9836e954a29f25a3655c77dd288d07e99bd385e0262b903a27e3c501cd7f202b'),
  helpers:service('expeditionHelpers','b326aadc9e7452c14f4bea993dee3ee73f952db622ca548c3ff40be971ddf40e'),
  rounds:service('expeditionRoundService','b6eb69fe94775944bdfe8fa118c5ead8a930a6604fdefd8df070294de1446bb7'),
  transitions:service('expeditionTransitionService','450d432e045d4abb51ba9020f1543c70870be9054e2d0053db640fff12fd6ef7'),
  loot:service('expeditionLootService','95fca55de328aaa33807c93ac8bae0512c2191d577a970fe7d190fc7f6023c57'),
  lockout:service('expeditionLockoutService','049900dba9e64db7d184e1895651ddbb773aacf37b33c1719fc21db58454c57c'),
  shop:service('expeditionShopService','15b9a86b3c9d1f140d20b0b5506e4992b5ba864fa61dc36fde4a2a89b68f8d38'),
  cache:service('expeditionCombatCache','917b96298f759eb30b1a418dfb720080182d361ad3303a2bc629e976a035248b'),
};
export const source_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');

export const database = stub('export const prisma = {}, Prisma = {DbNull:null}; // expeditions');
const world = stub('export const calls = [], state = {}; // expeditions');
const said = name => `export const ${name} = async (...a) => { calls.push(['${name}',...a]); };`;
const outside = code => stub(`import {calls,state} from ${JSON.stringify(world)}; ${code}`);
const engine = stub(['generateExpeditionRooms','calculateMaxHp','calculateMaxStamina','calculateMaxMana',
  'resolveRaidRound','buildPlayerCombatStats','initThreatTable','calculateCurrentTurns','calculateTimeToCapMs',
  'calculateTurnProgress','spendTurns'].map(n => `export const ${n} = (...a) => impl.${n}(...a);`).join('\n')
  + ' export const impl = {}; // expeditions');

const siblings = Object.fromEntries(Object.entries({
  turnBankService:'turns', expeditionService:'main', expeditionHelpers:'helpers', expeditionRoundService:'rounds',
  expeditionTransitionService:'transitions', expeditionLootService:'loot', expeditionShopService:'shop',
  expeditionCombatCache:'cache',
}).flatMap(([name,key]) => [['./'+name,key],['../services/'+name,key]]));

const aliases = {
  ...siblings,
  '@pocketrealm/database':database,
  '@pocketrealm/shared':'shared',
  '@pocketrealm/shared/constants/expeditionDefinitions':'definitions',
  '@pocketrealm/game-engine':engine,
  '../middleware/errorHandler':errors,
  '../middleware/auth':stub('export const authenticate = null;'),
  '../middleware/seasonGuard':stub('export const requireActiveSeason = null;'),
  '../logger':stub('export const logger = {info() {}, warn() {}, error() {}};'),
  '../redis':outside(`export const redis = {
    async set(k,v) { state.redis.set(k,v); }, async get(k) { return state.redis.get(k) ?? null; },
    async keys(p) { const [a,b] = p.split('*'); return [...state.redis.keys()].filter(k => k.startsWith(a) && k.endsWith(b)); },
    async del(...ks) { for (const k of ks) state.redis.delete(k); } };`),
  '../socket':stub('export const getIo = () => null;'),
  '../utils/jsonColumnSchemas':'columns',
  '../utils/validateEnum':'enums',
  '../utils/asyncHandler':stub('export const asyncHandler = f => f;'),
  '../utils/routeHelpers':stub('export const paginationSchema = {}; export const buildPagination = (page,pageSize,total) => ({page,pageSize,total});'),
  '../services/stateUpdateHelpers':stub('export const buildStateUpdates = async () => ({});'),
  // The routes use it only for the shape of a request.
  zod:stub(`const any = new Proxy(() => {},{get:(_,k) => k === 'parse' ? v => v : any,apply:() => any}); export const z = any;`),
  'express':outside(`export const Router = () => {
    const add = verb => (path,...f) => { state.routes[verb+' '+path] = f.at(-1); };
    return {use() {}, get:add('GET'), post:add('POST'), patch:add('PATCH')}; };`),
  './guildService':outside(said('addGuildLog')),
  './playerNotifier':outside(said('notifyPlayer')),
  './roundTimerRegistry':outside(`export const roundTimerRegistry = {
    schedule:(kind,id,at) => calls.push(['schedule',kind,id,at.getTime()]), cancel:(kind,id) => calls.push(['cancel',kind,id]) };`),
  './premiumEntitlement':stub('export const getHasActivePremiumEntitlement = async () => false;'),
  './hpService':outside('export const getHpState = async id => ({isRecovering:state.recovering.has(id)});'),
  './equipmentService':outside('export const getEquipmentStats = async id => state.brings.equipment(id);'),
  './attributesService':outside('export const getPlayerProgressionState = async id => ({attributes:state.brings.attributes(id)});'),
  './combatStatsService':outside('export const getSkillLevel = async (id,skill) => state.brings.skills(id)[skill];'),
  './combatOrchestrationService':outside(`export const applyGuildCombatModifiers = (...a) => state.brings.modify(...a);
    export const fetchFreshTemplateData = async (...a) => state.brings.fresh(...a);
    export const preparePlayerForCombat = async (...a) => state.brings.prepare(...a);`),
  './potionService':outside('export const deductConsumedPotions = async (...a) => state.brings.drink(...a);'),
  './staticDataCacheService':outside('export const getCachedExpeditionMobTemplates = async () => state.enemies;'),
  './inventoryService':outside('export const getInventoryState = async () => state.inventory;'),
  './lootService':outside(`export const rollAndGrantLoot = async (...a) => { calls.push(['rollAndGrantLoot',...a]); return []; };
    export const enrichLootWithNames = async drops => drops;`),
};

const RealDate = Date, random = Math.random;
const plain = v => v !== null && typeof v === 'object' && !(v instanceof RealDate);
const tests = {
  in:(v,x) => x.includes(v), not:(v,x) => v !== x,
  gt:(v,x) => v !== null && v > x, gte:(v,x) => v !== null && v >= x, lte:(v,x) => v !== null && v <= x,
};

// A condition of the database client on one row, its relations included.
function holds(value, test) {
  if (test === undefined) return true;
  if (!plain(test)) return test instanceof RealDate ? value !== null && +value === +test : value === test;
  return Object.entries(test).every(([k,x]) => Object.hasOwn(tests,k) ? tests[k](value,x)
    : k.includes('_') ? holds(value,x) : holds(value?.[k] ?? null,x));
}

function write(row, data) {
  const cast = (k,n) => typeof row[k] === 'bigint' ? BigInt(n) : n;
  for (const [k,v] of Object.entries(data)) {
    if (v === undefined) continue;
    row[k] = plain(v) && 'increment' in v ? row[k]+cast(k,v.increment)
      : plain(v) && 'decrement' in v ? row[k]-cast(k,v.decrement) : cast(k,v);
  }
}

function connect(prisma, rows, now) {
  let last = 0;
  const one = (name,id) => rows[name].find(r => r.id === id) ?? null;
  const signed = id => rows.guildExpeditionMember.filter(m => m.expeditionId === id)
    .map(m => ({...m,player:one('player',m.playerId)}));
  const relations = {
    guildMember:r => ({guild:one('guild',r.guildId)}),
    guildExpedition:r => ({members:signed(r.id),_count:{members:signed(r.id).length}}),
    guildExpeditionMember:r => ({player:one('player',r.playerId),expedition:one('guildExpedition',r.expeditionId)}),
  };
  const defaults = {
    guildExpedition:() => ({wipeCount:0,completedAt:null,startedAt:now(),roundSummaries:null,expeditionAttemptLogs:null}),
    guildExpeditionMember:() => ({templateRound:1,activeEffects:[],threatValue:0,isKnockedOut:false,totalDamage:0n,
      totalHealing:0n,roomDamage:0n,roomHealing:0n,targetMobId:null,healTargetPlayerId:null,tokensEarned:0,signedUpAt:now()}),
  };
  for (const name of Object.keys(rows)) {
    const whole = r => structuredClone({...r,...relations[name]?.(r)});
    const found = where => rows[name].filter(r => holds({...r,...relations[name]?.(r)},where));
    const query = ({where,orderBy,skip = 0,take} = {}) => {
      const list = found(where);
      const [[key,way]] = Object.entries(orderBy ?? {id:''});
      if (way) list.sort((a,b) => (way === 'desc' ? -1 : 1)*(a[key]-b[key]));
      return list.slice(skip,take && skip+take).map(whole);
    };
    const first = a => query(a)[0] ?? null;
    const insert = data => {
      const row = {id:`${name}-${++last}`,...defaults[name]?.(),...data};
      rows[name].push(row);
      return row;
    };
    const change = ({where,data}) => { const list = found(where); for (const r of list) write(r,data); return list; };
    const drop = where => {
      const list = found(where);
      for (const r of list) rows[name].splice(rows[name].indexOf(r),1);
      return {count:list.length};
    };
    prisma[name] = {
      findUnique:async a => first(a), findFirst:async a => first(a), findMany:async a => query(a),
      findUniqueOrThrow:async a => { const r = first(a); assert.ok(r); return r; },
      count:async ({where}) => found(where).length,
      create:async ({data}) => whole(insert(data)),
      createMany:async ({data}) => { data.forEach(insert); return {count:data.length}; },
      update:async a => { const list = change(a); assert.equal(list.length,1); return whole(list[0]); },
      updateMany:async a => ({count:change(a).length}),
      deleteMany:async ({where}) => drop(where),
      upsert:async ({where,create,update}) => {
        const list = found(where);
        if (list.length) write(list[0],update); else insert(create);
      },
    };
  }
  prisma.$transaction = async work => typeof work === 'function' ? work(prisma) : Promise.all(work);
}

// Everybody the same, for decisions that do not depend on it.
const alike = {
  equipment:() => ({health:0}), attributes:() => ({vitality:1,evasion:1}), skills:() => ({melee:1,ranged:1,magic:1}),
  prepare:() => ({equipmentStats:{},attackSkill:'melee',attackLevel:1,progression:{attributes:{}},guildMods:{},
    perActionScaling:{},resources:{}}),
  fresh:() => ({playerTemplate:[],actionDefinitions:{},potionPool:[]}), modify() {}, drink() {},
};

// The words of realm/wilds. Every draw of the original takes the next one.
export const next = seed => (Math.imul(seed,1664525)+1013904223)>>>0;

export async function fixture(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  const source = pinned(game,files,aliases);
  try {
    const load = key => import(source.urls[key]);
    const constants = await load('shared'), definitions = await load('definitions'), generator = await load('generator');
    const turns = await load('calculator');
    const {prisma} = await import(database), {AppError} = await import(errors);
    const {calls,state} = await import(world), {impl} = await import(engine);
    const rows = Object.fromEntries(['guild','guildMember','guildUpgrade','guildProject','guildExpedition','guildExpeditionMember',
      'expeditionCooldown','player','zone','itemTemplate','item','turnBank','playerExpeditionBestiary'].map(n => [n,[]]));
    let clock = 0;
    connect(prisma,rows,() => new RealDate(clock));
    const themes = definitions.EXPEDITION_THEMES;
    const enemies = t => [...t.trash,...t.elites,t.miniBoss,t.regularAdd,t.casterAdd,t.finalBoss.mob];
    Object.assign(state,{routes:{},enemies:themes.flatMap(t => enemies(t).map(m => ({id:'template-'+m.name,name:m.name})))});
    Object.assign(impl,turns,{
      generateExpeditionRooms:generator.generateExpeditionRooms,
      calculateMaxHp:() => 105, calculateMaxStamina:() => 103, calculateMaxMana:() => 53,
      buildPlayerCombatStats:() => ({}), initThreatTable:ids => ids.map(playerId => ({playerId,threat:0})),
      resolveRaidRound:input => state.round(input),
    });
    const services = {main:await load('main'),rounds:await load('rounds'),lockout:await load('lockout'),
      shop:await load('shop')};
    await load('routes');

    function reset() {
      for (const list of Object.values(rows)) list.length = 0;
      calls.length = 0;
      Object.assign(state,{redis:new Map(),recovering:new Set(),brings:alike,inventory:{usedSlots:0,capacity:10},
        round:() => assert.fail('No round')});
    }

    // Run one request. Refusals come back as their code.
    async function at(now, work, seed) {
      let word = seed, used = 0;
      clock = now;
      globalThis.Date = class extends RealDate {
        constructor(...a) { super(...(a.length ? a : [now])); }
        static now() { return now; }
      };
      Math.random = () => {
        assert.notEqual(seed,undefined,'Unexpected draw');
        word = next(word);
        used++;
        return word/2**32;
      };
      try {
        return {code:'OK',value:await work(),word,used};
      } catch (e) {
        if (e instanceof AppError) return {code:e.code,status:e.status,message:e.message,word,used};
        throw e;
      } finally {
        globalThis.Date = RealDate;
        Math.random = random;
      }
    }
    const call = (route,playerId,params,body) => state.routes[route]({player:{playerId},params,body,query:{}},
      {json(v) { this.value = v; }, status() { return this; }});
    return {services,rows,state,calls,impl,reset,at,call,themes,enemies,constants,
      shop:definitions.EXPEDITION_SHOP_ITEMS,generate:generator.generateExpeditionRooms};
  } finally {
    source.close();
  }
}
