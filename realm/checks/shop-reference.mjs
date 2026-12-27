// Node 24, offline. Run the original token shop with every effect, the uses of
// its scrolls, experience grants and the travel that follows. One player lives
// in tables in memory, with a supplied clock and supplied random words.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {compileFunction} from 'node:vm';
import {errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {mobs, rows as roads, zones} from './land-reference.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const files = {
  shared,
  prefixes:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  players:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  xp:['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  shop:['apps/api/src/services/questShopService.ts',
    'dd2fc370bc65d8ab59e6eaea1adf6307bbba9f1d0c4c97bddbf3caaf10746363'],
  buffs:['apps/api/src/services/buffService.ts',
    '8d66a9e5ce24e4fee942f06a1a4a96cc770eebc857380529902ab42c4194018e'],
  grant:['apps/api/src/services/xpService.ts',
    '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
  dates:['apps/api/src/utils/dateHelpers.ts',
    'be81e1270f709b028340d34770df3ce2b0bbe8711e9a40e6a85c7327ea88bdfb'],
  random:['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  travel:['apps/api/src/services/zoneRoutesService.ts',
    '4c90675d010c408836f0ce16d66592079cfff798f5e05d0f5e48a2f751335369'],
  discovery:['apps/api/src/services/zoneDiscoveryService.ts',
    'c1fb75867414f667f08e8ef608358e07156895ffa1525d289e494d1f79d7cdb5'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  recipes:['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
};
// Only parts of these run, because the rest needs the whole game.
const parts = {
  seed:['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
  crafting:['apps/api/src/services/crafting/craftRouteService.ts',
    '47cfe749203abaa8ce4b6452e4aa60fea7da4384dd7c30c17eee71a39f6c05f5'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify({files, parts})).digest('hex');
const game = fileURLToPath(new URL('../../game/', import.meta.url));

// The queries that these services make, and no others.
const database = stub(`
  export const tables = {}, fixed = {};
  let serial = 0;
  const born = {
    shopItem:() => ({enabled:true}),
    playerShopPurchase:() => ({purchasedAt:new Date()}),
    playerBuff:({shopItemId}) => ({createdAt:new Date(), shopItem:fixed.shopItem.find(x => x.id === shopItemId)}),
  };
  function fits(row, query) {
    return Object.entries(query).every(([key, rule]) => {
      if (key.includes('_')) return fits(row, rule);
      if (!(key in row)) throw Error('Unknown column '+key);
      if (rule === null || typeof rule !== 'object') return row[key] === rule;
      if ('gte' in rule) return row[key] >= rule.gte;
      if ('in' in rule) return rule.in.includes(row[key]);
      return fits(row[key], rule);
    });
  }
  function write(row, data) {
    for (const [key, x] of Object.entries(data)) {
      if (x?.increment !== undefined) row[key] += x.increment;
      else if (x?.decrement !== undefined) row[key] -= x.decrement;
      else if (x !== undefined) row[key] = x;
    }
    return structuredClone(row);
  }
  function model(name) {
    const rows = tables[name] ?? fixed[name];
    if (!rows) throw Error('Unknown table '+name);
    const find = ({where = {}, orderBy} = {}) => {
      const found = rows.filter(row => fits(row, where));
      if (!orderBy) return found;
      const [[key, way]] = Object.entries(orderBy);
      return found.sort((a, b) => (a[key] < b[key] ? -1 : a[key] > b[key] ? 1 : 0) * (way === 'desc' ? -1 : 1));
    };
    const one = query => {
      const found = find(query);
      if (found.length > 1) throw Error('Not unique '+name);
      return found[0];
    };
    const known = query => {
      const row = one(query);
      if (!row) throw Error('Missing row '+name);
      return row;
    };
    const create = async ({data}) => {
      const row = {id:'row-'+(++serial), ...born[name]?.(data), ...data};
      rows.push(row);
      return structuredClone(row);
    };
    return {
      create, find,
      createMany:async ({data}) => { for (const row of data) await create({data:row}); },
      count:async query => find(query).length,
      findMany:async query => find(query).map(row => structuredClone(row)),
      findFirst:async query => structuredClone(find(query)[0] ?? null),
      findUnique:async query => structuredClone(one(query) ?? null),
      findUniqueOrThrow:async query => structuredClone(known(query)),
      update:async query => write(known(query), query.data),
      updateMany:async query => { find(query).forEach(row => write(row, query.data)); },
      upsert:async query => one(query) ? write(one(query), query.update) : create({data:query.create}),
      delete:async query => { rows.splice(rows.indexOf(known(query)), 1); },
    };
  }
  export const Prisma = {};
  export const prisma = new Proxy({
    $queryRaw:async () => [],
    async $transaction(work) {
      const before = structuredClone(tables);
      try { return await work(prisma); } catch (error) { Object.assign(tables, before); throw error; }
    },
  }, {get:(own, name) => own[name] ?? model(name)});
`);
const {fixed, prisma, tables} = await import(database);
const {AppError} = await import(errors);

const state = {overfull:false, away:false, turns:0, walked:0};
globalThis.shopState = state;
const local = stub(`
  import {AppError} from ${JSON.stringify(errors)};
  const state = globalThis.shopState, itself = x => x;
  const chain = () => z;
  export const z = {string:chain, uuid:chain, object:chain, optional:chain, parse:itself};
  export const ACHIEVEMENTS_BY_ID = new Map();
  export const routeJson = itself;
  export const assertNotOverEncumbered = async () => {
    if (state.overfull) throw new AppError(400, '', 'OVER_ENCUMBERED');
  };
  export const getPlayerGuildModifiers = async () => ({xpBoost:0, travelCostReduction:0});
  export const getHpState = async () => ({isRecovering:state.away, currentHp:state.away ? 0 : 1});
  export const spendWithTaxTx = async (tx, player, cost) => {
    if (cost > state.turns) throw new AppError(400, '', 'INSUFFICIENT_TURNS');
    return {turnSpend:{spent:cost}, taxResult:null};
  };
  // Nobody attacks, but the original decides over how many turns somebody could.
  export const simulateTravelAmbushes = turns => { state.walked = turns; return []; };
  const nothing = async () => null;
  export {nothing as invalidateZoneIdCache, nothing as emitAchievementNotifications, nothing as checkActivityLockout,
    nothing as trackProgress, nothing as trackAchievements, nothing as buildStateUpdatesLater};
  export const buildStateUpdates = async () => ({});
  export const mergeLootIntoStateUpdates = async () => {}, taxInfoFromResult = () => null;
  const excluded = () => { throw Error('Unexpected dependency'); };
  export {${`buildPlayerCombatStats applyMobPrefix rollMobPrefix rollNormalExplorationMobRole mobToTemplateCombatant
    filterAndWeightMobsByTier runTemplateCombat formatEncounterMobDisplayName refundPlayerTurns enterRecoveringState
    setHp storePendingLoot serializeXpGrant toMobTemplate calculateFleeWithGold buildPveCombatOptions
    preparePlayerForCombat buildPlayerTemplateCombatant applyGuildCombatModifiers processCombatVictoryRewards
    buildCombatLogResult pickWeighted degradeEquippedDurability resolveExplorationDurabilityMultiplier
    deductConsumedPotions setAllResources mapTemplateCombatLog calculateExplorationPercent getExplorationPercent
    getActiveEventsForZone getActiveWorldWideEvents filterEventModifiers getCachedZones getCachedZoneConnections
    getCachedMobTemplatesByZone buildTrackableMobFamiliesByZone buildProspectableResourceNodesByZone
    applyEncounterRoleModifiers withHeaders`.split(/\s+/).map(name => 'excluded as '+name).join(', ')}};
`);
const url = name => JSON.stringify(pathToFileURL(resolve(game, files[name][0])).href);
const aliases = {
  '@pocketrealm/database':database,
  '@pocketrealm/shared':stub(`export * from ${url('shared')}; export * from ${url('prefixes')}; export * from ${url('players')};
    export {formatEncounterMobDisplayName} from ${JSON.stringify(local)};
    export const SkillType = undefined, SkillXpResult = undefined, GUILD_CONTRACT_DEFINITIONS = [], GUILD_CONTRACT_CONSTANTS = {};`),
  '@pocketrealm/shared/constants/achievementDefinitions':local,
  '@pocketrealm/game-engine':stub(`export * from ${url('xp')}; export * from ${JSON.stringify(local)};`),
  '../middleware/errorHandler':errors, './buffService':'buffs', '../utils/dateHelpers':'dates', '../utils/random':'random',
  '../services/zoneDiscoveryService':'discovery', './ids':'ids', zod:local,
  crypto:stub('let n = 0; export const randomUUID = () => "seed-" + ++n;'),
};
for (const name of ['achievementService', 'inventoryService', 'zoneService', 'guildUpgradeService',
  'encounterSiteMobRoleService']) aliases['./'+name] = local;
for (const name of ['services/turnBankService', 'services/hpService', 'services/pendingLootService', 'utils/routeHelpers.js',
  'services/combatOrchestrationService', 'utils/pickWeighted.js', 'services/durabilityService', 'services/potionService',
  'services/resourceService', 'services/combatLogMapper', 'services/zoneExplorationService', 'services/inventoryService',
  'services/guildTaxService', 'services/stateUpdateHelpers', 'services/guildUpgradeService', 'services/worldEventService',
  'services/progressService', 'services/expeditionLockoutService', 'services/staticDataCacheService',
  'services/explorationTrackingService', 'services/resourceProspectingService', 'services/zoneService',
  'utils/routeServiceResponse']) aliases['../'+name] = local;
const source = pinned(game, files, aliases), load = {};
for (const name of ['shared', 'prefixes', 'xp', 'shop', 'buffs', 'grant', 'dates', 'travel', 'ids', 'recipes']) {
  load[name] = await import(source.urls[name]);
}
source.close();

const text = {};
for (const [name, [path, sha256]] of Object.entries({...parts, grant:files.grant})) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision+':'+path]);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), sha256, path);
  text[name] = bytes.toString();
}
function section(code, start, end) {
  const i = code.indexOf(start), j = code.indexOf(end, i+start.length);
  assert.ok(i >= 0 && j > i, start);
  return code.slice(i, j);
}
const bind = (code, deps, names) => compileFunction(stripTypeScriptTypes(code)+'\nreturn {'+names+'};',
  Object.keys(deps))(...Object.values(deps));

