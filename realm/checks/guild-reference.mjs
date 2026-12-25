// Node 24. Run the pinned guild services unchanged on a small in-memory
// database, with a supplied clock and supplied draws, and compare a native
// probe with their answers.
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {compileFunction} from 'node:vm';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {files as rankings, memory as sorted} from './rank-reference.mjs';

const service = name => 'apps/api/src/services/' + name + '.ts';
const files = {
  shared,
  ranks:rankings.service, keys:rankings.keys, meta:rankings.meta, pages:rankings.pages,
  guilds:[service('guildService'), '0cfdf0f9043573dc98032dc531e20e4c9e16d25e5494c1aa463d86e51d622b1b'],
  members:[service('guildMembershipService'), '3720f40597f974be3185740b23e9feb8d0af7fde79f4fc0facf98f56b3cabc4a'],
  tax:[service('guildTaxService'), '75b4b431c2d71cd8431ededa0bd0ce7e027c92ded454f71ec983a35330c59b21'],
  upgrades:[service('guildUpgradeService'), '4b1e7ab48ee68244288f69f062668c42011048c872a0c91a6629128594501e8f'],
  contracts:[service('guildContractService'), 'ae3a39cb20a59b18bafd300a9d0da46306f7fb6686fac008d9049999f93792ca'],
  projects:[service('guildProjectService'), '9d133aee25e2441a896c5edba5b44e74fea30629e49263e4945d1673d537016d'],
  paths:[service('guildSpecializationService'), 'a8c936ad5667ff7a70b3e4a5beaa6b6b85eadaec1fe94a29075cd1c20ae13490'],
  dates:['apps/api/src/utils/dateHelpers.ts', 'be81e1270f709b028340d34770df3ce2b0bbe8711e9a40e6a85c7327ea88bdfb'],
  random:['apps/api/src/utils/random.ts', '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  xp:[service('xpService'), '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
};
// Larger files of which only the named statements run.
const parts = {
  fight:[service('combatOrchestrationService'), '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
  travel:[service('zoneRoutesService'), '4c90675d010c408836f0ce16d66592079cfff798f5e05d0f5e48a2f751335369'],
  repair:['apps/api/src/routes/inventory.ts', '7221b53dbab155ea5fccf5a75401a388a8c788e6a0deb61cb4a8c3592c1d6833'],
  craft:[service('crafting/craftRouteService'), '47cfe749203abaa8ce4b6452e4aa60fea7da4384dd7c30c17eee71a39f6c05f5'],
  gather:[service('gatheringRouteService'), 'ae6d3b595659f734318fc3d4af3b4bb275a18afa32261fa58bab176c1e95383a'],
  shop:[service('questShopService'), 'dd2fc370bc65d8ab59e6eaea1adf6307bbba9f1d0c4c97bddbf3caaf10746363'],
  launch:[service('expeditionService'), '9836e954a29f25a3655c77dd288d07e99bd385e0262b903a27e3c501cd7f202b'],
  room:[service('expeditionTransitionService'), '450d432e045d4abb51ba9020f1543c70870be9054e2d0053db640fff12fd6ef7'],
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const source_sha256 = hash(JSON.stringify([files, parts]));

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
  [31, 'Unknown upgrade type'], [32, 'Invalid upgrade tier'], [33, 'Not in this guild'],
  [34, /^Guild level \d+ required for this tier$/], [35, 'Insufficient treasury funds'], [35, 'Insufficient guild treasury'],
  [36, 'An upgrade of this type is already active'], [41, 'Unknown project key'],
  [42, 'Guild already has an active project'], [43, 'This project has already been completed'],
  [44, 'Prerequisites not met'], [45, 'Project not found or not active'],
  [46, 'Guild turn bank can only fund the War Room'], [47, 'Project turn goal already met'],
  [48, 'Insufficient guild turn bank turns'], [49, /^Exceeds per-project (turn|material) contribution cap/],
  [50, 'This material is not needed for this project'], [51, /^\w+ materials already fully contributed$/],
  [52, /^(Amount|Quantity) must be a positive integer$/], [61, 'Invalid specialization path'],
  [62, 'Guild must be level 10 to select a specialization'],
  [63, 'Guild already has a specialization. Use respec to change.'],
  [64, 'Guild has no specialization to respec from'], [65, 'Cannot respec to same specialization'],
  [66, 'Insufficient treasury (need 500,000 turns)'], [71, 'Must be guild leader or officer'],
  [72, 'Invalid contract'],
];

export function refusal(error) {
  const found = refusals.find(([, text]) =>
    text instanceof RegExp ? text.test(error.message) : text === error.message);
  if (!found || !error.status) throw error;
  return found[0];
}

const defaults = {
  player:() => ({seasonId:null, isBot:false, characterXp:0n, activeTitle:null, account:{role:'player'}}),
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
  playerSkill:() => ({}),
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
      // Experience is a BigInt column, and the client accepts a number for it.
      if (value?.increment !== undefined) row[key] += typeof row[key] === 'bigint' ? BigInt(value.increment) : value.increment;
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

/// Statements of a pinned file, from one text up to the end of another, as a
/// function of the names that they use.
function excerpt(game, [path, digest], names, from, to, result) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path], {timeout:10000, maxBuffer:1 << 24});
  assert.equal(hash(bytes), digest, path);
  const source = bytes.toString(), start = source.indexOf(from), end = source.indexOf(to, start) + to.length;
  assert.ok(start >= 0 && end > start + to.length, path);
  const code = stripTypeScriptTypes(source.slice(start, end).replace(/^export /, ''));
  return compileFunction(code + '\nreturn ' + result + ';', names);
}

