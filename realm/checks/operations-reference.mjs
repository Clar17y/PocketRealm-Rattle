// Node 24. Observe the pinned operator code: guard, route schemas, Champion
// time, report service, redaction, latency figures, readiness, the sweep.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

const api = 'apps/api/src/';
const files = {
  shared,
  player:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  tickets:['packages/shared/src/support/supportTickets.ts',
    '4b9a55a7ee4c888f2d1af112ae539ee10f5d220e9dc398900e8b03857df803e7'],
  redaction:[api+'services/supportTicketRedaction.ts',
    '0927bf6404528134b92663730031f2d9eec3a09b09998dc7c1e724dabdfd324c'],
  schemas:[api+'services/supportTicketSchemas.ts',
    'ffba5af4aec4a89e4581ff48800f3318beb6fd6c2477b0b80dcb0c2bbba15fa0'],
  support:[api+'services/supportTicketService.ts',
    '53cba280759107c60f803bccac1a0c0d61912ea4c0815d8a67b54987a5d5cf69'],
  entitlement:[api+'services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  premium:[api+'services/premiumService.ts',
    '09b1f019ab0a741341c6c8927eb69484133f0c98dc9d64245f3ea136c05c6d7f'],
  latency:[api+'services/apiLatencyMetricsService.ts',
    'eb70719c689f63a01acb9e360dddfa08978036ccd53b657346d4bf6c938df263'],
  latencyAdmin:[api+'services/admin/apiLatencyAdminService.ts',
    '326261ea51304240bb45dce84b2f5a4c05a1d7e5b87af023ab118383c045d318'],
  playerAdmin:[api+'services/admin/playerAdminService.ts',
    'f0d8ad7aeb06cf49b4d0d6f38809158ffc3651e718bc8a40b2c6b78ca84d78d7'],
  playerRoutes:[api+'routes/admin/player.ts',
    '249cdf086bd8caf28e8b1ca33069a9732072f42f56e94c8b9497c5ec2a3e5d70'],
  itemRoutes:[api+'routes/admin/items.ts',
    'e3cf8594d18bf5c911273da3f79706096303d9e42c30e222f8cb951aad546d31'],
  guildRoutes:[api+'routes/admin/guild.ts',
    '9d0dbf983f17fb5d2d845d6210d22dce51ea0b36ef0350b2ad27663cadba9b79'],
  worldRoutes:[api+'routes/admin/world.ts',
    'aacdf5b95b3086597326279ebccd5dc2659849eba683bc59ea74f3122d7bf39f'],
  health:[api+'routes/health.ts',
    '62fbe7736a7e9791571d16fd658af00f0afc55b335522cf04d063423c62541eb'],
  wrap:[api+'utils/asyncHandler.ts',
    'ab2de8e3c1f8158d40c107f9df8f69991bb85788aec3281fe50ede3d47c49446'],
  sweep:[api+'services/discordTurnsCappedSweep.ts',
    '86f358b91e459249806d602f3f34ccafad070ad28f7b86f13613f1d7cd679597'],
  guard:[api+'middleware/admin.ts',
    '5eb9a164ccd579f321625a45b2c5ea34c3fb35ccf0df8eb18c421e3de9005cb1'],
  push:[api+'services/pushNotificationService.ts',
    'fd0e3c0a72714840b6511e5fc004af387816830c74dcf86a4cb72297d0fd38fa'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');

// Every stubbed service reports its call here. Nothing else is supplied.
const world = globalThis.__operations = {calls:[], health:{}, cap:100, sent:0};
const recorder = names => stub(names.map(n =>
  `export const ${n} = async (...a) => { globalThis.__operations.calls.push(['${n}', a]); return {}; };`).join('\n'));
const database = stub('export const prisma = {}, Prisma = { TransactionIsolationLevel: { Serializable: "Serializable" } };');
const quiet = stub('export const logger = {info(){}, warn(o){ if (o && o.err) throw o.err; }, error(o){ if (o && o.err) throw o.err; }};');
const express = stub(`export const Router = () => { const r = { routes: {} };
  for (const m of ['get','post','patch','delete']) r[m] = (path, ...h) => { r.routes[m + ' ' + path] = h.at(-1); };
  return r; };
  export const Request = null, Response = null, NextFunction = null;`);

// The part of zod that these schemas use. The limits are the arguments the
// pinned files pass. What `min`, `max`, `int`, `trim`, `optional`, `default`
// and `strict` mean is supplied here.
const zod = stub(`
const make = steps => {
  const run = v => { for (const s of steps) { const r = s(v); if (!r.ok) return r; v = r.value; } return {ok:true,value:v}; };
  const add = f => make([...steps,f]);
  const test = p => add(v => ({ok:!!p(v),value:v}));
  const size = v => typeof v === 'number' ? v : v.length;
  const unless = (skip,value) => make([v => skip(v) ? {ok:true,value:value(v)} : run(v)]);
  return {run,
    trim:() => add(v => ({ok:true,value:v.trim()})),
    min:n => test(v => size(v) >= n), max:n => test(v => size(v) <= n),
    int:() => test(Number.isInteger), nonnegative:() => test(v => v >= 0),
    url:() => test(v => URL.canParse(v)), regex:r => test(v => r.test(v)),
    uuid:() => test(v => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v)),
    datetime:() => test(v => !Number.isNaN(Date.parse(v))),
    refine:p => test(p), transform:f => add(v => ({ok:true,value:f(v,{addIssue(){}})})),
    optional:() => unless(v => v === undefined,v => v), nullable:() => unless(v => v === null,v => v),
    default:d => unless(v => v === undefined,() => d),
    parse(v) { const r = run(v); if (!r.ok) throw Object.assign(Error('Invalid input'),{name:'ZodError'}); return r.value; },
    safeParse(v) { const r = run(v); return {success:r.ok,data:r.value}; }};
};
const kind = name => () => make([v => ({ok:typeof v === name && v === v,value:v})]);
const object = (shape,strict) => {
  const type = make([v => {
    if (typeof v !== 'object' || v === null) return {ok:false};
    if (strict && Object.keys(v).some(k => !(k in shape))) return {ok:false};
    const value = {};
    for (const [k,t] of Object.entries(shape)) {
      const r = t.run(v[k]);
      if (!r.ok) return r;
      if (r.value !== undefined) value[k] = r.value;
    }
    return {ok:true,value};
  }]);
  type.strict = () => object(shape,true);
  return type;
};
const each = (items,inner) => items.every(i => inner.run(i).ok);
export const z = {string:kind('string'),number:kind('number'),boolean:kind('boolean'),
  enum:list => make([v => ({ok:list.includes(v),value:v})]),
  array:inner => make([v => ({ok:Array.isArray(v) && each(v,inner),value:v})]),
  record:(keys,inner) => make([v => ({ok:typeof v === 'object' && v !== null && each(Object.keys(v),keys) && each(Object.values(v),inner),value:v})]),
  object:shape => object(shape,false),
  coerce:{number:() => make([v => ({ok:!Number.isNaN(Number(v)),value:Number(v)})])},
  ZodIssueCode:{custom:'custom'}, NEVER:undefined};`);

export async function reference(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const aliases = {
    '@pocketrealm/database':database, '@pocketrealm/shared/support/supportTickets':'tickets',
    '@pocketrealm/shared/constants/gameConstants':'shared',
    '@pocketrealm/shared/discord/discordNotifications':stub(''),
    '@pocketrealm/game-engine':stub(`export const xpForLevel = l => l * 1000, characterLevelFromXp = x => 1,
      calculateCurrentTurns = current => current;`),
    'express':express, zod, 'socket.io':stub('export const Server = null;'), '../logger':quiet, '../../logger':quiet, '../middleware/errorHandler':errors, './errorHandler':errors,
    'web-push':stub('export default { setVapidDetails(){}, async sendNotification(){ globalThis.__operations.sent++; } };'),
    './supportTicketSchemas':'schemas', './supportTicketRedaction':'redaction',
    './discordLinkedPlayer':stub('export const DISCORD_LINK_REQUIRED_ERROR = {}, findLinkedDiscordPlayer = null;'),
    './stripeService':stub('export const retrieveStripeCheckoutSession = null;'),
    './metricsLogger':stub('export const collectMetrics = () => ({activeConnections:0, connectedPlayers:0, memoryUsageMb:0, eventLoopLagMs:0});'),
    '../apiLatencyMetricsService':'latency',
    '../attributesService':stub('export const normalizePlayerAttributes = a => a;'),
    '../premiumService':recorder(['grantPremiumDays','listPremiumPurchases']),
    '../stateUpdateHelpers':recorder(['buildStateUpdates']),
    '../turnBankService':recorder(['refundPlayerTurns']),
    './turnBankService':stub('export const getTurnConfig = async () => ({regenRate:1, bankCap:globalThis.__operations.cap});'),
    './adminAuditService':recorder(['adminAudit','adminAuditTx']),
    '../../utils/asyncHandler':'wrap',
    '../../services/admin/playerAdminService':recorder(['grantAdminPremium','grantAdminQuestTokens',
      'grantAdminTurns','grantAdminXp','listPlayerPremiumPurchases','setAdminPlayerAttributes',
      'setAdminPlayerLevel','setAdminSkillLevel','setAdminSkillLevels']),
    '../../services/admin/itemAdminService':recorder(['listAdminItemTemplates','grantAdminItem']),
    '../../services/admin/guildAdminService':recorder(['fillAdminExpedition','grantAdminGuildTreasury',
      'resetAdminExpeditionCooldowns']),
    '../../services/admin/zoneAdminService':recorder(['discoverAllAdminZones','listAdminMobFamilies',
      'listAdminResourceNodes','listAdminZones','spawnAdminEncounter','spawnAdminResourceNode',
      'teleportAdminPlayer']),
    '../services/healthChecks':stub(`const h = globalThis.__operations.health;
      export const checkDatabase = async () => h.files ? 'ok' : 'error', checkRedis = async () => h.sessions ? 'ok' : 'error',
      isShuttingDown = () => h.stopping;`),
  };
  const source = pinned(game,files,aliases);
  aliases['@pocketrealm/shared'] = stub(`export * from '${source.urls.shared}'; export * from '${source.urls.player}';`);
  try {
    const {prisma} = await import(database);
    const load = name => import(source.urls[name]);
    const [tickets,redaction,schemas,support,entitlement,premium,latency,latencyAdmin,playerAdmin,health,sweep,guard,push] =
      await Promise.all(['tickets','redaction','schemas','support','entitlement','premium','latency',
        'latencyAdmin','playerAdmin','health','sweep','guard','push'].map(load));
    const {ALL_SKILLS} = await load('player');
    const {Router} = await import(express);
    const router = Router();
    for (const [name,register] of [['playerRoutes','registerPlayerAdminRoutes'],['itemRoutes','registerItemAdminRoutes'],
      ['guildRoutes','registerGuildAdminRoutes'],['worldRoutes','registerWorldAdminRoutes']]) {
      (await load(name))[register](router);
    }
    const states = tickets.SUPPORT_TICKET_STATUSES, privacy = tickets.SUPPORT_TICKET_PRIVACY;
    assert.deepEqual(states,['new','needs_info','duplicate','accepted','rejected','security','known_issue','closed']);
    assert.deepEqual(privacy,['public_candidate','private','not_sure']);
    assert.equal(redaction.PRIVATE_SUPPORT_SUMMARY,'Private report body withheld. Review in staff support tools.');
    const zone = '123e4567-e89b-42d3-a456-426614174000';
    const bodies = [
      ['post /turns/grant','grantAdminTurns',amount => ({amount})],
      ['post /player/level','setAdminPlayerLevel',level => ({level})],
      ['post /set-skill-level','setAdminSkillLevel',level => ({skillType:ALL_SKILLS[0],level})],
      ['post /tokens/grant','grantAdminQuestTokens',amount => ({amount})],
      ['post /premium/grant','grantAdminPremium',days => ({playerId:'p',days})],
      ['post /items/grant','grantAdminItem',quantity => ({templateId:'t',quantity})],
      ['post /resource-nodes/spawn','spawnAdminResourceNode',capacity => ({resourceNodeId:zone,capacity})],
      ['post /guild/treasury','grantAdminGuildTreasury',amount => ({amount})],
    ];
    const ticket = {publicId:'SUP-1',status:'new',privacy:'private',category:'bug',area:'other',title:'t',
      description:'secret words',expectedBehavior:null,actualBehavior:null,reproductionSteps:null,
      reporterDisplayName:'n',discordReporterUserId:null,realmLabel:'r',seasonId:null,screen:null,appVersion:null,
      apiVersion:null,browser:null,device:null,requestId:null,sentryEventId:null,duplicateTicketIds:[],
      githubIssueUrl:null,sensitivityFlags:[],staffNotes:null,createdAt:new Date(0),updatedAt:new Date(0)};
    const report = {privacy:'private',category:'bug',area:'other',title:'A title',description:'A description'};
    const names = ['title','description','expectedBehavior','actualBehavior','reproductionSteps','screen','appVersion'];
    const upperBoundsMs = latency.DURATION_HISTOGRAM_UPPER_BOUNDS_MS;
    const written = async samples => {
      const rows = [];
      prisma.$transaction = fn => fn({apiLatencySnapshot:{findUnique:async () => null,create:async ({data}) => { rows.push(data); }}});
      prisma.apiLatencySnapshot = {deleteMany:async () => {}};
      for (const [statusCode,durationMs] of samples) {
        latency.recordApiLatencySample({method:'POST',route:'/api/v1/combat/start',statusCode,durationMs});
      }
      assert.deepEqual(await latency.flushApiLatencySnapshots(() => null,null),{flushedRows:1});
      return rows[0];
    };
    return {
      // The guard reads the role again for every request.
      async gate(role) {
        prisma.account = {findUnique:async () => role === null ? null : {role}};
        let failure;
        await guard.requireAdmin(role === undefined ? {} : {player:{accountId:'a'}},{},e => { failure = e ?? null; });
        assert.ok(failure === null || failure.code === 'FORBIDDEN');
        return failure === null ? 0 : 1;
      },
      async admits(kind,value) {
        const [route,service,body] = bodies[kind];
        world.calls.length = 0;
        let failure = null;
        await router.routes[route]({body:body(value),params:{},query:{},player:{playerId:'p'}},
          {json(){},status(){ return this; }},e => { failure = e; });
        const called = world.calls.some(([name]) => name === service);
        assert.equal(called,failure === null);
        if (failure) assert.equal(failure.name,'ZodError');
        return +called;
      },
      async points(current,level) {
        let increment;
        prisma.player = {findUniqueOrThrow:async () => ({characterLevel:current}),
          update:async ({data}) => { increment = data.attributePoints.increment; assert.equal(data.characterLevel,level); }};
        await playerAdmin.setAdminPlayerLevel('p',level);
        return increment;
      },
      async experience(current,amount) {
        let stored;
        prisma.player = {findUniqueOrThrow:async () => ({characterXp:BigInt(current),characterLevel:1}),
          update:async ({data}) => { stored = data.characterXp; }};
        await playerAdmin.grantAdminXp('p',amount);
        return stored;
      },
      champion:(until,now) => +entitlement.hasActivePremiumEntitlement(
        {isPremium:until !== 0,premiumExpiresAt:until ? new Date(until) : null},new Date(now)),
      extended:(until,now,days) =>
        premium.calculatePremiumGrantWindow(until ? new Date(until) : null,days,new Date(now)).grantedUntil.getTime(),
      closed:state => +tickets.isClosedSupportTicketStatus(states[state]),
      // Zero stands for no closing time. `now` replaces the service's clock.
      async closing(current,wanted,kept,now) {
        const before = kept ? new Date(kept) : null;
        let data, event;
        prisma.$transaction = fn => fn({
          supportTicket:{findUniqueOrThrow:async () => ({id:'i',status:states[current],closedAt:before}),
            update:async update => (data = update.data)},
          supportTicketEvent:{create:async create => { event = create.data; }},
        });
        await support.updateSupportTicket('SUP-1','a',{status:states[wanted]});
        assert.equal(event.eventType,current === wanted ? 'updated' : 'status_changed');
        if (data.closedAt === undefined) return kept;
        if (data.closedAt === null) return 0;
        return data.closedAt === before ? kept : now;
      },
      async page(wanted,found) {
        let query;
        prisma.supportTicket = {findMany:async q => { query = q; return Array.from({length:Math.min(found,q.take)},() => ticket); }};
        const {tickets:rows,hasMore} = await support.listSupportTicketsForExport(wanted ? {limit:wanted} : {});
        assert.equal(rows.length,Math.min(found,query.take-1));
        return {page:query.take-1,more:+hasMore,listed:states.map(s => +query.where.status.in.includes(s))};
      },
      withheld(index) {
        const body = redaction.toSupportTicketJsonlRecord({...ticket,privacy:privacy[index]}).body;
        assert.ok(body === redaction.PRIVATE_SUPPORT_SUMMARY || body === 'secret words');
        return +(body === redaction.PRIVATE_SUPPORT_SUMMARY);
      },
      text(field,length) {
        const value = 'x'.repeat(length);
        if (field === 7) return +schemas.updateSupportTicketSchema.safeParse({note:value}).success;
        return +schemas.createSupportTicketSchema.safeParse({...report,[names[field]]:value}).success;
      },
      redact:text => redaction.redactSupportText(text) ?? '',
      bucket:duration => latency.buildDurationHistogram([duration]).counts.indexOf(1),
      place:(percent,count) => latency.calculatePercentile(Array.from({length:count},(_,i) => i),percent),
      limit:index => upperBoundsMs[index] ?? latency.estimatePercentileFromHistogram(
        {upperBoundsMs,counts:upperBoundsMs.map((_,i) => +(i === index))},50),
      share:(counts,percent) => latency.estimatePercentileFromHistogram({upperBoundsMs,counts},percent),
      // Hundredths of a millisecond from thousandths.
      async average(durations) {
        const {avgMs,requestCount} = await written(durations.map(d => [200,d/1000]));
        assert.equal(requestCount,durations.length);
        return Math.round(avgMs*100);
      },
      // Failures of one action in 1/10,000, after the report has merged two rows.
      async failures(requests,client,server) {
        const row = (requestCount,clientErrorCount,serverErrorCount) => ({bucketStart:new Date(0),action:'combat.start',
          requestCount,clientErrorCount,serverErrorCount,avgMs:1,durationHistogram:null,
          activeConnections:0,connectedPlayers:0,eventLoopLagMs:0,memoryUsageMb:0});
        prisma.apiLatencySnapshot = {deleteMany:async () => {},findMany:async () => [row(requests-client,0,server),row(client,client,0)]};
        const {actions:[all],series:[step]} = await latencyAdmin.getAdminApiLatencyReport({period:'1h'});
        assert.equal(all.errorRate,step.errorRate);
        return Math.round(all.errorRate*10000);
      },
      // The length of each period and the width of its steps, both in milliseconds.
      async period(index) {
        const clock = Date.now, now = 1798156800000;
        let since;
        prisma.apiLatencySnapshot = {deleteMany:async () => {},findMany:async q => { since = q.where.bucketStart.gte.getTime(); return []; }};
        Date.now = () => now;
        try {
          const report = await latencyAdmin.getAdminApiLatencyReport({period:['1h','6h','24h','7d','30d'][index]});
          return [now-since,report.bucketSizeSeconds*1000];
        } finally { Date.now = clock; }
      },
      async class(status) {
        const row = await written([[status,1]]);
        const counts = [row.successCount,row.clientErrorCount,row.serverErrorCount];
        assert.equal(counts.reduce((a,b) => a+b),1);
        return counts.indexOf(1);
      },
      async ready(stopping,files,sessions) {
        Object.assign(world.health,{stopping,files,sessions});
        const seen = {};
        for (const path of ['/health/live','/health/ready','/health']) {
          let status, body;
          await health.healthRouter.routes['get '+path]({},{status(s){ status = s; return this; },json(b){ body = b; }});
          assert.deepEqual(Object.keys(body),['status']);
          seen[path] = [status,body.status];
        }
        assert.deepEqual(seen['/health/live'],[200,'ok']);
        assert.equal(seen['/health'][0],200);
        const [status,text] = seen['/health/ready'];
        assert.equal(status === 200,text === 'ok');
        return ['ok','error','shutting_down'].indexOf(text);
      },
      async sweep(turns,armed) {
        world.cap = 100;
        const noop = async () => ({});
        prisma.discordNotificationEvent = {deleteMany:noop,createMany:noop};
        prisma.discordNotificationPreference = {update:noop,
          findMany:async () => [{id:'x',discordGuildId:'g',discordUserId:'u',armed,lastFiredAt:null}]};
        prisma.discordAccountLink = {findFirst:async () => ({account:{activePlayer:{id:'p',username:'n',
          turnBank:{currentTurns:turns,lastRegenAt:new Date(0),regenProgress:0}}}})};
        prisma.$transaction = steps => Promise.all(steps);
        const summary = await sweep.runDiscordTurnsCappedSweep(new Date(0));
        assert.equal(summary.fired+summary.rearmed+summary.skipped <= 1,true);
        assert.equal(summary.skipped,0);
        return summary.fired ? 1 : summary.rearmed ? 2 : 0;
      },
      async told(wanted,subscribed) {
        world.sent = 0;
        prisma.player = {findUnique:async () => ({notifyBossKilled:wanted})};
        prisma.pushSubscription = {findMany:async () => subscribed ? [{id:'s',endpoint:'e',p256dh:'k',auth:'a'}] : []};
        await push.sendPush('p','bossKilled',{title:'t',body:'b'});
        return world.sent;
      },
    };
  } finally {
    source.close();
  }
}
