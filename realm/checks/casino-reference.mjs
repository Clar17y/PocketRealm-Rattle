// Node 24. Run the pinned casino routes, services and browser rules in memory.
// PostgreSQL, Redis, Socket.IO, React, the clock and the draws are stand-ins.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {database as common, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {constants, engine, typesSource} from '../../roulette/game.mjs';

const root = new URL('../../game/', import.meta.url), game = fileURLToPath(root);
// A copy of its own, so that another reference can fill the common one.
const database = common+'//casino';
export const files = {
  shared, types:typesSource,
  roulette:['packages/game-engine/src/casino/roulette.ts',
    '455d916857d1d07cebf245becfa83475e5776ea0dea6cf0a9bd29d48c448b7d4'],
  turns:['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  route:['apps/api/src/routes/casino.ts',
    '0359dc4c5ac8e67bd845fae1c740cd61e7cd584679d37f5cc90c93047b94a7e5'],
  helpers:['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  service:['apps/api/src/services/casinoService.ts',
    '4549b455a31b9dda15fd4742245bfadbccf73c257c244cdd3a45602afe3bf340'],
  bank:['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  choice:['apps/api/src/utils/validateEnum.ts',
    '9edecb0a8458ca33dcc911686ebc9878487128d4be1aa02a9220bf40f181ee10'],
  hook:['apps/web/src/hooks/useCasinoSocket.ts',
    'b974bcf500287ebb9c9b0a7da6a73dd55497be4c880a78eaf2d4343317252356'],
  texts:['apps/web/src/components/screens/casino/casinoUtils.ts',
    'f3060da838f7f012a5a31055321085c0131592b8e9fe43655694e308a1ffeb5a'],
  panels:['apps/web/src/components/screens/casino/CasinoHistoryPanels.tsx',
    '2e101381fd3ed16a0bbe489cd82160676efdf586a32cd51efdc1f4bd18410c21'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');

export const exportsFrom = (...sources) => stub(sources.map(([path]) =>
  'export * from '+JSON.stringify(new URL(path, root).href)+';').join(''));

// The few zod checks that these two routes and the round records use.
const zod = stub(`
  const make = checks => ({
    int:() => make([...checks,Number.isInteger]), positive:() => make([...checks,v => v > 0]),
    min:() => make(checks), max:() => make(checks), default:() => make(checks),
    parse(value) {
      if (!checks.every(ok => ok(value))) throw Object.assign(Error('Invalid input'),{code:'VALIDATION_ERROR'});
      return value;
    },
  });
  const number = () => make([Number.isFinite]);
  export const z = {
    number, coerce:{number}, string:() => make([v => typeof v === 'string']),
    enum:names => make([v => names.includes(v)]),
    object:shape => ({
      parse:value => Object.fromEntries(Object.entries(shape).map(([k,rule]) => [k,rule.parse(value?.[k])])),
      safeParse(value) {
        try { return {success:true,data:this.parse(value)}; } catch (error) { return {success:false,error}; }
      },
    }),
  };
`);
const local = stub(`
  import {z} from ${JSON.stringify(zod)};
  export const calls = [], routes = {}, limits = [];
  const record = name => (...args) => { calls.push([name,...args]); return []; };
  export const incrementStats = record('count'), checkAchievements = record('achievements'),
    trackProgress = record('progress');
  const never = name => () => { throw Error('Unexpected '+name); };
  export const emitAchievementNotifications = never('notice'), getHpState = never('hp'), setHp = never('hp'),
    enterRecoveringState = never('hp'), assertNotOverEncumbered = never('weight'),
    respawnToHomeTown = never('respawn'), calculateFleeResult = never('flee');
  export const logger = {info:never('log'),warn:never('log'),error:never('log')};
  export const Router = () => ({
    use() {}, get(path,...f) { routes['GET '+path] = f.at(-1); }, post(path,...f) { routes['POST '+path] = f.at(-1); },
  });
  export const authenticate = null, requireActiveSeason = null, asyncHandler = f => f;
  export const createEndpointLimiter = (...args) => { limits.push(args); };
  export const getHasActivePremiumEntitlement = () => false;
  export const activeRoundSchema = z.object({roundId:z.string(),startedAt:z.number()});
  export const resolvedRoundSchema = z.object({roundId:z.string(),startedAt:z.number(),result:z.number()});
  export const safeParseRedisJson = (raw,schema,fallback) => raw === null ? fallback : schema.parse(JSON.parse(raw));
`);

// Keys expire by the supplied clock, as EX asks.
const cache = stub(`
  export const memory = new Map();
  const live = key => {
    if (memory.get(key)?.[1] <= Date.now()) memory.delete(key);
    return memory.get(key);
  };
  export const redis = {
    get:key => live(key)?.[0] ?? null,
    set(key,value,ex,seconds,nx) {
      if (ex !== 'EX' || !(seconds > 0) || (nx ?? 'NX') !== 'NX') throw Error('Unexpected SET');
      if (nx && live(key)) return null;
      memory.set(key,[value,Date.now()+seconds*1000]);
      return 'OK';
    },
    del:key => memory.delete(key),
  };
`);

// One room, and one browser that runs its hook with the parts of React it uses.
const socket = stub(`
  const listeners = [], events = [];
  // Whatever is meant for one player only.
  export const notices = [];
  export const getIo = () => ({to:room => ({emit:(...event) =>
    room === 'chat:casino' ? events.push(event) : notices.push([room,...event])})});
  export const getSocket = () => ({on:(name,f) => listeners.push([name,f]), off() {}});
  export function deliver() {
    const sent = events.splice(0);
    for (const [name,data] of sent) for (const [on,f] of listeners) if (on === name) f(structuredClone(data));
    return sent;
  }
  let slots, at;
  const slot = make => { const i = at++; if (i === slots.length) slots.push(make()); return i; };
  export function mount(hook) {
    listeners.length = events.length = 0;
    const own = [], view = () => { slots = own; at = 0; return hook(true,'me'); };
    view();
    return view;
  }
  export const useState = first => {
    const mine = slots, i = slot(() => first);
    return [mine[i],next => { mine[i] = typeof next === 'function' ? next(mine[i]) : next; }];
  };
  export const useRef = current => slots[slot(() => ({current}))];
  export const useCallback = f => f, useMemo = f => f(), useEffect = f => { slot(f); };
`);

const INTEGER = 2_147_483_647; // PostgreSQL refuses a larger gold balance.
function tables() {
  let db;
  const row = (name,id) => {
    const found = db[name].find(r => r.id === id);
    assert.ok(found,name+' '+id);
    return found;
  };
  const inside = value => {
    if (value > INTEGER) throw Object.assign(Error('integer out of range'),{code:'22003'});
    return value;
  };
  const named = bet => ({...bet,player:{username:row('players',bet.playerId).username}});
  const client = {
    player:{
      findUnique:({where:{id}}) => ({...row('players',id)}),
      update({where:{id},data:{gold:{increment = 0,decrement = 0}}}) {
        const player = row('players',id);
        player.gold = inside(player.gold+increment-decrement);
        return {...player};
      },
    },
    zone:{findUnique:({where:{id}}) => ({zoneType:id})},
    turnBank:{
      findUnique:({where:{playerId}}) => ({...row('banks',playerId)}),
      updateMany({where:{playerId,...old},data}) {
        const bank = row('banks',playerId);
        assert.deepEqual({id:playerId,...old},{...bank});
        Object.assign(bank,data);
        return {count:1};
      },
    },
    rouletteRound:{
      create() {
        const n = db.rounds.length+1;
        db.rounds.push({id:'round-'+n,spinNumber:n,result:null,resolvedAt:null});
        return {...db.rounds.at(-1)};
      },
      findUnique:({where:{id}}) => ({...row('rounds',id)}),
      update:({where:{id},data}) => Object.assign(row('rounds',id),data),
      findMany({where,orderBy,take}) {
        assert.deepEqual([where,orderBy],[{result:{not:null}},{resolvedAt:'desc'}]);
        return db.rounds.filter(r => r.result !== null).sort((a,b) => b.resolvedAt-a.resolvedAt).slice(0,take);
      },
    },
    rouletteBet:{
      count:({where:{roundId,playerId}}) =>
        db.bets.filter(b => b.roundId === roundId && b.playerId === playerId).length,
      create({data}) { db.bets.push({id:'bet-'+(db.bets.length+1),payout:null,...data}); },
      update:({where:{id},data}) => Object.assign(row('bets',id),data),
      findMany:({where:{roundId}}) => db.bets.filter(b => b.roundId === roundId).map(named),
    },
    $executeRaw(parts,id,gold,again) {
      assert.match(parts.join('?'),/DO UPDATE SET peak_gold_held = GREATEST\(player_stats\.peak_gold_held, \?\)/);
      assert.equal(gold,again);
      const player = row('players',id);
      player.peak = Math.max(player.peak,gold);
    },
    async $transaction(run) {
      const before = Object.fromEntries(Object.entries(db).map(([k,rows]) => [k,rows.map(r => ({...r}))]));
      try { return await run(client); } catch (error) { db = before; throw error; }
    },
  };
  return {client,row,open(value) { db = value; },get db() { return db; }};
}

// More originals can run on the same tables, in place of the stand-ins for them.
export async function casino({files:more = {},names:other = {}} = {}) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const names = {
    '@pocketrealm/database':database, '@pocketrealm/shared':exportsFrom(files.shared,files.types), zod, express:local,
    react:socket, '@/lib/socket':socket, '../socket':socket, '../redis':cache, '../logger':local,
    '../middleware/errorHandler':errors, '../middleware/errorHandler.js':errors,
    '../utils/validateEnum':'choice', '../utils/jsonColumnSchemas':local, './turnBankService':'bank',
    './premiumEntitlement':local, './achievementService':local, '../services/casinoService':'service',
    '../utils/routeHelpers.js':'helpers',
  };
  for (const name of ['../middleware/auth','../utils/asyncHandler','../services/progressService',
    '../middleware/rateLimiter','../middleware/seasonGuard','../services/hpService.js',
    '../services/inventoryService.js','../services/statsService.js','../services/achievementService.js',
    '../services/zoneDiscoveryService.js']) names[name] = local;
  // The helpers also import a fighting rule that no casino route calls.
  names['@pocketrealm/game-engine'] = stub([local,...['roulette','turns'].map(name =>
    new URL(files[name][0],root).href)].map((url,i) =>
    (i ? 'export * from ' : 'export {calculateFleeResult} from ')+JSON.stringify(url)+';').join(''));
  const source = pinned(game,{...files,...more},{...names,...other});
  const [{casinoRouter},service,{useCasinoSocket},texts,{prisma},{calls,routes,limits},{memory},
    {deliver,mount,notices},...added] = await Promise.all([source.urls.route,source.urls.service,source.urls.hook,
    source.urls.texts,database,local,cache,socket,...Object.keys(more).map(name => source.urls[name])].map(url => import(url)));
  source.close();
  assert.ok(casinoRouter);
  assert.deepEqual(limits,[['casino',60_000,30]]);
  assert.deepEqual(Object.keys(routes).sort(),['GET /roulette/history','GET /roulette/round',
    'GET /roulette/stats','POST /exchange','POST /roulette/bet']);

  const store = tables(), draws = [];
  Object.assign(prisma,store.client);
  let now = 0;
  class Clock extends Date {
    constructor(...args) { super(...(args.length ? args : [now])); }
    static now() { return now; }
  }
  // Every call sees the supplied time, draws and an immediate retry timer.
  async function call(run) {
    const saved = [globalThis.Date,Math.random,globalThis.setTimeout];
    globalThis.Date = Clock;
    globalThis.setTimeout = f => { queueMicrotask(f); };
    Math.random = () => { assert.ok(draws.length,'Unexpected draw'); return draws.shift()/2**32; };
    let answer;
    try {
      answer = {code:'OK',body:await run()};
    } catch (error) {
      if (!error.code) throw error;
      answer = {code:error.code,message:error.message,status:error.status};
    } finally {
      [globalThis.Date,Math.random,globalThis.setTimeout] = saved;
    }
    return {...answer,events:deliver(),notices:notices.splice(0)};
  }

  // The component's own expressions, cut from its source that pinned() checked.
  const text = execFileSync('git',['-C',game,'show',revision+':'+files.panels[0]]).toString();
  const cut = (from,to) => {
    const start = text.indexOf(from);
    assert.ok(start > 0 && text.indexOf(from,start+1) < 0,from);
    return text.slice(start,text.indexOf(to,start));
  };
  // It shows the first ten of this order.
  const list = label => {
    const [,code] = cut('<CasinoHeatMapColumn label="'+label+'"','.map((stat)')
      .match(/>\s*\{(numberStats[^]*)\.slice\(0, 10\)\s*$/);
    return new Function('numberStats','return '+code);
  };
  const width = new Function('stat','CASINO_CONSTANTS','return `'+cut('${Math.min(100,','`,\n')+'`');

  return {
    prisma, added:Object.fromEntries(Object.keys(more).map((name,i) => [name,added[i]])),
    constants:constants.CASINO_CONSTANTS, engine, texts, draws, calls,
    get db() { return store.db; },
    player:id => store.row('players',id),
    at(time) { now = time; },
    // A new casino with empty tables. Everybody watches the same room.
    open(players) {
      memory.clear();
      draws.length = calls.length = 0;
      store.open({
        players:players.map(p => ({peak:0,currentZoneId:'town',username:p.id,...p})),
        banks:players.map(p => ({id:p.id,currentTurns:p.turns ?? 0,regenProgress:0,lastRegenAt:new Date(now)})),
        rounds:[],bets:[],
      });
      return mount(useCasinoSocket);
    },
    forget(key) { memory.delete(key); },
    request:(player,path,body) => call(async () => {
      let sent;
      await routes[path]({player:{playerId:player},body},{json(value) { assert.ok(!sent); sent = value; }});
      return JSON.parse(JSON.stringify(sent));
    }),
    // Around the route's schema, which refuses some stakes before the service does.
    bet:(player,type,value,amount) => call(() => service.placeBet(player,type,value,amount)),
    hot:list('Hot'), cold:list('Cold'),
    width:stat => Number.parseFloat(width(stat,constants.CASINO_CONSTANTS)),
  };
}