/// The original's statements that apply a bonus to a number.
function applied(game, constants) {
  const {CRAFTING_CONSTANTS} = constants;
  const fight = excerpt(game, parts.fight, [], 'export function applyGuildCombatModifiers(', '\n}', 'applyGuildCombatModifiers')();
  const travel = excerpt(game, parts.travel, ['guildMods', 'baseTravelCost'],
    'const guildReducedCost =', ': baseTravelCost;', 'guildReducedCost');
  const repair = excerpt(game, parts.repair, ['guildMods', 'baseCost'],
    'const turnCost = guildMods.repairCostReduction > 0', ': baseCost;', 'turnCost');
  const craft = excerpt(game, parts.craft, ['guildMods', 'shopCraftingCrit', 'equipStats', 'CRAFTING_CONSTANTS'],
    'const combinedCritBonus =', ': equipStats.luck;', 'effectiveLuck');
  const gather = excerpt(game, parts.gather, ['guildMods', 'shopGatheringYield', 'yieldMultiplier', 'championMultiplier'],
    'const combinedYieldBonus =', '* championMultiplier;', 'totalMultiplier');
  return {
    fight(stats, combatDamage, defenseBoost) { fight(stats, {combatDamage, defenseBoost}); return stats; },
    travel:(cost, travelCostReduction) => travel({travelCostReduction}, cost),
    repair:(cost, repairCostReduction) => repair({repairCostReduction}, cost),
    luck:(luck, craftingCrit, scroll) => craft({craftingCrit}, scroll, {luck}, CRAFTING_CONSTANTS),
    harvest:(gatheringYield, scroll, level, champion) => gather({gatheringYield}, scroll, level, champion),
  };
}