fixed.shopItem = [];
await bind(section(text.seed, 'async function seedShopItems()', '\n// ====='), {prisma, console:{log() {}}},
  'seedShopItems').seedShopItems();
export const items = fixed.shopItem;
/// What the shares of a guild and of a scroll make of one grant, in the original's own words.
export const {raised} = bind(`const raised = (rawXpGain, xpBoost, shopXpBoost) => {
  ${section(text.grant, 'const totalXpBoost =', '\n\n')}
  return boostedXpGain;
};`, {SKILL_CONSTANTS:load.shared.SKILL_CONSTANTS}, 'raised');
const prefixes = load.prefixes.getAllMobPrefixes().map(p => p.key);
// The order of the skills in our tables of recipes.
export const crafts = ['refining', 'alchemy', 'tanning', 'weaving', 'weaponsmithing', 'armorsmithing', 'leatherworking',
  'tailoring', 'jewelcrafting'];
const recipes = load.recipes.getAllRecipes();
export const lessons = recipes.filter(r => r.soulbound);
// Learned bits follow the equipment order of relics-reference, with the
// four Forest Edge rewards first. The draw still uses original recipe order.
const {adv, wep} = load.ids.IDS;
const forest = [adv.ratHideGloves, adv.spiderSilkBelt, adv.boarHideBoots, wep.boarTuskMace];
const equipment = [...new Set([...forest, ...lessons.map(r => r.resultTemplateId)])];
assert.equal(equipment.length, lessons.length);
Object.assign(fixed, {
  zone:zones, mobTemplate:mobs, zoneConnection:roads.map(road => ({...road, toZone:zones.find(z => z.id === road.toId)})),
  craftingRecipe:recipes.map(r => ({...r, resultTemplate:{name:r.resultTemplateId}})),
});
assert.deepEqual([items.length, prefixes.length, lessons.length, new Set(recipes.map(r => r.skillType)).size], [18, 10, 36, 9]);

