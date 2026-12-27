// Node 24. Run the pinned sign-in, reset, session and settings code on a supplied clock.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash,randomBytes} from 'node:crypto';
import {resolve} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {database,errors,pinned,revision,shared,stub} from '../../inventory/pinned.mjs';

const api = 'apps/api/src/', engine = 'packages/game-engine/src/', web = 'apps/web/src/';
const files = {
  shared,
  types:['packages/shared/src/types/player.types.ts','f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  service:[api+'services/authRouteService.ts','474abf08d9e12e59e77e9cdb0763d6b023d33edf92a83ec617fe03354a2d9086'],
  tokens:[api+'services/authTokenService.ts','674d491fc157a4ab11610ffbba573db178de62536a4799664c13d2ea2cdfe537'],
  sessions:[api+'services/authSessionService.ts','31df73956bf2c3f6d7ecaeebb560360ceb5ac647abfadd589c91bdde4afda80b'],
  accounts:[api+'services/authService.ts','5ef305206276be3af420ee8a84158306afa83d336dc1469054131013d09c53aa'],
  lockout:[api+'services/lockoutService.ts','7ba37bc760f1ee92b1366c132740f3d4a070aa5335258581bb4185aa1914bb10'],
  password:[api+'utils/passwordValidation.ts','8e2140580c94f4abda082111739b0d61fcdebd77d71f1f1b7521e9a32dc365b2'],
  common:[api+'constants/commonPasswords.ts','aa8ec563f28c033c9c25c46b9f443b5954afe2368e3e289f4bc677e7078b285d'],
  auth:[api+'middleware/auth.ts','20913feeea9a437f75135472f4ed5d132a85f61cb3540fb25c159bd35f27e17b'],
  limiter:[api+'middleware/rateLimiter.ts','b04b15617ff75dfd96dd0daa5f23b5b7ac4e3a39541f23be92875dce902bf3c4'],
  response:[api+'utils/routeServiceResponse.ts','3e7b4f51f8696dc1f543dcbdd87d2be221eda5b9c2f013a0a65eacc6c7130f8f'],
  handler:[api+'utils/asyncHandler.ts','ab2de8e3c1f8158d40c107f9df8f69991bb85788aec3281fe50ede3d47c49446'],
  authRoute:[api+'routes/auth.ts','e5c5ef8fdc1cba5cd5497cb75c0fd625f40a8a7ee1777384dcea62768d6c5250'],
  playerRoute:[api+'routes/player.ts','0813a39574a58cdeaee031d4691b1059dff8ae92b229900334835b305a2a0887'],
  rarity:[web+'lib/rarity.ts','43c0e07e6350ef0a2dd1c585d558de936b7592a323d6fac2e71cc1c0cb143685'],
  rest:[web+'app/game/hooks/useResourceActions.ts','51719073106c99f08dad14efe6b2bb0767622b03b54a629000c6546dc63c9f36'],
  hp:[engine+'hp/hpCalculator.ts','16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  stamina:[engine+'resources/staminaCalculator.ts','1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana:[engine+'resources/manaCalculator.ts','f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
};
const schema = ['packages/database/prisma/schema.prisma','aec080f26a3761471e8ba7dd9cc4d651c109236c935410bf7e59c33bda5345f5'];
export const source_sha256 = createHash('sha256').update(JSON.stringify({...files,schema})).digest('hex');

// Every import that these rules do not need fails loudly when it is called.
const unused = (...names) => stub(names.map(n => `export const ${n} = () => { throw Error('Unexpected ${n}'); };`).join('\n'));

// The part of zod that these two files use. --zod runs the same rows through
// the original's own version instead.
const smallZod = stub(`
const size = v => typeof v === 'string' ? v.length : v;
function type(tests) {
  const also = test => type([...tests,test]);
  const holds = v => tests.every(test => test(v));
  return {holds,refine:also,min:n => also(v => size(v) >= n),max:n => also(v => size(v) <= n),
    int:() => also(Number.isInteger),regex:r => also(v => r.test(v)),email:() => also(v => /^[^@ ]+@[^@ ]+[.][a-z]+$/.test(v)),
    uuid:() => also(v => /^[0-9a-f-]{36}$/.test(v)),or:other => type([v => holds(v) || other.holds(v)]),
    optional:() => type([v => v === undefined || holds(v)]),
    // The attributes route is loaded with the others and never called.
    positive:() => also(v => v > 0),default:() => type([]),
    parse(v) { if (!holds(v)) throw Object.assign(Error('Invalid input'),{name:'ZodError'}); return v; }};
}
const kind = name => () => type([v => typeof v === name]);
export const z = {string:kind('string'),number:kind('number'),boolean:kind('boolean'),custom:() => type([]),
  enum:list => type([v => list.includes(v)]),
  object(shape) {
    const known = v => Object.fromEntries(Object.keys(shape).filter(k => k in v).map(k => [k,v[k]]));
    const body = type([v => typeof v === 'object' && v !== null,v => Object.entries(shape).every(([k,t]) => t.holds(v[k]))]);
    const wrap = t => ({...t,refine:test => wrap(t.refine(v => test(known(v)))),parse:v => known(t.parse(v))});
    return wrap(body);
  }};`);

const RealDate = Date;
const day = 86400000;

// Prisma's own filters as far as the token code uses them.
function holds(row,where) {
  return Object.entries(where).every(([key,want]) => {
    if (key === 'OR') return want.some(w => holds(row,w));
    if (want === null || typeof want !== 'object') return row[key] === want;
    if ('lt' in want) return row[key] < want.lt;
    assert.deepEqual(want,{not:null});
    return row[key] !== null;
  });
}

function table(blank) {
  let rows = [], next = 1;
  return {
    clear() { rows = []; },
    create({data}) { rows.push({id:next++,...blank,...data}); },
    findUnique:({where}) => rows.find(r => holds(r,where)) ?? null,
    deleteMany({where}) { rows = rows.filter(r => !holds(r,where)); },
    updateMany({where,data}) {
      const found = rows.filter(r => holds(r,where));
      for (const r of found) Object.assign(r,data);
      return {count:found.length};
    },
  };
}

export async function fixture({game = fileURLToPath(new URL('../../game/',import.meta.url)),zod = smallZod} = {}) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  process.env.JWT_SECRET = randomBytes(32).toString('hex');
  const url = name => pathToFileURL(resolve(game,files[name][0])).href;
  const bundle = stub(['shared','types'].map(n => `export * from '${url(n)}';`).join('')+
    'export const TUTORIAL_COMPLETED = 13, TUTORIAL_SKIPPED = -1;');
  // Type names stay behind in imports that do not mark them.
  const express = stub(`export const routes = [], Request = null, Response = null, NextFunction = null;
    export const Router = () => new Proxy({},{get:(_,verb) => (...args) => { routes.push([verb,...args]); }});`);
  const redisStub = stub('export const redis = {};');
  const bcryptStub = stub('export default {};');
  const mail = stub('export const sent = []; export const sendVerificationEmail = async () => {};'+
    'export const sendPasswordResetEmail = async (to,token) => { sent.push(token); };');
  const web = stub('export const turns = [], state = {}; export const restEstimate = async () => ({data:state});'+
    'export const rest = async n => { turns.push(n); return {}; };'+
    'export const allocatePlayerAttribute = null, getHpState = null;');
  const source = pinned(game,files,{
    '@pocketrealm/database':database,'@pocketrealm/shared':bundle,zod,bcrypt:bcryptStub,express,
    '@pocketrealm/shared/utils/titleDisplay':unused('resolveAchievementTitleDisplay'),
    '@pocketrealm/game-engine':unused('shouldResetWindowCap'),
    jsonwebtoken:stub('let n = 0; export default {sign:() => "token"+n++};'),
    'express-rate-limit':stub('export default options => options;'),
    'rate-limit-redis':stub('export class RedisStore {}'),
    react:stub('export const useCallback = f => f;'),
    '../redis':redisStub,'../middleware/errorHandler':errors,'./errorHandler':errors,
    '../logger':stub('export const logger = {info(){},warn({err}){throw err},error({err}){throw err}};'),
    '../socket':stub('export const getIo = () => null, disconnectAccountSockets = () => {}, disconnectPlayerSockets = () => {};'),
    '../services/eventSchedulerService':stub('export const checkAndSpawnEvents = async () => {};'),
    '../services/emailService':mail,'./emailService':mail,
    './sentryContext':unused('attachSentryUser'),'../services/seasonCacheService':unused('getCachedSeason'),
    '../services/equipmentService':unused('ensureEquipmentSlots'),
    '../services/zoneDiscoveryService':unused('ensureStarterDiscoveries','ensureStarterEncounterAndNodes'),
    '../services/attributesService':unused('allocateAttributePoints','getPlayerProgressionState','normalizePlayerAttributes'),
    '../utils/routeHelpers.js':unused('trackAchievements'),'../services/buffService':unused('getActiveBuffs'),
    '../services/expeditionLockoutService':unused('clearStaleEncounterSiteLockout'),
    '../services/authTokenService':'tokens','./authTokenService':'tokens','../services/authSessionService':'sessions',
    '../services/authService':'accounts','../services/lockoutService':'lockout','../services/authRouteService':'service',
    '../middleware/auth':'auth','../middleware/rateLimiter':'limiter','../utils/passwordValidation':'password',
    '../constants/commonPasswords':'common','../utils/routeServiceResponse':'response','../utils/asyncHandler':'handler',
    '@/lib/analytics':unused('trackEvent'),'@/lib/api':web,'@/lib/tutorial':stub('export const TUTORIAL_STEP_ATTRIBUTE_POINTS = 0;'),
    '../applyStateUpdates':unused('applyStateUpdates'),'./useActivityLog':unused('nowStamp'),
  });
  let clock = 0;
  globalThis.Date = class extends RealDate {
    constructor(...args) { super(...(args.length ? args : [clock])); }
    static now() { return clock; }
  };
  try {
    const [service,auth,limits,passwords,common,rarity,resources,constants,hp,stamina,mana] = await Promise.all(
      ['service','auth','lockout','password','common','rarity','rest','shared','hp','stamina','mana'].map(n => import(source.urls[n])));
    await Promise.all([import(source.urls.authRoute),import(source.urls.playerRoute)]);
    const {routes} = await import(express);
    const {prisma} = await import(database);
    const {redis} = await import(redisStub);
    const {sent} = await import(mail);
    const quick = await import(web);
    const memory = new Map();
    const live = key => { const e = memory.get(key); if (e && clock >= e.until) memory.delete(key); return memory.get(key); };
    Object.assign(redis,{
      get:async key => live(key)?.count.toString() ?? null,
      del:async key => { memory.delete(key); },
      async incr(key) {
        if (!live(key)) memory.set(key,{count:0,until:Infinity});
        return ++memory.get(key).count;
      },
      async expire(key,seconds) { memory.get(key).until = clock+1000*seconds; },
    });
    const secret = password => 'hash of '+password;
    Object.assign((await import(bcryptStub)).default,{compare:async (p,h) => secret(p) === h,hash:async p => secret(p)});
    const player = {id:'player',username:'Alder',seasonId:null,isBot:false};
    const member = {id:'account',email:'alder@example.org',emailVerified:true,activePlayer:player,players:[],passwordHash:secret('right')};
    const resets = table({usedAt:null}), refresh = table({});
    let patched = null;
    Object.assign(prisma,{
      account:{findUnique:async ({where}) => where.email === member.email ? member : null,update:async ({data}) => { Object.assign(member,data); }},
      passwordResetToken:resets,refreshToken:refresh,
      player:{async update({data,select}) { patched = {data,fields:Object.keys(select)}; return data; }},
      $transaction:async work => Array.isArray(work) ? Promise.all(work) : work(prisma),
    });
    // 200 or the status of the original's own error.
    const status = work => work.then(() => 200,e => { if (!e.status && e.name !== 'ZodError') throw e; return e.status ?? 400; });
    const limiter = path => routes.find(([verb,p]) => verb === 'post' && p === path)[2];
    const settings = routes.find(([verb,path]) => verb === 'patch' && path === '/settings')[2];
    async function patch(body) {
      patched = null;
      let failure = null;
      await settings({player:{playerId:'player'},body},{json(){}},e => { failure = e; });
      if (failure && failure.name !== 'ZodError') throw failure;
      return failure ? null : patched;
    }
    const names = (await patch({lowHpWarning:true})).fields.filter(n => n !== 'homeTownId');
    const text = execFileSync('git',['-C',game,'show',revision+':'+schema[0]]);
    assert.equal(createHash('sha256').update(text).digest('hex'),schema[1]);
    const ranks = ['none','common','uncommon','rare','epic','legendary'];
    const reasons = [undefined,'Password must be at least 10 characters','Password must be at most 100 characters',
      'That password is too common — please choose something less guessable'];
    return {
      words:[...common.COMMON_PASSWORDS],names,ranks,
      threshold:constants.HP_CONSTANTS.LOW_HP_WARNING_THRESHOLD,
      limits:{'sign-in':limiter('/login')},registrations:limiter('/register'),
      resetHasNoLimiter:routes.find(([,path]) => path === '/reset-password').length === 3,
      password(value) {
        const {valid,reason} = passwords.validatePassword(value);
        const code = reasons.indexOf(reason);
        assert.ok(code >= 0 && valid === (code === 0));
        return code;
      },
      fresh() { memory.clear(); resets.clear(); refresh.clear(); member.passwordHash = secret('right'); },
      async recovery(now) { clock = now; return limits.checkEmailRateLimit(member.email); },
      async locked(now) { clock = now; return limits.isLockedOut(member.id); },
      async login(now,right,known = true) {
        clock = now;
        return status(service.loginAccount({body:{email:known ? member.email : 'nobody@example.org',password:right ? 'right' : 'wrong'}}));
      },
      async forgot(now) {
        clock = now;
        const before = sent.length;
        await service.requestPasswordReset({body:{email:member.email}});
        // The original answers first and issues the code afterwards.
        for (let i = 0; i < 20 && sent.length === before; i++) await new Promise(setImmediate);
        return sent.length > before ? sent.at(-1) : null;
      },
      async reset(now,token,password) {
        clock = now;
        const result = await status(service.resetAccountPassword({body:{token,password}}));
        assert.equal(member.passwordHash === secret(password),result === 200);
        member.passwordHash = secret('right');
        return result === 200;
      },
      expires:issued => auth.refreshTokenExpiresAt(issued).getTime(),
      cutoff:now => auth.sessionInactivityCutoff(now).getTime(),
      async setting(name,value) {
        const saved = await patch({[name]:value});
        if (saved) assert.deepEqual(saved.data,{[name]:value});
        return !!saved;
      },
      initial(name) {
        const raw = new RegExp('^\\s+'+name+'\\s+\\w+\\s+@default\\(([^)]*)\\)','m').exec(text)?.[1];
        const value = JSON.parse(raw);
        return typeof value === 'string' ? ranks.indexOf(value) : Number(value);
      },
      asks:(threshold,item) => rarity.rarityMeetsThreshold(ranks[item],ranks[threshold]),
      async rest(percent,[vitality,hpMissing],[level,staminaMissing],[magic,manaMissing],taxRate,turns) {
        const pool = (missing,restHealPerTurn) => ({current:0,max:missing,restHealPerTurn});
        Object.assign(quick.state,{healPerTurn:hp.calculateHealPerTurn(vitality),taxRate});
        quick.turns.length = 0;
        await resources.useResourceActions({
          hpState:{currentHp:0,maxHp:hpMissing,isRecovering:false},turns,quickRestHealPercent:percent,
          staminaState:pool(staminaMissing,stamina.calculateStaminaRestHealPerTurn(level,level,level)),
          manaState:pool(manaMissing,mana.calculateManaRestHealPerTurn(magic)),runAction:(_,work) => work(),
        }).handleQuickRest();
        return quick.turns.length ? quick.turns[0] : null;
      },
      day,
      close() { globalThis.Date = RealDate; source.close(); },
    };
  } catch (error) {
    globalThis.Date = RealDate;
    source.close();
    throw error;
  }
}