/// What an expedition does to its guild: the launch pays, a room and the end
/// bring experience.
function expedition(game, {EXPEDITION_CONSTANTS}, AppError, db) {
  const price = excerpt(game, parts.launch, ['EXPEDITION_CONSTANTS', 'AppError', 'guild', 'tier'],
    'const treasuryCost =', "'INSUFFICIENT_TREASURY');\n  }", 'treasuryCost');
  const pay = excerpt(game, parts.launch, ['tx', 'guildId', 'treasuryCost'],
    'tx.guild.update({\n      where: { id: guildId },\n      data: { treasuryTurns:', '});', 'null');
  const [room, end] = ['GUILD_XP_PER_ROOM', 'GUILD_XP_COMPLETION_BONUS'].map(name => excerpt(game, parts.room,
    ['prisma', 'expedition', 'EXPEDITION_CONSTANTS'], 'prisma.guild.update({\n    where: { id: expedition.guildId },\n' +
    '    data: { xp: { increment: EXPEDITION_CONSTANTS.' + name, '});', 'EXPEDITION_CONSTANTS.' + name));
  return {
    launch:(guild, tier) => pay(db, guild.id, price(EXPEDITION_CONSTANTS, AppError, guild, tier)),
    costs:EXPEDITION_CONSTANTS.TREASURY_COST_BY_TIER,
    lessons:[room, end].map(run => guildId => run(db, {guildId}, EXPEDITION_CONSTANTS)),
  };
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const constants = pathToFileURL(resolve(game, shared[0])).href;
  const achievements = stub(`export const calls = [], emitAchievementNotifications = () => {};
    export const checkAchievements = (player, {statKeys}) => { calls.push([player, statKeys]); return []; };`);
  const scrolls = stub('export const scroll = {value:0}, consumeBuffIfActive = () => scroll.value;');
  const cache = stub('export const redis = {};');
  const source = pinned(game, files, {
    '@pocketrealm/database':database,
    // guildService imports four names of types without saying so.
    '@pocketrealm/shared':stub(`export * from ${JSON.stringify(constants)};
      export const GuildData = 0, GuildMemberData = 0, GuildLogEntry = 0, GuildSearchResult = 0;`),
    // Efficiency and levels belong to the progression kernel.
    '@pocketrealm/game-engine':stub(`export const calculateCurrentTurns = 0, calculateTimeToCapMs = 0,
      calculateTurnProgress = 0, applyXpGain = (xp, level, used, gain) => ({xpAfterEfficiency:gain}),
      calculateCharacterXpGain = xp => xp, characterLevelFromXp = () => 1, levelFromXp = () => 1,
      shouldResetWindowCap = () => false;`),
    './buffService':scrolls,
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
    // The rankings, with a sorted set in memory.
    '../redis':cache, './leaderboardKeys':'keys', './leaderboardMeta':'meta', './paginatedFindMany':'pages',
    './crownService':stub('export const getCrownCountsForCategory = () => new Map();'),
    '@pocketrealm/shared/utils/titleDisplay':stub('export const resolveAchievementTitleDisplay = () => ({});'),
  });
  try {
    const names = ['guilds', 'members', 'tax', 'upgrades', 'contracts', 'projects', 'paths', 'xp', 'dates', 'random', 'ranks'];
    const [guilds, members, tax, upgrades, contracts, projects, paths, xp, dates, random, ranks] =
      await Promise.all(names.map(name => import(source.urls[name])));
    const {prisma} = await import(database);
    const db = memory();
    const empty = {findMany:() => []};
    Object.assign(prisma, db, {season:empty, pvpRating:empty, playerBestiary:empty, bossParticipant:empty});
    Object.assign((await import(cache)).redis, sorted(/^(P\d\d|guild-\d{8})$/));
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
    /// Feed Math.random with the words of the native generator.
    const chance = {seed:0, draws:0}, random01 = Math.random;
    Math.random = () => {
      chance.seed = Math.imul(chance.seed, 1664525) + 1013904223 >>> 0;
      chance.draws++;
      return chance.seed / 2 ** 32;
    };
    const values = await import(constants), {AppError} = await import(errors);
    const reroll = excerpt(game, parts.shop, ['AppError', 'GUILD_CONTRACT_DEFINITIONS', 'GUILD_CONTRACT_CONSTANTS',
      'getLevelBracket', 'randomIntInclusive'], 'async function applyContractReroll(', '\n}', 'applyContractReroll')(
      AppError, values.GUILD_CONTRACT_DEFINITIONS, values.GUILD_CONTRACT_CONSTANTS, dates.getLevelBracket,
      random.randomIntInclusive);
    return {db, clock, chance, outcome, guilds, members, tax, upgrades, contracts, projects, paths, xp, ranks, reroll,
      applied:applied(game, values), expedition:expedition(game, values, AppError, db), scroll:(await import(scrolls)).scroll, constants:values,
      achieved:(await import(achievements)).calls,
      close:() => { globalThis.Date = Real; Math.random = random01; }};
  } finally {
    source.close();
  }
}