const playerId = 'player', RealDate = Date, {random} = Math;
let now = 0, words = [];
class Clock extends RealDate {
  constructor(...args) { super(...(args.length ? args : [now])); }
  static now() { return now; }
}
// At this time, with exactly these random words. A refusal gives its code.
async function at(time, work, ...supplied) {
  now = time;
  words = [...supplied];
  globalThis.Date = Clock;
  Math.random = () => {
    assert.ok(words.length, 'unexpected random number');
    return words.shift()/2**32;
  };
  try {
    const result = await work();
    assert.equal(words.length, 0, 'unused random number');
    return result;
  } catch (error) {
    if (!(error instanceof AppError)) throw error;
    assert.equal(words.length, supplied.length, 'a refusal consumed a draw');
    return error.code;
  } finally {
    globalThis.Date = RealDate;
    Math.random = random;
  }
}

/// A player with this many tokens at home in the first town.
export function start(tokens = 0) {
  Object.assign(tables, {
    playerQuestState:[{playerId, questTokens:tokens}], playerShopPurchase:[], playerBuff:[], playerSkill:[],
    guildExpeditionMember:[], playerZoneDiscovery:[], playerBestiary:[], playerBestiaryPrefix:[], playerRecipe:[],
    skillPointAllocation:[], turnBank:[{playerId, currentTurns:0, lastRegenAt:new RealDate(0)}],
    player:[{id:playerId, isRecovering:false, currentHp:1, homeTownId:zones[0].id, currentZoneId:zones[0].id,
      lastTravelledFromZoneId:null, attributes:{}, attributePoints:0, characterXp:0n, characterLevel:1}],
  });
  Object.assign(state, {overfull:false, away:false, turns:0, walked:0});
}
export const wallet = () => tables.playerQuestState[0];
export const player = () => tables.player[0];
export const week = time => +load.dates.getWeekStart(new RealDate(time));

