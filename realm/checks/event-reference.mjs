// Node 24, offline. Run the original event scheduler, event service and event
// discovery over tables in memory with a supplied clock and random stream.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const files = {
  shared,
  templates:['packages/shared/src/constants/worldEventTemplates.ts',
    '3c755e696355608aa4e096811b19d5dff8ae4fc8b5e75960ffcb819759dac433'],
  scheduler:['apps/api/src/services/eventSchedulerService.ts',
    'ae78567b49e991894e8e31b36e7d4c32f03f5f728081142b6d9266e6480325bd'],
  service:['apps/api/src/services/worldEventService.ts',
    '6deeaf7bda9bf3432534243ebcad8691840002b090bd81f24f8be73ee4c24097'],
  cache:['apps/api/src/services/staticDataCacheService.ts',
    'a087cefed7b5a28bcf82f5f761b00c7b1f70ce00135b3efc66d2d7ccba7cf364'],
  pick:['apps/api/src/utils/pickWeighted.ts',
    'b2a0d9d4d9bbbe0f1872568e4d3e1604c9d7b37cd07e5a9daf29fac525bc4ae8'],
  format:['apps/web/src/lib/format.ts',
    '6291987a33daaf4bbd1aa35a647c29d4a15457f7211f45b09fab6d331dd89b20'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  families:['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  mobs:['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  resources:['packages/database/prisma/seed-data/resources.ts',
    'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36'],
};
// Only parts of these run, because the rest needs the whole game.
const parts = {
  seed:['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
  outcomes:['apps/api/src/services/explorationOutcomeService.ts',
    'c3b6981a5c0f1b0245e5dbeeb05e109861ab603cfbe18703d8a9354f549f1be8'],
  helpers:['apps/api/src/services/exploration/helpers.ts',
    '22163aa2ebaf978671360fe6a4e2bcebd160e57ee07bdc2c5e9bfa8fe316c68e'],
  start:['apps/api/src/services/exploration/startRouteService.ts',
    'c6436ee644589f0fc9eb6b5f37e984d08a2b13625bf05153af12187cf7200765'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify({files, parts})).digest('hex');

// The queries that these services make, and no others.
const database = stub(`
  export const state = {events:[], zones:[], links:[], resources:[], places:[], messages:[], next:0};
  function meets(value, rule) {
    if (rule === null || typeof rule !== 'object') return value === rule;
    return Object.entries(rule).every(([name, x]) => {
      switch (name) {
        case 'not': return value !== x;
        case 'in': return x.includes(value);
        case 'lte': return value !== null && value <= x;
        case 'gte': return value !== null && value >= x;
        default: throw Error('Unknown filter '+name);
      }
    });
  }
  function select(rows, {where = {}, orderBy = [], distinct = []}) {
    const kept = rows.filter(row => Object.entries(where).every(([key, rule]) => {
      if (!(key in row)) throw Error('Unknown column '+key);
      return meets(row[key], rule);
    }));
    for (const rule of [orderBy].flat().toReversed()) {
      const [[key, way]] = Object.entries(rule);
      kept.sort((a, b) => (a[key] < b[key] ? -1 : a[key] > b[key] ? 1 : 0) * (way === 'desc' ? -1 : 1));
    }
    return kept.filter((row, i) => distinct.every(key => kept.findIndex(r => r[key] === row[key]) === i));
  }
  const table = name => ({findMany:async (query = {}) => select(state[name], query)});
  export const prisma = {
    worldEvent:{
      ...table('events'),
      count:async query => select(state.events, query).length,
      findFirst:async query => select(state.events, query)[0] ?? null,
      async create({data}) {
        const row = {id:'event-'+(++state.next), targetMobId:null, targetFamily:null, targetResource:null,
          startedAt:new Date(), zone:state.zones.find(z => z.id === data.zoneId) ?? null, ...data};
        state.events.push(row);
        return row;
      },
      async updateMany({where, data}) {
        const rows = select(state.events, {where});
        for (const row of rows) Object.assign(row, data);
        return {count:rows.length};
      },
    },
    zone:table('zones'), zoneMobFamily:table('links'), resourceNode:table('resources'),
    player:{findMany:async query => select(state.places.map(zone =>
      ({currentZoneId:zone.id, currentZone:zone})), query)},
    // The scheduler never looks for a boss itself, because one is always out.
    bossEncounter:{count:async () => 1},
    $transaction:async work => work(prisma),
  };
`);
const local = stub(`
  import {state} from ${JSON.stringify(database)};
  export const logger = {info() {}, error({err}) { throw err; }};
  export const redis = {get:async () => null, set:async () => {}, sadd:async () => {}};
  export const emitSystemMessage = async (io, channel, id, text) => { state.messages.push([channel, text]); };
  export const checkAndResolveDueBossRounds = async () => {};
  const excluded = () => { throw Error('Unexpected dependency'); };
  export {excluded as createBossEncounter, excluded as broadcastDiscordNotification, excluded as sendPush,
    excluded as roundTimerRegistry};
`);
const aliases = {
  crypto:stub('let n = 0; export const randomUUID = () => "node-" + ++n;'), './ids':'ids',
  '@pocketrealm/shared':'shared', '@pocketrealm/shared/constants/worldEventTemplates':'templates',
  '@pocketrealm/database':database, '../logger':local, '../redis':local,
  './worldEventService':'service', './staticDataCacheService':'cache', '../utils/pickWeighted.js':'pick',
  './bossEncounterService':local, './systemMessageService':local, './discordNotificationService':local,
  './pushNotificationService':local, './roundTimerRegistry':local,
};

function section(text, start, end) {
  const i = text.indexOf(start), j = end ? text.indexOf(end, i+start.length) : text.length;
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}
function bind(text, deps, names) {
  return compileFunction('"use strict";\n'+stripTypeScriptTypes(text.replace(/^export /gm, ''))+
    '\nreturn {'+names+'}', Object.keys(deps))(...Object.values(deps));
}

// The numbers of resources, which roster.mjs compares with the original.
const items = new Map([...readFileSync(new URL('../roster/src/data.rt', import.meta.url), 'utf8')
  .matchAll(/^ +(\d+) => \("\w+\.\w+", "([^"]+)", "\w+", \d, (?:true|false)\),$/gm)].map(([, id, name]) => [name, Number(id)]));

const hour = 3_600_000;
const bits = number => String(new BigUint64Array(Float64Array.of(number).buffer)[0]);

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const text = {}, load = {};
  for (const [name, [path, sha256]] of Object.entries(parts)) {
    const bytes = execFileSync('git', ['-C', game, 'show', revision+':'+path]);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), sha256, path);
    text[name] = bytes.toString();
  }
  const source = pinned(game, files, aliases);
  for (const [name, url] of Object.entries(source.urls)) load[name] = await import(url);
  const {state, prisma} = await import(database);
  source.close();

  const {WORLD_EVENT_TEMPLATES:templates} = load.templates;
  const {service, scheduler} = load;
  const families = load.families.getAllMobFamilies();
  const {zones} = bind(section(text.seed, 'const explorationTiers =', 'const zonesWithFlavor'),
    {IDS:load.ids.IDS}, 'zones');
  state.zones = zones;
  state.links = load.families.getAllZoneMobFamilies().map(row =>
    ({...row, mobFamily:{...families.find(f => f.id === row.mobFamilyId), members:[]}}));
  state.resources = load.resources.getAllResourceNodes();
  const members = load.families.getAllMobFamilyMembers();
  const kin = load.mobs.getAllMobTemplates().filter(m => !m.isExpeditionMob).map(({id}) =>
    families.findIndex(f => f.id === members.find(m => m.mobTemplateId === id).mobFamilyId));
  const wild = zones.flatMap((z, i) => z.zoneType === 'wild' ? [i] : []);
  const near = wild.map(i => [i, {
    families:state.links.filter(l => l.zoneId === zones[i].id).map(l => families.findIndex(f => f.id === l.mobFamilyId)),
    items:state.resources.filter(r => r.zoneId === zones[i].id).map(r => items.get(r.resourceType)),
  }]);
  assert.deepEqual([templates.length, families.length, state.links.length, state.resources.length, kin.length],
    [68, 19, 27, 25, 107]);

  const {randomIntInclusive} = bind(section(text.helpers, 'export function randomIntInclusive',
    'export function getNodeSizeName'), {}, 'randomIntInclusive');
  const {processExplorationOutcomes} = bind(
    section(text.outcomes, 'export async function processExplorationOutcomes'), {
      WORLD_EVENT_TEMPLATES:templates, WORLD_EVENT_CONSTANTS:load.shared.WORLD_EVENT_CONSTANTS,
      prisma, randomIntInclusive, spawnWorldEvent:service.spawnWorldEvent,
      getIo() {}, emitSystemMessage:async () => {},
    }, 'processExplorationOutcomes');
  const {rate} = bind('function rate(zoneFamilies, spawnMods) {\n'+
    section(text.start, 'let spawnRateMultiplier = 1;', 'if (effectiveTrackingFamilyId)')+
    'return spawnRateMultiplier;\n}', {}, 'rate');

  // Every call sees this time and draws from this stream.
  const RealDate = Date;
  let now = 0, last = 0, word = 0, supplied = [], boss = null;
  class Clock extends RealDate {
    constructor(...args) { super(...(args.length ? args : [now])); }
    static now() { return now; }
  }
  async function run(work) {
    const {random} = Math;
    globalThis.Date = Clock;
    Math.random = () => {
      if (supplied.length) return supplied.shift();
      word = (Math.imul(word, 1664525)+1013904223) >>> 0;
      return word/2**32;
    };
    try { return await work(); } finally {
      globalThis.Date = RealDate;
      Math.random = random;
    }
  }

  // The number of a row's template and target, from its texts.
  function identify(row) {
    const family = families.findIndex(f => f.id === row.targetFamily);
    const name = row.targetResource ?? families[family]?.name;
    const found = templates.flatMap((t, i) => t.scope === (row.zoneId ? 'zone' : 'world')
      && (t.targeting === 'zone') === (name === undefined) && t.title.replace('{target}', name) === row.title
      && t.description.replaceAll('{target}', name) === row.description ? [i] : []);
    assert.equal(found.length, 1);
    const t = templates[found[0]];
    for (const key of ['type', 'effectType', 'effectValue']) assert.equal(row[key], t[key]);
    assert.equal(row.expiresAt-row.startedAt, (t.scope === 'zone' ? 6 : 4)*hour);
    return [found[0], family >= 0 ? family : row.targetResource ? items.get(row.targetResource) : 0];
  }
  const forget = () => { state.events = state.events.filter(e => e === boss || e.status === 'active'); };
  const ordinary = () => state.events.filter(e => e.status === 'active' && e.type !== 'boss');
  const world = () => [last, word, ordinary().length, ...ordinary().flatMap(row => {
    const [template, target] = identify(row);
    return [template, row.zoneId ? zones.findIndex(z => z.id === row.zoneId) : 0, target, +row.startedAt];
  })];
  const facts = () => [state.places.reduce((sum, z) => sum | 1 << (wild.find(i => zones[i] === z) ?? 31), 0) & 0x7fffffff,
    boss?.status === 'active' ? zones.findIndex(z => z.id === boss.zoneId) : 0, boss ? +boss.startedAt : 0];

  // One event of the service as its readers get it.
  const names = {family:id => families[id].name, resource:id => [...items].find(([, i]) => i === id)[0]};
  function data([template, target]) {
    const t = templates[template];
    const name = names[t.targeting]?.(target);
    return {...t, title:t.title.replace('{target}', name),
      targetFamily:t.targeting === 'family' ? families[target].id : null,
      targetResource:t.targeting === 'resource' ? name : null};
  }

  // What the event service makes of these events.
  function under(marks) {
    const all = marks.map(data);
    const local = all.filter(e => e.scope === 'zone'), wide = all.filter(e => e.scope === 'world');
    const spawns = service.computeSpawnRateModifiers(local, wide);
    const enemy = family => ({mobFamilyId:families[family].id}), resource = item => ({resourceType:names.resource(item)});
    return {
      rate:zone => rate(state.links.filter(l => l.zoneId === zones[zone].id), spawns),
      general:spawns.global, own:family => spawns.byFamily.get(families[family].id) ?? 1,
      enemy:family => service.computeZoneModifiers(local, wide, enemy(family)),
      node:item => service.computeZoneModifiers(local, wide, resource(item)).resourceYieldMultiplier,
      shown(family, item) {
        const shown = [enemy(family), resource(item)].map(subject =>
          all.map(e => service.filterEventModifiers([e], [], subject).length));
        assert.deepEqual([enemy(family), resource(item)].map(subject => service.filterEventModifiers(local, wide, subject).length),
          shown.map(flags => flags.reduce((a, b) => a+b, 0)));
        return shown.flat();
      },
    };
  }

  return {
    templates, wild, near, kin, names, facts, world, under,
    // Every life starts later than the one before, as the scheduler remembers
    // the time of its last run.
    async open(seed, places, time) {
      Object.assign(state, {events:[], places:places.map(i => zones[i])});
      [word, now, last, boss] = [seed, time, time, null];
      await run(() => scheduler.checkAndSpawnEvents(null));
    },
    move(places) { state.places = places.map(i => zones[i]); },
    // Bosses that a player meets do not ask whether the zone has room.
    async meet(zone) {
      boss = await run(() => prisma.worldEvent.create({data:{type:'boss', zoneId:zones[zone].id, title:'', description:'',
        effectType:'damage_up', effectValue:0, expiresAt:null, status:'active', createdBy:'player_discovery'}}));
    },
    beat() { boss.status = 'completed'; },
    async settle(until) {
      await run(async () => {
        while (last+60_000 <= until) {
          now = last += 60_000;
          await scheduler.checkAndSpawnEvents(null);
          // Nothing reads an ended event, which started hours ago.
          if (state.events.length > 9) forget();
        }
        now = until;
        await scheduler.checkAndSpawnEvents(null);
      });
      forget();
    },
    // Whether the find started an event. It stays if it is kept.
    async find(zone, code, first, keep) {
      const count = state.events.length;
      supplied = [first, (code+0.5)/10];
      const {events} = await run(() => processExplorationOutcomes({
        zone:zones[zone], zoneId:zones[zone].id, zoneFamilies:[], hpState:{}, undiscoveredNeighbors:[],
        combatPrep:{resources:{}, potionPool:[]},
      }, [{turnOccurred:1, type:'event_discovery'}]));
      assert.equal(supplied.length, 0);
      assert.equal(state.events.length, count+events.length);
      const after = events.length ? world() : null;
      if (after && !keep) state.events.pop();
      return after;
    },
    async hosts(zone) {
      const event = await run(() => service.spawnWorldEvent({type:'boss', zoneId:zones[zone].id, title:'', description:'',
        effectType:'damage_up', effectValue:0, durationHours:0}));
      if (event) state.events.pop();
      return +!!event;
    },
    async here(zone) {
      const rows = [...await service.getActiveEventsForZone(zones[zone].id), ...await service.getActiveWorldWideEvents()];
      return rows.filter(row => row.type !== 'boss').flatMap(({id}) => identify(state.events.find(e => e.id === id)));
    },
    effects(marks, zone, family, item) {
      const now = under(marks), mob = now.enemy(family);
      return [...[now.rate(zone), now.own(family), now.general, mob.mobHpMultiplier, mob.mobDamageMultiplier,
        now.node(item)].map(bits), ...now.shown(family, item)];
    },
    // Whether the event is over, then the hours and minutes on its card.
    async left(template, start, time) {
      now = time;
      const end = new RealDate(start+(templates[template].scope === 'zone' ? 6 : 4)*hour).toISOString();
      const card = await run(() => load.format.formatTimeRemaining(end));
      if (card === 'Expired') return [1, 0, 0];
      const [, hours = 0, minutes = 0] = card.match(/^(?:(\d+)h)? ?(?:(\d+)m)?$/);
      return [0, hours, minutes];
    },
  };
}
