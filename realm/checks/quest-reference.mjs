// Node 24. Only the archived service decides assignments, progress and awards.
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import {fileURLToPath} from 'node:url';
import {errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

assert.equal(revision, '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31');
const files = {
  shared,
  prefixes:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  service:['apps/api/src/services/questService.ts',
    '5baee9f5af71aaca4933ac9a8744ddd4632dcd72431d0200ba547c02abfac83e'],
  dates:['apps/api/src/utils/dateHelpers.ts',
    'be81e1270f709b028340d34770df3ce2b0bbe8711e9a40e6a85c7327ea88bdfb'],
  random:['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  upsert:['apps/api/src/utils/safeUpsert.ts',
    '15c7b06a1f0e562aaa326a326f2c054a97b17dd8723b1c5757a5dc85fe1bac96'],
};

async function load(game) {
  const aliases = {
    '../middleware/errorHandler':errors, '../utils/dateHelpers':'dates',
    '../utils/random':'random', '../utils/safeUpsert':'upsert',
  };
  const {GIT_NO_LAZY_FETCH, GIT_ALLOW_PROTOCOL} = process.env;
  let archive;
  try {
    process.env.GIT_NO_LAZY_FETCH = '1';
    process.env.GIT_ALLOW_PROTOCOL = 'none';
    archive = pinned(game, files, aliases);
  } finally {
    for (const [key, value] of Object.entries({GIT_NO_LAZY_FETCH, GIT_ALLOW_PROTOCOL})) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  }
  const {urls, close} = archive;
  // Lexical clock and RNG keep unrelated Node callers on real time. The key
  // map is built with every template before any per-call exclusions.
  const runtime = stub(`
    export * from ${JSON.stringify(urls.shared)};
    export * from ${JSON.stringify(urls.prefixes)};
    import {QUEST_TEMPLATE_DEFINITIONS as all} from ${JSON.stringify(urls.shared)};
    export let QUEST_TEMPLATE_DEFINITIONS = all, prisma;
    let context;
    export function bind(value) {
      context = value;
      prisma = value?.db;
      QUEST_TEMPLATE_DEFINITIONS = value?.pool ?? all;
    }
    export class Date extends globalThis.Date {
      static now() { return context.now; }
      constructor(...args) { super(...(args.length ? args : [context.now])); }
    }
    export const Math = Object.create(globalThis.Math);
    Math.random = () => context.draw();
  `);
  aliases['@pocketrealm/database'] = aliases['@pocketrealm/shared'] = runtime;
  // Keep the instrumented modules out of the ordinary pinned URL cache.
  // In particular, another fixture may already be using random.ts.
  const scoped = new Map([urls.service, urls.dates, urls.random].map(url => [url, url + '?quest-replay']));
  const original = new Map([...scoped].map(([url, local]) => [local, url]));
  const hooks = registerHooks({
    resolve(name, context, next) {
      const parentURL = original.get(context.parentURL) ?? context.parentURL;
      const result = next(name, {...context, parentURL});
      return scoped.has(result.url) ? {...result, url:scoped.get(result.url)} : result;
    },
    load(url, context, next) {
      if (!original.has(url)) return next(url, context);
      const loaded = next(original.get(url), context);
      return {...loaded, source:`import {Date, Math} from ${JSON.stringify(runtime)};\n` + loaded.source};
    },
  });
  try {
    const service = await import(urls.service);
    const {bind, getAllMobPrefixes} = await import(runtime);
    const {QUEST_TEMPLATE_DEFINITIONS:definitions} = await import(urls.shared);
    const {AppError} = await import(errors);
    return {service, dates:await import(urls.dates), definitions, bind, AppError,
      prefixes:getAllMobPrefixes().map(def => def.key)};
  } finally {
    hooks.deregister();
    close();
  }
}

const playerId = 'fixture';
function matches(row, where) {
  return Object.entries(where).every(([key, test]) => {
    const value = row[key];
    if (typeof test !== 'object') return value === test;
    if ('in' in test) return test.in.includes(value);
    if ('not' in test) return value !== test.not;
    if ('lt' in test) return value < test.lt;
    if ('gt' in test) return value > test.gt;
    if ('gte' in test) return value >= test.gte;
    assert.fail('Unexpected query on ' + key);
  });
}

function write(row, data) {
  for (const [key, value] of Object.entries(data)) {
    row[key] = value?.increment === undefined ? value : row[key] + value.increment;
  }
  return {...row};
}

// Keep historical rows so the service's own period and status predicates
// matter. An entire command, including any $transaction, runs on a copy.
function storage(s, now) {
  const [level, zones, prefixed] = s.access;
  const find = where => s.quests.filter(row => matches(row, where));
  let replacement;
  const db = {
    $transaction:fn => fn(db),
    player:{findUnique:() => ({characterLevel:level})},
    playerZoneDiscovery:{count:() => zones},
    playerBestiaryPrefix:{findFirst:() => prefixed ? {playerId} : null},
    playerQuestState:{
      upsert({create}) {
        // The upstream 2000-01-01 sentinel skips creation on day one
        // and the first weekend. Backdate only the virgin reset cursors.
        s.state ??= {...create, rerollsUsed:0, lastDailyReset:new Date(0), lastWeeklyReset:new Date(0)};
        return {...s.state};
      },
      findUnique:() => ({...s.state}),
      findUniqueOrThrow:() => ({...s.state}),
      update:({data}) => write(s.state, data),
      updateMany({where, data}) {
        if (!matches(s.state, where)) return {count:0};
        write(s.state, data);
        return {count:1};
      },
    },
    playerQuest:{
      findMany({where, orderBy}) {
        const rows = find(where);
        if (orderBy) rows.sort((a,b) => b.assignedAt - a.assignedAt);
        return rows.map(row => ({...row}));
      },
      count:({where}) => find(where).length,
      findFirst:({where}) => find(where)[0] ?? null,
      update:({where, data}) => write(find(where)[0], data),
      updateMany({where, data}) {
        const rows = find(where);
        for (const row of rows) write(row, data);
        return {count:rows.length};
      },
      delete({where}) {
        const [row] = find(where);
        replacement = row.slot;
        s.quests.splice(s.quests.indexOf(row), 1);
      },
      create({data}) {
        // Preserve service creation order for ties, and the deleted slot
        // on replacement, irrespective of the API's assignedAt sort.
        const slot = replacement ?? (data.cadence === 'weekly' ? 3 :
          s.quests.filter(q => q.cadence === 'daily' && +q.expiresAt === +data.expiresAt).length);
        const row = {...data, id:String(s.next++), slot, level, assignedAt:new Date(now),
          completedAt:null, claimedAt:null};
        s.quests.push(row);
        return {...row};
      },
    },
  };
  return db;
}

function project(s, definitions, prefixes, dates) {
  const {next, seed, started, updated, state} = s;
  const day = +state.lastDailyReset, week = +state.lastWeeklyReset;
  assert.equal(day, +dates.getDayStart(updated));
  assert.equal(week, +dates.getWeekStart(updated));
  const current = s.quests.filter(q => q.status !== 'expired' && q.expiresAt > updated)
    .sort((a,b) => a.slot - b.slot);
  assert.deepEqual(current.map(row => row.slot), [0,1,2,3]);
  const rows = current.map(q => {
    const kind = definitions.findIndex(d => d.key === q.questKey);
    const prefix = q.filterValue ? prefixes.indexOf(q.filterValue) + 1 : 0;
    assert.equal(prefix > 0, kind === 1);
    assert.equal(q.status, q.claimedAt ? 'claimed' : q.completedAt ? 'completed' : 'active');
    assert.equal(+q.expiresAt, +(q.slot === 3 ? dates.getWeekEnd(new Date(week)) : dates.getNextDayStart(updated)));
    return {id:+q.id, kind, level:q.level, target:q.targetValue, progress:q.currentValue,
      reward:q.rewardAmount, prefix, assigned:+q.assignedAt, completed:+q.completedAt, claimed:+q.claimedAt};
  });
  const rerolled = state.rerollsUsed ? s.rerolled : 0;
  const bonus = state.dailyBonusClaimed ? s.bonuses.at(-1).amount : 0;
  const bonus_at = bonus ? s.bonuses.at(-1).at : 0;
  const past = s.quests.reduce((n,q) => n + (q.claimedAt && q.expiresAt <= updated ? q.rewardAmount : 0), 0)
    + s.bonuses.reduce((n,b) => n + (b.at < day ? b.amount : 0), 0);
  const tokens = state.questTokens;
  assert.equal(tokens, rows.reduce((n,r) => n + (r.claimed ? r.reward : 0), past + bonus));
  return {next, seed, tokens, past, started, updated, day, week, rerolled, bonus, bonus_at, rows};
}

function encode({rows, ...header}) {
  return ['OK', ...Object.values(header), ...rows.flatMap(Object.values)].join('\t');
}

let busy = false;
// Await step('OPEN', seed, now, level, zones, prefixed, pvp, casino), then
// subsequent probe verbs with numeric arguments. Results are detached snapshots.
export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const {service, dates, definitions, bind, AppError, prefixes} = await load(game);
  let saved;

  async function run(s, now, draw, action) {
    assert.ok(!busy, 'Await the previous quest operation');
    const [,,,pvp,casino] = s.access;
    // Local adaptation only. Original level, discovery and encounter checks
    // still run inside getEligibleTemplates, in original definition order.
    const pool = definitions.filter(d => (pvp || d.category !== 'pvp') && (casino || d.category !== 'casino'));
    bind({db:storage(s, now), now, pool, draw});
    busy = true;
    try {
      return await action();
    } finally {
      bind(undefined);
      busy = false;
    }
  }

  const board = state => state && project(state, definitions, prefixes, dates);
  async function step(verb, ...args) {
    const seed = verb === 'OPEN' ? args.shift() : undefined;
    const now = args.shift();
    const s = verb === 'OPEN' ? {seed, next:1, started:now, quests:[], bonuses:[]} : structuredClone(saved);
    const draws = [];
    if (now < 946684800000 || now >= 4102444800000 || now < s.updated) {
      return {reply:'ERR\tCLOCK_RANGE', board:board(saved), draws};
    }
    if (verb === 'OPEN' || verb === 'REFRESH') s.access = args;
    else assert.equal(now, s.updated, 'Refresh before advancing time');
    s.updated = now;
    const draw = () => {
      s.seed = (Math.imul(s.seed, 1664525) + 1013904223) >>> 0;
      draws.push(s.seed);
      return s.seed / 2**32;
    };
    async function apply() {
      const [first, amount, prefix] = args;
      switch (verb) {
        case 'OPEN':
        case 'REFRESH': {
          const active = await service.getActiveQuests(playerId);
          assert.deepEqual(active.map(q => +q.id).sort(), board(s).rows.map(q => q.id).sort());
          break;
        }
        case 'PROGRESS':
          assert.ok(first <= 10 || first === 14);
          assert.ok(first === 1 ? prefix >= 1 && prefix <= 10 : prefix === 0);
          await service.incrementQuestProgress(playerId, definitions[first].progressType, amount,
            prefix ? {prefix:prefixes[prefix-1]} : undefined);
          break;
        case 'REROLL':
          assert.deepEqual(args.slice(0,5), s.access);
          await service.rerollQuest(playerId, String(args[5]));
          s.rerolled = now;
          break;
        case 'CLAIM':
          await service.claimQuestReward(playerId, String(first));
          break;
        case 'BONUS': {
          assert.equal(first, s.access[0]);
          const {tokensAwarded} = await service.claimDailyBonus(playerId);
          s.bonuses.push({at:now, amount:tokensAwarded});
          break;
        }
        default: assert.fail('Unknown verb ' + verb);
      }
    }
    try {
      await run(s, now, draw, apply);
      const result = board(s);
      saved = s;
      return {reply:encode(result), board:result, draws};
    } catch (error) {
      if (!(error instanceof AppError)) throw error;
      // NO_REROLLS is thrown *after* selection and reward draws. Discard
      // those along with every write, but expose the attempted draw trace.
      return {reply:'ERR\t' + error.code, board:board(saved), draws};
    }
  }

  // Service-only schedules on disposable forks. Neither bypass is available
  // through the protocol. A claim checks status but never checks expiresAt.
  async function claimBeforeReset(now, id) {
    const s = structuredClone(saved);
    assert.ok(s.quests.find(q => +q.id === id).expiresAt <= now);
    return run(s, now, assert.fail, () => service.claimQuestReward(playerId, String(id)));
  }
  async function concurrentProgress(signal, amounts) {
    const s = structuredClone(saved);
    await run(s, s.updated, assert.fail, () => Promise.all(amounts.map(amount =>
      service.incrementQuestProgress(playerId, definitions[signal].progressType, amount))));
    return board(s);
  }
  const signals = definitions.map(d => definitions.findIndex(other => other.progressType === d.progressType));
  return {definitions, signals, prefixes, dates, step, claimBeforeReset, concurrentProgress};
}
