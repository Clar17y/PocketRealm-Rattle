// Node 24, offline. Run the original salvage routes, repair of everything worn and list of
// fights. Tables, turn bank, validation library, clock and draws are stand-ins.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as outfit} from './outfit-reference.mjs';
import {fixture as relics} from './relics-reference.mjs';

const files = {
  shared,
  player:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  costs:['packages/shared/src/utils/repairUtils.ts',
    'bc9241a66588b3be04e08100b9e0fb97d47a69602f91be19fa64cbcd1ec205d2'],
  math:['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  crit:['packages/game-engine/src/crafting/craftingCrit.ts',
    '2ca7e6693d2a3872963c4394725474ff90f82900770620874da6e72f601d2bd4'],
  rarity:['packages/game-engine/src/items/itemRarity.ts',
    '5868a40c3742ad9b9dfca248032c51a00823d570b7494dd8462555757ebeebb3'],
  recipes:['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
  route:['apps/api/src/routes/crafting/salvage.ts',
    'c86c4eb04bf7d86cf8a225733e69662039c1b3bd410107b2346e6adcf283476f'],
  helpers:['apps/api/src/services/crafting/helpers.ts',
    '5c97614082087491ea8d793b76fe4d3251c7e165d7142de89d7e35b1ab9726fc'],
  common:['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  repair:['apps/api/src/services/repairService.ts',
    'dd00afddf334c2bdb43bc7d6dfc2550410d219cdf55ebc135875e50c45cf19cf'],
  logs:['apps/api/src/routes/combat/logs.ts',
    '390f4556d4faac7e831cf578e592e353dd54f6ad09da33d1462e01a90d4c6069'],
};
const seeds = {
  zones:['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
  schema:['packages/database/prisma/schema.prisma',
    'aec080f26a3761471e8ba7dd9cc4d651c109236c935410bf7e59c33bda5345f5'],
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const source_sha256 = hash(JSON.stringify({...files, ...seeds}));
const me = 'player';

// The checks of zod that these files use. Symbolic names stand for the UUIDs of the seed.
const zod = stub(`
  const refuse = why => { throw Object.assign(Error(why),{code:'VALIDATION_ERROR'}); };
  function rule(parse) {
    const then = f => rule(value => { const v = parse(value); if (!f(v)) refuse('Invalid value'); return v; });
    const size = v => typeof v === 'number' ? v : v.length;
    return {
      parse, int:() => then(Number.isInteger), positive:() => then(v => v > 0), uuid:() => then(v => v.length > 0),
      min:n => then(v => size(v) >= n), max:n => then(v => size(v) <= n),
      trim:() => rule(value => parse(value).trim()),
      optional:() => rule(value => value === undefined ? undefined : parse(value)),
      default:other => rule(value => value === undefined ? other : parse(value)),
      safeParse(value) { try { return {success:true,data:parse(value)}; } catch (error) { return {success:false,error}; } },
    };
  }
  const typed = name => rule(value => typeof value === name ? value : refuse('Expected '+name));
  export const z = {
    string:() => typed('string'), number:() => typed('number'),
    coerce:{number:() => rule(value => Number.isFinite(Number(value)) && value !== undefined ? Number(value) : refuse('Expected number'))},
    enum:names => rule(value => names.includes(value) ? value : refuse('Unknown choice')),
    array:item => rule(value => Array.isArray(value) ? value.map(item.parse) : refuse('Expected array')),
    object:shape => rule(value => Object.fromEntries(Object.entries(shape).map(([k,r]) => [k,r.parse(value?.[k])]))),
  };
`);

const local = stub(`
  import {prisma} from ${JSON.stringify(database)};
  import {AppError} from ${JSON.stringify(errors)};
  export const routes = {}, counted = [], logged = [], limits = [];
  const add = method => (path,...f) => { routes[method+' '+path] = f.at(-1); };
  export const Router = () => ({use() {}, get:add('GET'), post:add('POST')});
  export const asyncHandler = f => f, requireActiveSeason = null;
  export const createEndpointLimiter = (...args) => { limits.push(args); };
  // A closed site and no guild expedition. Both belong to other parts of the game.
  export const checkActivityLockout = async () => {};
  export const getSkillLevel = async (id,skill) => prisma.level(id,skill);
  export function spendPlayerTurnsTx(tx,id,cost) {
    if (!Number.isInteger(cost) || cost <= 0) throw Error('Unexpected price '+cost);
    if (tx.bank.turns < cost) throw new AppError(400,'Not enough turns','INSUFFICIENT_TURNS');
    tx.bank.turns -= cost;
    return {spent:cost,currentTurns:tx.bank.turns};
  }
  export const spendWithTaxTx = async (tx,id,cost) =>
    ({turnSpend:cost <= 0 ? {spent:0} : spendPlayerTurnsTx(tx,id,cost),taxResult:null});
  export const taxInfoFromResult = () => null;
  export const incrementStats = async (id,stats) => { counted.push(stats); return []; };
  export const checkAchievements = async () => [], emitAchievementNotifications = async () => {};
  export const createActivityLog = async entry => { logged.push(entry); return {id:'log'}; };
  export const fetchItemDTOs = async ids => ids, fetchInventoryMeta = async () => ({inventoryUsedSlots:0});
  export const fetchMaterialTotals = async () => ({}), buildInventoryStateUpdates = updates => updates;
  export const addStackableItemTx = (tx,...args) => tx.stack(...args);
  const never = name => () => { throw Error('Unexpected '+name); };
  export const calculateFleeResult = never('flight'), getHpState = never('health'), setHp = never('health'),
    enterRecoveringState = never('recovery'), assertNotOverEncumbered = never('weight'), respawnToHomeTown = never('town'),
    enrichLootWithNames = never('loot'), mapTemplateCombatLog = never('log'), parseJsonRecord = never('record');
  export const lootDropWithNameSchema = {safeParse:never('drop')};
`);

function checked(game, [path, digest]) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path], {maxBuffer:1 << 26});
  assert.equal(hash(bytes), digest, path);
  return bytes.toString();
}

