// Node 24. Run the pinned guild services unchanged on a small in-memory
// database, with a supplied clock and supplied draws.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

const service = name => 'apps/api/src/services/' + name + '.ts';
const files = {
  shared,
  guilds:[service('guildService'), '0cfdf0f9043573dc98032dc531e20e4c9e16d25e5494c1aa463d86e51d622b1b'],
  members:[service('guildMembershipService'), '3720f40597f974be3185740b23e9feb8d0af7fde79f4fc0facf98f56b3cabc4a'],
  tax:[service('guildTaxService'), '75b4b431c2d71cd8431ededa0bd0ce7e027c92ded454f71ec983a35330c59b21'],
  upgrades:[service('guildUpgradeService'), '4b1e7ab48ee68244288f69f062668c42011048c872a0c91a6629128594501e8f'],
  contracts:[service('guildContractService'), 'ae3a39cb20a59b18bafd300a9d0da46306f7fb6686fac008d9049999f93792ca'],
  projects:[service('guildProjectService'), '9d133aee25e2441a896c5edba5b44e74fea30629e49263e4945d1673d537016d'],
  paths:[service('guildSpecializationService'), 'a8c936ad5667ff7a70b3e4a5beaa6b6b85eadaec1fe94a29075cd1c20ae13490'],
  dates:['apps/api/src/utils/dateHelpers.ts', 'be81e1270f709b028340d34770df3ce2b0bbe8711e9a40e6a85c7327ea88bdfb'],
  random:['apps/api/src/utils/random.ts', '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');

// The original's texts, numbered as in the native specifications.
const refusals = [
  [1, 'Guild name must be 3-32 characters'], [2, 'Guild tag must be 2-4 characters'],
  [3, 'Description too long (max 200)'], [4, 'Character level 20 required to create a guild'],
  [4, 'Character level 10 required to join a guild'], [5, 'Already in a guild'],
  [6, 'Guild name or tag already taken'], [7, 'Insufficient turns'], [8, 'Guild not found'],
  [9, 'Guild is not open for recruitment'], [10, /^Character level \d+ required$/],
  [11, 'Guild is full'], [12, 'Guild does not accept join requests'],
  [13, 'Join request already pending'], [14, 'Not in a guild'], [15, 'Only the leader can do this'],
  [16, 'Only officers and leaders can do this'], [17, 'Request not found or already processed'],
  [18, 'Player is already in a guild'], [19, 'Leader must transfer leadership before leaving'],
  [20, 'Cannot kick yourself'], [21, 'Target is not in your guild'], [22, 'Cannot kick the leader'],
  [23, 'Officers cannot kick other officers'], [24, 'Can only promote members to officer'],
  [25, 'Can only demote officers to member'], [26, 'Not your guild'], [27, 'Tax rate must be 0-20%'],
];

export function refusal(error) {
  const found = refusals.find(([, text]) =>
    text instanceof RegExp ? text.test(error.message) : text === error.message);
  if (!found || !error.status) throw error;
  return found[0];
}

const defaults = {
  player:() => ({}),
  guild:now => ({seasonId:null, description:null, level:1, xp:0n, recruitmentMode:'request_to_join',
    minLevelRequirement:0, taxRate:5, specialization:null, renown:0, seasonalRenown:0, treasuryTurns:0,
    createdAt:now}),
  guildMember:now => ({role:'member', joinedAt:now, totalTurnsContributed:0, weeklyTurnsContributed:0,
    lastActiveAt:now}),
  guildJoinRequest:now => ({status:'pending', createdAt:now}),
  guildUpgrade:now => ({tier:1, activatedAt:now}),
  guildContract:() => ({currentValue:0, status:'active', rewardGuildXp:0, rewardTreasuryTurns:0, rewardRenown:0}),
  guildProject:now => ({turnsContributed:0, materialsProgress:{}, status:'active', startedAt:now, completedAt:null}),
  guildProjectContribution:() => ({turnsContributed:0, materialsContributed:{}}),
  guildLog:now => ({createdAt:now}),
  guildExpedition:() => ({}),
  itemTemplate:() => ({}),
};

function matches(row, where = {}) {
  return Object.entries(where).every(([key, test]) => {
    if (key === 'OR') return test.some(part => matches(row, part));
    if (!(key in row)) {
      assert.match(key, /^\w+_\w+$/); // A compound unique key.
      return matches(row, test);
    }
    if (test === null || typeof test !== 'object') return row[key] === test;
    const {mode, ...tests} = test, fold = text => mode ? text.toLowerCase() : text;
    return Object.entries(tests).every(([op, value]) => ({
      equals:() => fold(row[key]) === fold(value), contains:() => fold(row[key]).includes(fold(value)),
      in:() => value.includes(row[key]), gt:() => row[key] > value, gte:() => row[key] >= value,
      lt:() => row[key] < value,
    })[op]());
  });
}

const ordered = (rows, by) => {
  const keys = [by ?? []].flat().flatMap(Object.entries);
  return rows.toSorted((a, b) => {
    for (const [key, way] of keys) {
      if (a[key] < b[key]) return way === 'asc' ? -1 : 1;
      if (a[key] > b[key]) return way === 'asc' ? 1 : -1;
    }
    return 0; // Stable, so equal rows keep the order in which they were written.
  });
};

/// Only the operators and relations that these services use.
export function memory() {
  let data, serial;
  const reset = () => {
    data = Object.fromEntries(Object.keys(defaults).map(name => [name, []]));
    serial = 0;
  };
  reset();
  const one = (table, id) => data[table].find(row => row.id === id);
  const links = {
    guild:{
      _count:row => ({members:data.guildMember.filter(m => m.guildId === row.id).length}),
      members:(row, shape) => tables.guildMember.findMany({...shape, where:{guildId:row.id}}),
    },
    guildMember:{
      guild:(row, shape) => view('guild', one('guild', row.guildId), shape),
      player:row => ({...one('player', row.playerId)}),
    },
    guildJoinRequest:{player:row => ({...one('player', row.playerId)})},
    guildProject:{contributions:row => data.guildProjectContribution.filter(c => c.projectId === row.id)},
  };
  // Return every column. Only relations depend on the requested shape.
  function view(table, row, shape = {}) {
    const out = {...row};
    for (const [name, spec] of Object.entries(shape.include ?? shape.select ?? {})) {
      const link = links[table]?.[name];
      if (link) out[name] = link(row, spec === true ? {} : spec);
      else assert.ok(name in out, table + '.' + name);
    }
    return out;
  }
  function apply(row, change) {
    for (const [key, value] of Object.entries(change)) {
      assert.ok(key in row, key);
      if (value?.increment !== undefined) row[key] += value.increment;
      else if (value?.decrement !== undefined) row[key] -= value.decrement;
      else if (value !== undefined) row[key] = value;
    }
  }
  function table(name) {
    const find = where => data[name].filter(row => matches(row, where));
    const only = where => {
      const rows = find(where);
      assert.equal(rows.length, 1, name + ' ' + JSON.stringify(where));
      return rows[0];
    };
    const self = {
      findFirst:q => { const row = find(q.where)[0]; return row ? view(name, row, q) : null; },
      findUnique:q => self.findFirst(q),
      findMany:(q = {}) => ordered(find(q.where), q.orderBy)
        .slice(q.skip ?? 0, (q.skip ?? 0) + (q.take ?? Infinity)).map(row => view(name, row, q)),
      count:(q = {}) => find(q.where).length,
      create(q) {
        const {members, ...plain} = q.data;
        const row = {id:name + '-' + String(++serial).padStart(8, '0'), ...defaults[name](new Date()), ...plain};
        data[name].push(row);
        if (members) tables.guildMember.create({data:{guildId:row.id, ...members.create}});
        return view(name, row, q);
      },
      update(q) { const row = only(q.where); apply(row, q.data); return view(name, row, q); },
      updateMany(q) { const rows = find(q.where); for (const row of rows) apply(row, q.data); return {count:rows.length}; },
      upsert:q => find(q.where).length ? self.update({where:q.where, data:q.update}) : self.create({data:q.create}),
      delete(q) {
        const row = only(q.where);
        data[name] = data[name].filter(other => other !== row);
        // Every guild table cascades. Contributions follow their projects.
        if (name !== 'guild') return;
        const projects = data.guildProject.filter(p => p.guildId === row.id).map(p => p.id);
        data.guildProjectContribution = data.guildProjectContribution.filter(c => !projects.includes(c.projectId));
        for (const key of Object.keys(data)) data[key] = data[key].filter(other => other.guildId !== row.id);
      },
    };
    return self;
  }
  const tables = Object.fromEntries(Object.keys(defaults).map(name => [name, table(name)]));
  return {
    ...tables, $queryRaw:() => [],
    // The services never start one transaction while another is open.
    async $transaction(work) {
      const before = structuredClone(data);
      try { return await work(this); } catch (error) { data = before; throw error; }
    },
    reset, rows:name => data[name],
  };
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const constants = pathToFileURL(resolve(game, shared[0])).href;
  const achievements = stub(`export const calls = [], emitAchievementNotifications = () => {};
    export const checkAchievements = (player, {statKeys}) => { calls.push([player, statKeys]); return []; };`);
  const source = pinned(game, files, {
    '@pocketrealm/database':database,
    // guildService imports four names of types without saying so.
    '@pocketrealm/shared':stub(`export * from ${JSON.stringify(constants)};
      export const GuildData = 0, GuildMemberData = 0, GuildLogEntry = 0, GuildSearchResult = 0;`),
    '@pocketrealm/game-engine':stub('export const calculateCurrentTurns = 0, calculateTimeToCapMs = 0, calculateTurnProgress = 0;'),
    '../middleware/errorHandler':errors,
    '../logger':stub('export const logger = {info(){}, warn(x){throw Error(JSON.stringify(x))}, error({err}){throw err}};'),
    './turnBankService':stub(`import {AppError} from ${JSON.stringify(errors)};
      export const spendPlayerTurnsTx = (tx, id, amount) => {
        const row = tx.player.findUnique({where:{id}});
        if (row.turns < amount) throw new AppError(400, 'Insufficient turns', 'INSUFFICIENT_TURNS');
        tx.player.update({where:{id}, data:{turns:{decrement:amount}}});
        return {spent:amount};
      };`),
    './achievementService':achievements,
    './cacheService':stub('export const cachedQuery = (key, load) => load(), invalidateCache = () => {};'),
    './premiumEntitlement':stub('export const getHasActivePremiumEntitlement = () => false;'),
    './roundTimerRegistry':stub('export const roundTimerRegistry = {cancel(){}};'),
    './inventoryService':stub('export const consumeItemsByTemplateTx = () => ({partiallyConsumedIds:[], fullyConsumedIds:[]});'),
    './stateUpdateHelpers':stub(`export const buildInventoryStateUpdates = () => ({}), fetchItemDTOs = () => [],
      fetchInventoryMeta = () => ({inventoryUsedSlots:0}), fetchMaterialTotals = () => ({});`),
    '../utils/jsonColumnSchemas':stub('export const materialsProgressSchema = {catch:() => ({parse:value => value})};'),
    '../utils/dateHelpers':'dates', '../utils/random':'random',
    './guildService':'guilds', './guildUpgradeService':'upgrades',
  });
  try {
    const names = ['guilds', 'members', 'tax', 'upgrades', 'contracts', 'projects', 'paths'];
    const [guilds, members, tax, upgrades, contracts, projects, paths] =
      await Promise.all(names.map(name => import(source.urls[name])));
    const {prisma} = await import(database);
    const db = memory();
    Object.assign(prisma, db);
    const clock = {now:0};
    const Real = Date;
    globalThis.Date = class extends Real {
      constructor(...parts) { super(...(parts.length ? parts : [clock.now])); }
      static now() { return clock.now; }
    };
    /// Zero, or the number of the refusal.
    async function outcome(work) {
      try { await work(); return 0; } catch (error) { return refusal(error); }
    }
    return {db, clock, outcome, guilds, members, tax, upgrades, contracts, projects, paths,
      constants:await import(constants), achieved:(await import(achievements)).calls,
      close:() => { globalThis.Date = Real; }};
  } finally {
    source.close();
  }
}