/// The balance and the effect after a purchase, or the code of its refusal.
export async function buy(id, time, target = {}, ...supplied) {
  const before = structuredClone(tables);
  const result = await at(time, () => load.shop.purchaseItem(playerId, items[id].id, target), ...supplied);
  if (typeof result === 'string') assert.deepEqual(tables, before);
  return result;
}
export const target = {zone:i => ({targetZoneId:zones[i]?.id ?? 'nowhere'}), mob:i => ({targetMobTemplateId:mobs[i]?.id ?? 'nobody'})};

/// Purchases, purchases of the week at this time and remaining uses.
export function stock(ids, time) {
  const all = ids.map(id => tables.playerShopPurchase.filter(p => p.shopItemId === items[id].id));
  return [all.map(list => list.length), all.map(list => list.filter(p => +p.purchasedAt >= week(time)).length),
    ids.map(id => tables.playerBuff.find(b => b.shopItemId === items[id].id)?.remainingUses ?? 0)];
}

/// One use of a scroll. The answer says whether it acted and what is left.
export async function use(id, time) {
  const {buffType} = items[id];
  const value = await at(time, () => prisma.$transaction(tx => load.buffs.consumeBuffIfActive(tx, playerId, buffType)));
  assert.ok(value === 0 || value === items[id].buffValue);
  return [Number(value > 0), tables.playerBuff.find(b => b.buffType === buffType)?.remainingUses ?? 0];
}

/// The active effects as the original lists them.
export const active = async time => (await at(time, () => load.buffs.getActiveBuffs(playerId)))
  .map(b => items.findIndex(item => item.buffType === b.buffType));

/// One grant of experience to a skill, whose row stays in the tables.
export async function grant(skillType, raw, time) {
  const row = () => tables.playerSkill.find(s => s.skillType === skillType);
  const r = await at(time, () => load.grant.grantSkillXp(playerId, skillType, raw, new Date()));
  assert.deepEqual([Number(row().xp), row().level], [r.newTotalXp, load.xp.levelFromXp(r.newTotalXp)]);
  return {plain:r.xpResult.xpAfterEfficiency, paid:r.boostedXpAfterEfficiency, character:r.characterXpGain,
    points:r.skillPointsGained, row:row()};
}
export function train(skillType, dailyXpGained, reset) {
  tables.playerSkill = [{playerId,skillType,dailyXpGained,lastXpResetAt:new RealDate(reset),xp:0n,level:1}];
}