// Only the first zones of the seed name their facilities. The schema gives the others zero.
function facilities(game) {
  assert.match(checked(game, seeds.schema), /maxCraftingLevel\s+Int\?\s+@default\(0\)/);
  const source = checked(game, seeds.zones);
  const rows = [...source.matchAll(/^    \{ id: IDS\.zones\.\w+, name: '([^']+)'.*\},$/gm)];
  assert.equal(rows.length, 11);
  return rows.map(([row, name]) => {
    const level = row.match(/maxCraftingLevel: (\d+|null)/)?.[1] ?? '0';
    return {id:name, name, maxCraftingLevel:level === 'null' ? null : Number(level)};
  });
}

// PostgreSQL's reading of each condition in the list route. Any other text fails.
const field = (row, name) => row.result[name] == null ? null : String(row.result[name]);
const conditions = {
  '"player_id" = ?':(row, value) => row.playerId === value,
  '"activity_type" = \'combat\'':row => row.activityType === 'combat',
  'COALESCE(("result"->>\'source\'), \'\') <> \'encounter_site_fight\'':row => field(row, 'source') !== 'encounter_site_fight',
  '("result"->>\'outcome\') IN (\'victory\', \'cleared\', \'site_cleared\')':row =>
    ['victory','cleared','site_cleared'].includes(field(row, 'outcome')),
  '("result"->>\'outcome\') IN (\'defeat\', \'defeated\')':row => ['defeat','defeated'].includes(field(row, 'outcome')),
};
for (const name of ['outcome','source','zoneId','mobTemplateId'])
  conditions[`("result"->>'${name}') = ?`] = (row, value) => field(row, name) === value;
for (const name of ['zoneId','zoneName','mobTemplateId','mobName'])
  conditions[`("result"->>'${name}') IS NOT NULL`] = row => field(row, name) !== null;

const xp = row => Number(row.result.rewards?.xp || 0);
const newest = (a, b) => b.createdAt - a.createdAt;
const orders = {
  '"created_at" DESC':newest,
  'COALESCE(NULLIF("result"->\'rewards\'->>\'xp\', \'\')::int, 0) DESC, "created_at" DESC':(a, b) => xp(b) - xp(a) || newest(a, b),
};

function flatten(query) {
  const values = [];
  const write = part => {
    if (part?.parts) return part.parts.map(write).join(part.separator);
    if (!part?.strings) { values.push(part); return '?'; }
    return part.strings.map((text, i) => text + (i < part.values.length ? write(part.values[i]) : '')).join('');
  };
  const text = write(query).replace(/\s+/g, ' ').trim();
  return {text, values};
}

function select(rows, query) {
  const {text, values} = flatten(query);
  const [, columns, where, order, limits] = text.match(
    /^SELECT (.+) FROM "activity_logs" WHERE (.+?)(?: ORDER BY (.+?))?( LIMIT \? OFFSET \?)?$/);
  let found = rows;
  for (const condition of where.split(' AND ')) {
    const test = conditions[condition];
    assert.ok(test, 'Unknown condition ' + condition);
    const value = condition.includes('?') ? values.shift() : undefined;
    found = found.filter(row => test(row, value));
  }
  if (columns === 'COUNT(*)::bigint AS "total"') return [{total:BigInt(found.length)}];
  const names = columns.match(/^DISTINCT \("result"->>'(\w+)'\) AS "id", \("result"->>'(\w+)'\) AS "name"$/);
  if (names) {
    assert.equal(order, '"name" ASC');
    const pairs = new Map(found.map(row => [field(row, names[1]), field(row, names[2])]));
    return [...pairs].map(([id, name]) => ({id, name})).sort((a, b) => a.name < b.name ? -1 : 1);
  }
  assert.ok(columns.startsWith('"id", "created_at" AS "createdAt",') && orders[order] && limits, text);
  const [count, offset] = values.splice(0);
  return found.toSorted(orders[order]).slice(offset, offset + count).map(row => {
    const r = row.result, rounds = Math.max(0, ...(r.log ?? []).map(entry => entry.round ?? 0));
    return {id:row.id, createdAt:row.createdAt, zoneId:r.zoneId ?? null, zoneName:r.zoneName ?? null,
      mobTemplateId:r.mobTemplateId ?? null, mobName:r.mobName ?? null, mobDisplayName:r.mobDisplayName ?? r.mobName ?? null,
      outcome:r.outcome ?? null, source:r.source || (r.encounterSiteId ? 'encounter_site' : 'zone_combat'),
      xpGained:xp(row), roundCount:Number(r.roundsResolved ?? rounds), fightCount:Number(r.fightCount ?? 1),
      encounterSiteId:r.encounterSiteId ?? null, mobFamilyName:r.mobFamilyName ?? null, siteName:r.siteName ?? null,
      siteRoom:r.room ?? null, siteTotalRooms:r.totalRooms ?? null, siteMode:r.mode ?? null};
  });
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const {templates, rarities} = await outfit(game);
  const {byId} = await relics(game);
  const href = key => JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href);
  const bundle = (...keys) => stub(keys.map(key => 'export * from ' + href(key) + ';').join(''));
  const aliases = {
    '@pocketrealm/database':database, zod, express:local,
    '@pocketrealm/shared':bundle('shared', 'player', 'costs'), '../constants/gameConstants':'shared',
    '@pocketrealm/game-engine':stub(`export * from ${href('rarity')}; export {calculateFleeResult} from ${JSON.stringify(local)};`),
    '../utils/math':'math', '../crafting/craftingCrit':'crit',
    '../../services/crafting/helpers':'helpers', '../../utils/routeHelpers.js':'common',
  };
  for (const name of ['../../middleware/errorHandler', '../middleware/errorHandler', '../middleware/errorHandler.js'])
    aliases[name] = errors;
  for (const name of ['../../services/activityLogService', '../../utils/asyncHandler', '../../services/guildTaxService',
    '../../services/inventoryService', '../../services/stateUpdateHelpers', '../../services/expeditionLockoutService',
    '../../middleware/rateLimiter', '../../middleware/seasonGuard', '../../services/combatStatsService.js',
    '../services/hpService.js', '../services/inventoryService.js', '../services/statsService.js',
    '../services/achievementService.js', '../services/zoneDiscoveryService.js', './turnBankService',
    '../../services/lootService', '../../services/combatLogMapper', '../../services/combat/helpers',
    '../../utils/jsonColumnSchemas']) aliases[name] = local;
  const {urls, close} = pinned(game, files, aliases);
  const {prisma, Prisma} = await import(database);
  const {routes, counted, logged, limits, Router} = await import(local);
  const {AppError} = await import(errors);
  const {ALL_EQUIPMENT_SLOTS} = await import(urls.player);
  const {getAllRecipes} = await import(urls.recipes);
  await import(urls.route);
  const {repairAllEquipped} = await import(urls.repair);
  (await import(urls.logs)).registerLogRoutes(Router());
  close();
  Prisma.join = (parts, separator) => ({parts, separator});
  assert.deepEqual(limits, [['crafting', 60_000, 20]]);
  const recipes = getAllRecipes(), byOutput = new Map(recipes.map(r => [r.resultTemplateId, r]));
  assert.equal(byOutput.size, recipes.length);
  const zones = facilities(game);

  // Answer a route on private tables. A failure restores them, as a transaction does.
  async function answer(path, body, client, query) {
    assert.deepEqual(Object.keys(prisma), []);
    Object.assign(prisma, client);
    try {
      let sent;
      await routes[path]({player:{playerId:me}, body, query}, {json:value => { sent = value; }});
      return sent;
    } catch (e) {
      if (!(e instanceof AppError) && e.code !== 'VALIDATION_ERROR') throw e;
      return {error:e.code};
    } finally {
      for (const key of Object.keys(prisma)) delete prisma[key];
    }
  }

  // An item has a template, a rarity, an owner, a number of units and its place.
  function world({zone, items, worn = [], levels = {}, learned = [], turns = 1_000_000}) {
    let state = {items:items.map(i => ({ownerId:me, quantity:1, rarity:'common', inStash:false, isSoulbound:false, ...i,
      template:byId.get(i.templateId)})), bank:{turns}};
    const matches = (row, where) => Object.entries(where).every(([key, value]) =>
      Array.isArray(value?.in) ? value.in.includes(row[key]) : row[key] === value);
    const equipped = worn.map(itemId => ({playerId:me, itemId}));
    const client = {
      level:(id, skill) => levels[skill] ?? 1,
      player:{findUnique:({where}) => where.id === me ? {currentZoneId:zones[zone].id} : null},
      zone:{findUnique:({where}) => zones.find(row => row.id === where.id) ?? null},
      item:{
        findUnique:({where}) => state.items.find(row => row.id === where.id) ?? null,
        findMany:({where}) => state.items.filter(row => matches(row, where)),
      },
      playerEquipment:{
        findFirst:({where}) => equipped.find(row => matches(row, where)) ?? null,
        findMany:({where}) => equipped.filter(row => matches(row, where)),
      },
      craftingRecipe:{
        findFirst:({where}) => byOutput.get(where.resultTemplateId) ?? null,
        findMany:({where}) => where.resultTemplateId.in.map(id => byOutput.get(id)).filter(Boolean),
      },
      playerRecipe:{findUnique:({where:{playerId_recipeId:{playerId, recipeId}}}) =>
        playerId === me && learned.includes(recipes.find(r => r.id === recipeId).resultTemplateId) ? {recipeId} : null},
      itemTemplate:{findMany:({where}) => where.id.in.map(id => byId.get(id)).filter(Boolean)},
      async $transaction(run) {
        const next = structuredClone(state);
        const result = await run({bank:next.bank,
          item:{deleteMany({where}) {
            const kept = next.items.filter(row => !matches(row, where)), count = next.items.length - kept.length;
            next.items = kept;
            return {count};
          }},
          stack(playerId, templateId, quantity, inStash) {
            assert.ok(Number.isInteger(quantity) && quantity > 0);
            const old = next.items.find(row => matches(row, {ownerId:playerId, templateId, inStash}));
            if (old) old.quantity += quantity;
            else next.items.push({id:'new ' + templateId + inStash, ownerId:playerId, templateId, quantity, inStash});
            return {itemId:old?.id ?? templateId, created:!old};
          },
        });
        state = next;
        return result;
      },
    };
    return {client, state:() => state};
  }

  // Turns, salvaged items and materials. Check the tables, the count and the log against the answer.
  async function salvage(input, ids, many) {
    const {client, state} = world(input), before = structuredClone(state());
    counted.length = logged.length = 0;
    const sent = await answer('POST ' + (many ? '/batch' : '/'), many ? {itemIds:ids} : {itemId:ids[0]}, client);
    const after = state();
    if (sent.error) {
      assert.deepEqual(after, before);
      assert.equal(counted.length + logged.length, 0);
      return sent;
    }
    const taken = many ? sent.salvaged.map(s => s.itemId) : [sent.salvage.salvagedItemId];
    const materials = (many ? sent.returnedMaterials : sent.salvage.returnedMaterials)
      .map(({templateId, quantity}) => ({templateId, quantity, stashed:0}));
    assert.equal(before.bank.turns - after.bank.turns, sent.turns.spent);
    assert.deepEqual(counted, [{totalSalvages:taken.length}]);
    assert.deepEqual([logged.length, logged[0].turnsSpent], [1, sent.turns.spent]);
    assert.deepEqual(before.items.filter(i => !after.items.some(j => j.id === i.id)).map(i => i.id).sort(), taken.toSorted());
    const amount = (tables, templateId, inStash) => tables.items.reduce((sum, i) =>
      sum + (i.ownerId === me && i.templateId === templateId && i.inStash === inStash ? i.quantity : 0), 0);
    for (const m of materials) {
      const [carried, stashed] = [false, true].map(place => amount(after, m.templateId, place) - amount(before, m.templateId, place));
      assert.equal(carried + stashed, m.quantity);
      m.stashed = stashed;
    }
    return {turns:sent.turns.spent, taken, materials};
  }

  // Worn pieces in the order in which the original creates the places. A draw belongs to one repair.
  async function repair(worn, turns, random) {
    const items = new Map(worn.map(({kind, rarity, current, maximum}, i) => [String(i), {id:String(i), ownerId:me,
      template:templates[kind-1], rarity:rarities[rarity-1], currentDurability:current / 100, maxDurability:maximum}]));
    const places = [...items.values()].map(item => ({slot:item.template.slot, itemId:item.id, item}));
    assert.deepEqual(places.map(p => p.slot), ALL_EQUIPMENT_SLOTS.filter(slot => places.some(p => p.slot === slot)));
    const bank = {turns};
    const tx = {bank,
      playerEquipment:{
        findMany({where}) {
          assert.deepEqual(where, {playerId:me, itemId:{not:null}});
          return places.filter(p => p.itemId !== null).map(p => ({...p, item:{...p.item}}));
        },
        updateMany({where, data}) { for (const p of places) if (p.itemId === where.itemId) Object.assign(p, data); },
      },
      item:{
        delete({where}) { assert.ok(items.delete(where.id)); },
        updateMany({where, data}) {
          const item = items.get(where.id);
          for (const key of Object.keys(where)) assert.equal(item[key], where[key], key);
          Object.assign(item, data);
          return {count:1};
        },
      },
    };
    let result;
    try {
      result = await repairAllEquipped(tx, me, random);
    } catch (e) {
      if (!(e instanceof AppError)) throw e;
      return {error:e.code};
    }
    assert.equal(turns - bank.turns, result.totalTurnCost);
    const rows = worn.map((_, i) => {
      const done = result.items.find(r => r.itemId === String(i)), item = items.get(String(i));
      assert.equal(places[i].itemId === null, !item);
      if (done) assert.deepEqual([done.destroyed, done.maxDurability, done.currentDurability],
        [!item, item?.maxDurability ?? 0, item?.currentDurability ?? 0]);
      return {turns:done?.turnCost ?? 0, maximum:item?.maxDurability ?? 0};
    });
    return {repaired:result.repaired, turns:result.totalTurnCost, rows};
  }

  // Rows as the four services write them, the newest first.
  async function list(rows, query) {
    const stored = rows.map(row => ({playerId:me, activityType:'combat', ...row}));
    const sent = await answer('GET /logs', undefined, {$queryRaw:async query => select(stored, query)}, query);
    return sent;
  }

  return {templates, rarities, byId, byOutput, recipes, zones, slots:ALL_EQUIPMENT_SLOTS, salvage, repair, list};
}