export const product = (...lists) =>
  lists.reduce((all, list) => all.flatMap(row => list.map(x => [...row, x])), [[]]);

/// Requests to the probe with the answers of the original.
export function recorder() {
  const inputs = [], outputs = [], coverage = {};
  return {inputs, outputs, coverage, record(verb, fields, ...answer) {
    inputs.push([verb, ...fields.map(x => typeof x === 'boolean' ? Number(x) : x)].join('\t'));
    outputs.push(['OK', ...answer].join('\t'));
    coverage[verb] = (coverage[verb] ?? 0) + 1;
  }};
}

const encode = lines => Buffer.from(lines.join('\n') + '\n');

// Compare the unmodified bytes, including the final line end.
function compare(inputs, expected, actual) {
  if (expected.equals(actual)) return;
  const [want, got] = [expected, actual].map(bytes => bytes.toString().split('\n'));
  const line = want.findIndex((text, i) => text !== got[i]);
  throw Error('Probe mismatch at line ' + (line + 1) + ' [' + inputs[line] + '], expected ' + want[line] +
    ', received ' + got[line]);
}

// Each wrong answer names a rule that the comparison has to notice.
function controls({inputs, outputs}, expected, wrong) {
  compare(inputs, expected, encode(outputs));
  const listed = typeof wrong === 'function' ? wrong({inputs, outputs}) : wrong;
  const changed = listed.map(([name, line, answer]) => {
    const index = typeof line === 'number' ? line : inputs.indexOf(line);
    assert.ok(index >= 0 && outputs[index] !== answer, name);
    return [name, encode(outputs.with(index, answer))];
  });
  changed.push(['missingLine', encode(outputs.slice(0, -1))], ['extraLine', encode([...outputs, 'OK\t0'])]);
  return changed.map(([name, bytes]) => {
    assert.throws(() => compare(inputs, expected, bytes), /Probe mismatch at line/, name);
    return name;
  });
}

/// The command line of a comparison: PROBE | --reference-only, with [--game PATH].
export async function replay({corpus, wrong, frozen, observed, supplied}) {
  const {values, positionals} = parseArgs({allowPositionals:true, options:{
    game:{type:'string'}, 'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1)) {
    throw Error('Usage: node ' + process.argv[1] + ' PROBE|--reference-only [--game PATH]');
  }
  const f = await fixture(values.game), cases = recorder();
  const coverage = await corpus(f, cases.record) ?? cases.coverage;
  f.close();
  const requests = encode(cases.inputs), expected = encode(cases.outputs);
  const negativeControls = controls(cases, expected, wrong);
  const hashes = {source_sha256, input_sha256:hash(requests), output_sha256:hash(expected)};
  if (positionals.length) {
    // Both streams are frozen before the independent probe runs.
    assert.deepEqual([hashes.input_sha256, hashes.output_sha256], frozen);
    const result = spawnSync(positionals[0], [], {env:{}, input:requests, timeout:90000, maxBuffer:1 << 26});
    if (result.error) throw result.error;
    assert.equal(result.status, 0, 'Probe failed: ' + (result.signal ?? result.status));
    assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
    compare(cases.inputs, expected, result.stdout);
  }
  console.log(JSON.stringify({revision, compared:!!positionals.length, rows:cases.inputs.length,
    coverage, negativeControls, ...hashes, observed, supplied}));
}