export function buffs(stats, power, iron) {
  load.buffs.applyCombatBuffs(stats, {
    damageBoost:power ? items[8].buffValue : 0,
    defenceBoost:iron ? items[9].buffValue : 0,
  });
}

/// Defeats of one creature, without a variant and with each of the ten.
export function defeats(mob, counts) {
  const [base, ...rest] = counts, mobTemplateId = mobs[mob].id;
  // A variant without a row and one with zero defeats mean the same to us.
  tables.playerBestiary = base < 0 ? [] : [{playerId, mobTemplateId, kills:base}];
  tables.playerBestiaryPrefix = rest.flatMap((kills, i) => kills < 0 ? [] : [{playerId, mobTemplateId, prefix:prefixes[i], kills}]);
}
export const defeated = () => [tables.playerBestiary[0].kills,
  ...prefixes.map(key => tables.playerBestiaryPrefix.find(row => row.prefix === key).kills)];

/// What the player knows and can make. The bits follow the order of lessons.
export function education(learned, levels) {
  tables.playerRecipe = lessons.filter(r => learned >> BigInt(equipment.indexOf(r.resultTemplateId)) & 1n)
    .map(r => ({playerId, recipeId:r.id}));
  tables.playerSkill = crafts.map((skillType, i) => ({playerId, skillType, level:levels[i]}));
}
export const newest = () => lessons.findIndex(r => r.id === tables.playerRecipe.at(-1).recipeId);

/// Put the player there. `previous` is 11 for nowhere.
export function place(zone, previous, home, known) {
  Object.assign(player(), {currentZoneId:zones[zone].id, homeTownId:zones[home].id,
    lastTravelledFromZoneId:zones[previous]?.id ?? null});
  tables.playerZoneDiscovery = zones.filter((_, i) => known >> i & 1).map(z => ({playerId, zoneId:z.id}));
}
const index = id => id === null ? zones.length : zones.findIndex(z => z.id === id);
export const road = (from, to) => roads.some(r => r.fromId === zones[from].id && r.toId === zones[to]?.id);
export const position = () => [index(player().currentZoneId), index(player().lastTravelledFromZoneId),
  index(player().homeTownId), tables.playerZoneDiscovery.reduce((sum, row) => sum | 1 << index(row.zoneId), 0)];
export function condition(recovering, overfull, turns = 0) {
  Object.assign(player(), {isRecovering:!!recovering, currentHp:recovering ? 0 : 1});
  Object.assign(state, {away:!!recovering, overfull:!!overfull, turns, walked:0});
}

/// The next journey on foot: fare, free way back, dangerous turns, position.
export async function walk(to, time) {
  const r = await at(time, () => load.travel.travelToZone({player:{playerId}, body:{zoneId:zones[to]?.id}}));
  return typeof r === 'string' ? r : [r.travelCost, Number(r.breadcrumbReturn), state.walked, ...position()];
}

// The part before the transaction, which rolls the quality of each piece.
const {roll} = bind(`async function roll(recipe, skillLevel, quantity, shopCraftingCrit, luck, calculateCraftingCrit) {
    const playerId = '', prisma = {}, isItemType = () => true, getEquipmentStats = () => ({luck});
    const getPlayerGuildModifiers = () => ({craftingCrit:0}), getHasActivePremiumEntitlement = () => false;
    const rollBonusStatsForRarity = () => null;
    ${section(text.crafting, 'const needsDurability =', '// Single transaction:')}
  }`, load.shared, 'roll');
/// The luck that decides the quality of a crafted piece under this scroll.
export async function luck(own, id) {
  const seen = [];
  await roll({requiredLevel:1, resultTemplate:{itemType:'weapon', maxDurability:100, stackable:false}}, 1, 1,
    items[id].buffValue, own, ({luckStat}) => { seen.push(luckStat); return {rarity:'common', isCrit:false}; });
  assert.equal(seen.length, 1);
  return seen[0];
}
