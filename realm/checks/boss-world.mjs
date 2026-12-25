// Node 24. Reads one JSON scenario per line and prints one JSON result per line.
// The pinned original's own route, services, scheduler and round resolver work
// on rows in memory. The clock stands still, and each draw is one word of the
// native game's stream, in the original's order.
import assert from 'node:assert/strict';
import {join, resolve} from 'node:path';
import {createInterface} from 'node:readline';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as relics} from './relics-reference.mjs';
import {reference as tactics} from './tactics-reference.mjs';

const game = fileURLToPath(new URL('../../game/', import.meta.url));

// Where the native game differs from the original on purpose. Nothing below
// this block may differ.
const native = {
  // A spawn has no request behind it. Its stream starts from the stored word
  // and the clock.
  attempt: (seed, now) => (seed + now % 2 ** 32) % 2 ** 32,
  // Someone who fell elsewhere after signing up is still recovering when the
  // party is beaten. The original raises that health after an escape and keeps
  // the recovery. Here an escape costs them only gold.
  escaped: (before, after) => before.recovery && after.hp ? {...after, hp: before.hp, hp_at: before.hp_at} : after,
  // Healing above a lowered maximum removes health. The original adds both to
  // one total, the native file keeps them apart.
  healing: (totals, amount) => { totals[amount < 0 ? 'lost' : 'healed'] += Math.abs(amount); },
  // The original's whole-number columns have no room for the fractions that
  // stamina, mana and threat take between rounds. The rows here keep them, as
  // the native file does.
};

const files = {
  shared,
  player: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  moves: ['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  bosses: ['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  round: ['packages/game-engine/src/combat/bossRoundResolver.ts',
    '306b8d2e5de9c7e6b9d8a1d35bd5ef9dbf07abb67e824d307d810a88e8ce7962'],
  combat: ['packages/game-engine/src/combat/combatHelpers.ts',
    '8635830e897110f02d8affeb29e894fcd3c5c09f58c3fd947379d5b9a5e3798f'],
  threat: ['packages/game-engine/src/combat/threatSystem.ts',
    '19e02e441bf768a4e9e1b3c00373c468a4f03f254d1f73b363a4eac8218d9d3a'],
  action: ['packages/game-engine/src/combat/actionResolver.ts',
    '8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  condition: ['packages/game-engine/src/combat/conditionEvaluator.ts',
    'b0753b67850dc425ced9f581c23771eee95ccd0fca18a6934b69a35bfa94309b'],
  damage: ['packages/game-engine/src/combat/damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  contribution: ['packages/game-engine/src/combat/bossContribution.ts',
    'd048f90ec782cba53bd18d10202b8d4d51e56438be70289600e9b2cdb0fbe6d2'],
  math: ['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  flee: ['packages/game-engine/src/hp/fleeMechanics.ts',
    'a6e57a5c2747d895b7cbcf62bdb92e25d390935ed4023d8930ec0baf6a8bf312'],
  stamina: ['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana: ['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  turns: ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  xp: ['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  capacity: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
    '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  validate: ['apps/api/src/utils/validateEnum.ts',
    '9edecb0a8458ca33dcc911686ebc9878487128d4be1aa02a9220bf40f181ee10'],
  helpers: ['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  route: ['apps/api/src/routes/boss.ts',
    '5fe9b08766a36e1c99779b7dd88ed6c7431d32fb3866264548e19af3c579dba9'],
  registration: ['apps/api/src/services/bossEncounter/registration.ts',
    'b69dbe0b506235d5edff2693456319a0385b651a97e4d5877ec6b592aa08cad3'],
  encounter: ['apps/api/src/services/bossEncounter/shared.ts',
    'bc0c35a39fd3c7cb4240b1f7b35aec786f1ba0f61cf7febbe707dd81b8d7ffff'],
  resolution: ['apps/api/src/services/bossEncounter/resolution.ts',
    '088b2d6f43f112a066996082db55a53cb7f1aa398d90a3cfe45a4c6bd7d5c84a'],
  scheduler: ['apps/api/src/services/eventSchedulerService.ts',
    'ae78567b49e991894e8e31b36e7d4c32f03f5f728081142b6d9266e6480325bd'],
  statics: ['apps/api/src/services/staticDataCacheService.ts',
    'a087cefed7b5a28bcf82f5f761b00c7b1f70ce00135b3efc66d2d7ccba7cf364'],
  attributes: ['apps/api/src/services/attributesService.ts',
    '914b492c34371eda75287f5e537d554327a2301a792d3c40cb02166b079943e7'],
  skills: ['apps/api/src/services/combatStatsService.ts',
    '6fd5135d81a89880208cd4a683306d08e57f5e786dd371135f3d232cbbb881fd'],
  health: ['apps/api/src/services/hpService.ts',
    '0513b3f0226005bf61a483c06ff5e70466e30ef206dd6088a82b36415b158dba'],
  bank: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  premium: ['apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  grant: ['apps/api/src/services/xpService.ts',
    '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  loot: ['apps/api/src/services/lootService.ts',
    '2f275539177e3a125522a502e75afd1193dbcaa9d685c07564c26aec0c83f21f'],
  rewards: ['apps/api/src/services/bossLootService.ts',
    '2187e6ab6bc25dc9a533522671eec96f024c1c2f2146b8f6d4118e723d9c9d47'],
};

// Services with no part in a fight's result. Anything else must not be asked.
const outside = stub(`
  import {prisma} from ${JSON.stringify(database)};
  export const routes = {};
  export const Router = () => ({use() {}, get() {}, post(path, ...steps) { routes[path] = steps.at(-1); }});
  const chain = () => z;
  export const z = {object: () => ({parse: value => value}), number: chain, int: chain, min: chain, max: chain,
    default: chain, string: chain, uuid: chain, boolean: chain, optional: chain};
  z.coerce = z;
  export const randomUUID = () => 'lock', asyncHandler = step => step, getIo = () => null;
  export const redis = {set: async () => 'OK', eval: async () => 1, get: async () => null, ttl: async () => -1, sadd: async () => 1};
  export const logger = {info() {}, warn() {}, error({err}) { throw err; }};
  export const roundTimerRegistry = {schedule() {}, cancel() {}};
  export const parseBossEffects = v => v ?? [], parseBossRoundSummaries = v => v, parseBossRewardsByPlayer = v => v;
  export const getEquipmentStats = async id => prisma.kits.get(id).equipment;
  export const getActiveTemplate = async id => prisma.kits.get(id).template;
  export const getPlayerGuildModifiers = async () => ({xpBoost: 0});
  export const consumeBuffIfActive = async () => 0;
  export const cachedQuery = (_key, read) => read();
  export const trackProgress = async (...call) => prisma.note('progress', call);
  export const incrementStats = async (...call) => prisma.note('stats', call);
  export const spawnWorldEvent = data => prisma.worldEvent.create({data: {...data, startedAt: new Date()}});
  export const checkAchievements = async () => [], WORLD_EVENT_TEMPLATES = [], ACTIVE_AMBIENT_EVENT_WHERE = {};
  const quiet = async () => {};
  export {quiet as authenticate, quiet as requireActiveSeason, quiet as emitAchievementNotifications,
    quiet as broadcastBossDefeatActivity, quiet as emitSystemMessage, quiet as notifyPlayer, quiet as sendPush,
    quiet as broadcastDiscordNotification};
  const never = () => { throw Error('Unexpected dependency'); };
  export {never as addGuildXp, never as getResourceState, never as applyGuildTaxTx, never as getPlayerTaxRateTx,
    never as calculateInflatedCost, never as calculateEffectiveTurns, never as storePendingLoot,
    never as rollBonusStatsForRarity, never as rollDropRarity, never as respawnToHomeTown, never as expireStaleEvents,
    never as pickWeighted, never as getActiveBossEncounters, never as getBossEncounterStatus, never as getBossHistory};
`);

async function load() {
  // The fixtures load some of the same modules with other neighbours. Another
  // directory of the same repository gives the ones here their own addresses.
  const root = join(game, 'apps');
  const url = name => pathToFileURL(resolve(root, files[name][0])).href;
  const from = (...names) => names.map(name => `export * from ${JSON.stringify(url(name))};`).join('');
  const engine = stub(from('threat', 'damage', 'hp', 'flee', 'stamina', 'mana', 'turns', 'xp', 'contribution', 'capacity') + `
    import {resolveBossRound as original} from ${JSON.stringify(url('round'))};
    export {rollBonusStatsForRarity, rollDropRarity} from ${JSON.stringify(outside)};
    export const seen = {};
    export const resolveBossRound = input => {
      seen.before = input.boss.hp;
      return seen.result = original(input);
    };`);
  const aliases = {
    crypto: outside, express: outside, zod: outside,
    '@pocketrealm/database': database, '@pocketrealm/game-engine': engine,
    '@pocketrealm/shared': stub(from('shared', 'player') + `export const
      CombatantStats = 0, MobTemplate = 0, SkillType = 0, SkillXpResult = 0;`),
    '@pocketrealm/shared/constants/bossTemplateDefinitions': 'bosses',
    '@pocketrealm/shared/constants/combatActionDefinitions': 'moves',
    '@pocketrealm/shared/constants/worldEventTemplates': outside,
    './gameConstants': 'shared', '../utils/math': 'math',
    './combatHelpers': 'combat', './threatSystem': 'threat', './damageCalculator': 'damage',
    './actionResolver': 'action', './conditionEvaluator': 'condition',
    // Only names of effects. The fixtures have loaded it already.
    './templateCombatEngine': pathToFileURL(resolve(game, 'packages/game-engine/src/combat/templateCombatEngine.ts')).href,
    '../utils/random': 'random', '../../utils/validateEnum': 'validate', '../../utils/bossJsonSchemas': outside,
    '../utils/routeHelpers.js': 'helpers', '../../utils/routeHelpers.js': 'helpers',
    '../utils/asyncHandler': outside, '../utils/pickWeighted.js': outside,
    '../services/bossEncounterService': stub(from('registration', 'resolution') + `
      export {getActiveBossEncounters, getBossEncounterStatus, getBossHistory} from ${JSON.stringify(outside)};`),
    './shared': 'encounter',
  };
  aliases['./bossEncounterService'] = aliases['../services/bossEncounterService'];
  for (const name of ['../middleware/errorHandler', '../middleware/errorHandler.js', '../../middleware/errorHandler']) {
    aliases[name] = errors;
  }
  const services = {
    turnBankService: 'bank', bossLootService: 'rewards', attributesService: 'attributes', combatStatsService: 'skills',
    hpService: 'health', inventoryService: 'inventory', lootService: 'loot', xpService: 'grant',
    premiumEntitlement: 'premium', staticDataCacheService: 'statics',
  };
  for (const name of ['chatActivity', 'systemMessage', 'equipment', 'combatTemplate', 'playerNotifier', 'guild',
    'roundTimerRegistry', 'resource', 'guildTax', 'guildUpgrade', 'buff', 'cache', 'pendingLoot', 'achievement',
    'worldEvent', 'discordNotification', 'pushNotification', 'progress', 'stats', 'zoneDiscovery']) {
    services[name] = services[name + 'Service'] = outside;
  }
  for (const [name, source] of Object.entries(services)) {
    for (const place of ['./', '../', '../services/']) aliases[place + name] ??= aliases[place + name + '.js'] ??= source;
  }
  for (const name of ['logger', 'redis', 'socket', 'middleware/auth', 'middleware/seasonGuard']) {
    for (const place of ['../', '../../']) aliases[place + name] = outside;
  }
  const {urls, close} = pinned(root, files, aliases);
  const loaded = {};
  for (const name of ['shared', 'xp', 'route', 'registration', 'resolution', 'scheduler', 'encounter']) {
    loaded[name] = await import(urls[name]);
  }
  const {routes} = await import(outside), {seen} = await import(engine);
  close();
  return {...loaded, seen, signUp: routes['/:id/signup']};
}

// The first fixture gives every seeded row its lasting ID. The rest follow it.
const {byId, bound, gear} = await relics(game);
const {kit, actions} = await tactics(game);
const {mobs, zones, items, tables} = await import('./harvest-reference.mjs');
const land = await import('./land-reference.mjs');
const places = await import('./places-reference.mjs');
const families = await seeds();
const source = await load();
const {prisma} = await import(database);
const {AppError} = await import(errors);
const {WORLD_EVENT_CONSTANTS: RULES, SKILL_POINT_CONSTANTS: POINTS} = source.shared;

async function seeds() {
  const {urls, close} = pinned(game, {
    ids: ['packages/database/prisma/seed-data/ids.ts',
      'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
    families: ['packages/database/prisma/seed-data/families.ts',
      '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  }, {'./ids': 'ids'});
  const families = await import(urls.families);
  close();
  return families;
}

const SKILLS = ['melee', 'ranged', 'magic'];
const STATS = ['vitality', 'strength', 'dexterity', 'intelligence', 'luck', 'evasion'];
const CONDITIONS = [null, 'resource_below', 'resource_above', 'has_buff', 'has_debuff', 'no_buff', 'no_debuff',
  'any_debuff', 'any_magic_dot'];
const POOLS = ['hp', 'stamina', 'mana'];
const MINUTE = 60_000;
// The 88 ordinary stacks in the native order, then the two trophies.
const goods = [...items, ...['Alpha Wolf Fang', 'Spirit Essence'].map(name => {
  const found = [...byId.values()].filter(t => t.name === name);
  assert.equal(found.length, 1, name);
  return found[0];
})];
const goodsIndex = new Map(goods.map((t, i) => [t.id, i]));
// Real recipe IDs are random. Seed order stands in for them at equal levels.
const recipes = bound.map((r, i) => ({...r, id: `recipe-${100 + i}`}));
const recipeCode = new Map(recipes.map(r => [r.id, gear.indexOf(r.resultTemplateId) + 1]));
const members = families.getAllMobFamilyMembers();
const familyOf = mob => members.find(m => m.mobTemplateId === mob.id).mobFamilyId;
const bossRows = mobs.map(m => ({...m, familyMembers: [{mobFamily: {id: familyOf(m)}}]}));
const homes = families.getAllZoneMobFamilies().map(row => ({
  ...row, mobFamily: {members: members.filter(m => m.mobFamilyId === row.mobFamilyId)},
}));
assert.deepEqual([goodsIndex.size, recipes.length], [90, 36]);

const playerId = actor => 'P' + String(actor).padStart(2, '0');
const actorOf = id => Number(id.slice(1));

// Just enough of the database client for the calls these services make.
const isPlain = v => v !== null && typeof v === 'object' && Object.getPrototypeOf(v) === Object.prototype;
function matches(row, where = {}) {
  return Object.entries(where).every(([key, wanted]) => {
    const value = row[key];
    if (!isPlain(wanted)) return +value === +wanted || value === wanted;
    if ('in' in wanted) return wanted.in.includes(value);
    if ('lte' in wanted) return value !== null && value <= wanted.lte;
    if ('gte' in wanted) return value !== null && value >= wanted.gte;
    // A relation, or a unique key over several columns.
    return matches(key in row ? value : row, wanted);
  });
}
function write(row, data) {
  for (const [key, v] of Object.entries(data)) {
    if (v !== undefined) row[key] = v?.increment !== undefined ? row[key] + v.increment : v?.decrement !== undefined ? row[key] - v.decrement : v;
  }
}
function ordered(rows, orderBy = []) {
  const compare = (a, b) => a < b ? -1 : Number(a > b);
  return rows.toSorted((a, b) => orderBy.reduce((sign, rule) => {
    const [[key, way]] = Object.entries(rule);
    return sign || compare(a[key], b[key]) * (way === 'desc' ? -1 : 1);
  }, 0));
}
function table(rows, defaults = {}) {
  const find = async ({where, orderBy} = {}) => ordered(rows.filter(r => matches(r, where)), orderBy).map(r => ({...r}));
  const one = where => {
    const found = rows.filter(r => matches(r, where));
    assert.equal(found.length, 1, 'one row');
    return found[0];
  };
  return {
    rows, findMany: find,
    findUnique: async query => (await find(query))[0] ?? null,
    findFirst: async query => (await find(query))[0] ?? null,
    count: async query => (await find(query)).length,
    async create({data}) {
      const row = {id: `row-${rows.length + 1}`, ...defaults, ...data};
      rows.push(row);
      return {...row};
    },
    async update({where, data}) {
      const row = one(where);
      write(row, data);
      return {...row};
    },
    async updateMany({where, data}) {
      const found = rows.filter(r => matches(r, where));
      for (const row of found) write(row, data);
      return {count: found.length};
    },
  };
}

// One stream and one clock for everything the original does.
let word, now;
Math.random = () => (word = (Math.imul(word, 1664525) + 1013904223) >>> 0) / 2 ** 32;
const RealDate = Date;
const date = ms => new RealDate(ms);
globalThis.Date = class extends RealDate {
  constructor(...args) { super(...args.length ? args : [now]); }
  static now() { return now; }
};

function slot([normal, kind, resource, threshold, then, effect], sortOrder) {
  const row = {id: String(sortOrder), sortOrder, actionId: actions[normal].id};
  if (!kind) return row;
  const condition = {type: CONDITIONS[kind]};
  if (kind <= 2) Object.assign(condition, {resource: POOLS[resource], threshold});
  else if (kind <= 6) condition.effectName = effect;
  return {...row, condition, thenActionId: actions[then].id};
}

const kits = new Map();
async function dressed(m) {
  const key = JSON.stringify([m.worn, m.broken]);
  if (!kits.has(key)) kits.set(key, await kit(m.worn, m.broken));
  const {weapon, equipment} = kits.get(key);
  return {weapon, equipment, template: (m.rotation.length ? m.rotation : [[0, 0]]).map(slot)};
}

const health = (tier, count) => RULES.BOSS_HP_PER_PLAYER_BY_TIER[Math.max(0, Math.min(4, tier - 1))] * count;

// The rows of one shared fight. Each contributor's earlier rounds are given as
// totals. The first of them carries the sums, and as many as survived are alive.
function encounterRow(f) {
  const mob = mobs[f.mob], zone = zones[f.zone], {last} = f;
  const beaten = last && last.hp === 0 && last.alive > 0;
  const idle = !f.queue.length && (!last || last.alive === 0);
  return {
    id: 'fight', eventId: 'event', mobTemplateId: mob.id, baseHp: mob.bossBaseHp, roundNumber: f.round,
    maxHp: last ? health(zone.difficulty, last.alive + last.dead) : mob.bossBaseHp,
    currentHp: last ? last.hp : mob.bossBaseHp,
    nextRoundAt: beaten ? null : date(last ? last.at + RULES.BOSS_ROUND_INTERVAL_MINUTES * MINUTE
      : f.start + RULES.BOSS_INITIAL_WAIT_MINUTES * MINUTE),
    status: beaten ? 'defeated' : idle ? 'waiting' : 'in_progress',
    killedBy: null, bossEffects: [], roundSummaries: null, rewardsByPlayer: null,
    event: {zoneId: zone.id, title: '', startedAt: date(f.start), zone}, mobTemplate: mob,
  };
}
const TOTALS = ['rounds', 'survived', 'damage', 'healed', 'lost', 'absorbed', 'attacks', 'hits', 'crits'];
const LINE = {encounterId: 'fight', turnsCommitted: RULES.BOSS_SIGNUP_TURN_COST, totalDamage: 0, totalHealing: 0,
  attacks: 0, hits: 0, crits: 0, autoSignUp: false, currentHp: 1, currentStamina: 0, currentMana: 0, threat: 0,
  damageAbsorbed: 0, templateRound: 1, status: 'alive'};
function participantRows(f) {
  const rows = [];
  const add = data => rows.push({id: `line-${rows.length}`, ...LINE, ...data});
  for (const [actor, ...values] of f.sides) {
    const s = Object.fromEntries(TOTALS.map((name, i) => [name, values[i]]));
    for (let i = 0; i < s.rounds; i++) {
      add({playerId: playerId(actor), roundNumber: i + 1, status: i < s.survived ? 'alive' : 'knocked_out',
        ...i === 0 && {totalDamage: s.damage, totalHealing: s.healed - s.lost, damageAbsorbed: s.absorbed,
          attacks: s.attacks, hits: s.hits, crits: s.crits}});
    }
  }
  for (const [actor, auto, hp, turn, stamina, mana, half] of f.queue) {
    add({playerId: playerId(actor), roundNumber: f.round + 1, autoSignUp: Boolean(auto), currentHp: hp,
      currentStamina: stamina, currentMana: mana, threat: half / 2, templateRound: turn});
  }
  return rows;
}

async function open({fight, members = {}}) {
  const people = Object.entries(members).map(([actor, m]) => ({...m, id: playerId(actor)}));
  const worn = new Map();
  for (const m of people) worn.set(m.id, await dressed(m));
  const notes = [], rows = {
    kits: worn, notes, note: (...entry) => { notes.push(entry); },
    player: table(people.map(m => ({
      id: m.id, username: m.id, currentZoneId: zones[m.zone].id, gold: m.gold, currentHp: m.hp, lastHpRegenAt: date(m.hp_at),
      isRecovering: m.recovery > 0, recoveryCost: m.recovery || null, characterXp: BigInt(m.character_xp),
      characterLevel: source.xp.characterLevelFromXp(m.character_xp), attributePoints: m.points,
      attributes: Object.fromEntries(STATS.map((name, i) => [name, m.stats[i]])),
      account: {isPremium: false, premiumExpiresAt: null},
    }))),
    playerSkill: table(people.flatMap(m => m.skills.map(([xp, window, reset_at], i) => ({
      playerId: m.id, skillType: SKILLS[i], xp: BigInt(xp), level: source.xp.levelFromXp(xp), dailyXpGained: window,
      lastXpResetAt: date(reset_at),
    })))),
    turnBank: table(people.map(m => ({
      playerId: m.id, currentTurns: m.turns, regenProgress: m.carry, lastRegenAt: date(m.turn_at),
    }))),
    playerEquipment: table(people.filter(m => worn.get(m.id).weapon).map(m => ({
      playerId: m.id, slot: 'main_hand', item: {template: worn.get(m.id).weapon},
    }))),
    playerRecipe: table(people.flatMap(m => recipes.filter(r => Math.floor(m.recipes / 2 ** (recipeCode.get(r.id) - 1)) % 2)
      .map(r => ({playerId: m.id, recipeId: r.id})))),
    item: table(people.flatMap(m => Object.entries(m.stock).map(([i, quantity]) => ({
      id: `${m.id}/${i}`, ownerId: m.id, templateId: goods[i].id, quantity, inStash: false,
    }))), {inStash: false}),
    bossEncounter: table(fight ? [encounterRow(fight)] : []),
    bossParticipant: table(fight ? participantRows(fight) : [], LINE),
    worldEvent: table(fight ? [{id: 'event', zoneId: zones[fight.zone].id, status: 'active'}] : []),
    zone: table(zones), mobTemplate: table(bossRows), zoneMobFamily: table(homes), itemTemplate: table([...byId.values()]),
    dropTable: table(tables.flat()), craftingRecipe: table(recipes),
    guildMember: table([]), pushSubscription: table([]),
    $transaction: step => step(prisma),
    // The only raw statements lock a row or raise the rounds someone has seen.
    $queryRaw: async (parts, ...values) => {
      if (parts.join('').includes('INSERT INTO player_boss_rotations')) notes.push(['seen', values]);
      return [];
    },
  };
  Object.assign(prisma, rows);
}

// Everything about one character that a fight can change, as it was given.
function memberAfter(actor, before) {
  const id = playerId(actor), mine = rows => rows.filter(r => r.playerId === id || r.ownerId === id);
  const [player] = prisma.player.rows.filter(r => r.id === id), [bank] = mine(prisma.turnBank.rows);
  return {
    ...before, turns: bank.currentTurns, carry: bank.regenProgress, turn_at: +bank.lastRegenAt,
    hp: player.currentHp, hp_at: +player.lastHpRegenAt, recovery: player.recoveryCost ?? 0, gold: player.gold,
    character_xp: Number(player.characterXp), points: player.attributePoints,
    skills: mine(prisma.playerSkill.rows).map((s, i) => {
      const [xp,,, points] = before.skills[i], level = source.xp.levelFromXp(xp);
      return [Number(s.xp), s.dailyXpGained, +s.lastXpResetAt, points + (s.level - level) * POINTS.POINTS_PER_LEVEL];
    }),
    stock: Object.fromEntries(mine(prisma.item.rows).map(r => [goodsIndex.get(r.templateId), r.quantity])),
    recipes: mine(prisma.playerRecipe.rows).reduce((sum, r) => sum + 2 ** (recipeCode.get(r.recipeId) - 1), 0),
  };
}
const place = r => [actorOf(r.playerId), Number(r.autoSignUp), r.currentHp, r.templateRound, r.currentStamina,
  r.currentMana, r.threat * 2];
const queueAt = round => prisma.bossParticipant.rows.filter(r => r.roundNumber === round).map(place);

function shown() {
  const [e] = prisma.bossEncounter.rows;
  return {round: e.roundNumber, hp: e.currentHp, cap: e.maxHp, status: e.status, next: e.nextRoundAt && +e.nextRoundAt};
}

const operations = {
  // The names of a turn's action numbers.
  async actions() { return {names: actions.map(a => a.name)}; },

  // What the rows of a fight say without any change, with the names on its page.
  async look() {
    const [e] = prisma.bossEncounter.rows;
    return {...shown(), due: source.encounter.isBossEncounterDue(e), name: e.mobTemplate.name, level: e.mobTemplate.level,
      zone: e.event.zone.name, percent: Math.round(e.currentHp / e.maxHp * 100)};
  },

  // The whole original request, from its check for due rounds to its answer.
  async join({fight, actor, auto, members}) {
    const request = {params: {id: fight ? 'fight' : 'none'}, body: {autoSignUp: auto}, player: {playerId: playerId(actor)}};
    let answered = false, refused;
    await source.signUp(request, {json: () => { answered = true; }}, error => { refused = error; });
    if (refused) {
      assert.ok(refused instanceof AppError && !answered);
      return {code: refused.code, status: refused.status};
    }
    assert.ok(answered && !source.seen.result, 'a round was due');
    return {...shown(), members: {[actor]: memberAfter(actor, members[actor])}, queue: queueAt(fight.round + 1),
      progress: prisma.notes.filter(([kind]) => kind === 'progress').length};
  },

  async round({fight, members}) {
    await source.resolution.checkAndResolveDueBossRounds(null);
    const {result, before} = source.seen;
    if (!result) return {code: 'NOT_DUE'};
    const [e] = prisma.bossEncounter.rows, round = fight.round + 1;
    const hit = new Set(result.bossTargetPlayerIds), lines = new Map();
    for (const r of prisma.bossParticipant.rows) {
      if (r.roundNumber === round) lines.set(r.playerId, r);
    }
    const rows = result.participantResults.map(r => {
      const line = lines.get(r.playerId), code = actions.findIndex(a => a.id === r.actionId);
      assert.ok(code >= 0 && line.totalDamage === r.damageDealt, r.actionId);
      return [...place(line), code, Number(r.wasExhausted), Number(r.isCritical), Number(hit.has(r.playerId)), r.damageDealt,
        r.healingDone, r.damageTaken, r.damageAbsorbed];
    });
    const alive = rows.filter(([, , hp]) => hp > 0).length;
    // Add up this round as the original did, in the order people first came.
    const sides = new Map(fight.sides.map(([actor, ...values]) => [actor, values]));
    for (const [id, line] of lines) {
      const actor = actorOf(id), s = Object.fromEntries(TOTALS.map((name, i) => [name, sides.get(actor)?.[i] ?? 0]));
      s.rounds++;
      s.survived += Number(line.status === 'alive');
      s.damage += line.totalDamage;
      s.absorbed += line.damageAbsorbed;
      for (const name of ['attacks', 'hits', 'crits']) s[name] += line[name];
      native.healing(s, line.totalHealing);
      sides.set(actor, TOTALS.map(name => s[name]));
    }
    const written = {}, after = {};
    for (const [actor, before] of Object.entries(members)) {
      written[actor] = memberAfter(actor, before);
      after[actor] = native.escaped(before, written[actor]);
    }
    // No boss effect outlasts its round, so the native file has none.
    assert.deepEqual(e.bossEffects, []);
    return {
      ...shown(), before, boss: result.bossActionId, at: now, rows, alive, dead: rows.length - alive,
      dealt: e.roundSummaries.at(-1).totalPlayerDamage, taken: e.roundSummaries.at(-1).bossDamage,
      percent: e.roundSummaries.at(-1).bossHpPercent, killer: e.killedBy && actorOf(e.killedBy),
      sides: [...sides].map(([actor, values]) => [actor, ...values]), queue: queueAt(round + 1), members: after,
      seen: prisma.notes.filter(([kind]) => kind === 'seen').map(([, values]) => [actorOf(values[0]), values[2]]),
      // Escapes are numbered by the health they leave, none, one or more.
      ...!alive && {fates: rows.map(([actor]) =>
        [Math.min(written[actor].hp, 2), members[actor].gold - after[actor].gold, after[actor].hp])},
      ...e.rewardsByPlayer && {rewards: Object.entries(e.rewardsByPlayer).map(([id, r]) => [actorOf(id), reward(r)])},
    };
  },

  // The scheduler's own attempt. An empty zone draws only once.
  async spawn({seed, last}) {
    word = native.attempt(seed, now);
    if (last != null) prisma.bossEncounter.rows.push({id: 'old', status: 'defeated', event: {startedAt: date(last)}});
    source.scheduler._resetBossSpawnTimer();
    await source.scheduler.checkAndSpawnBoss(null);
    const [e] = prisma.bossEncounter.rows.filter(r => r.id !== 'old');
    if (!e) return {code: 'NO_BOSS'};
    const [event] = prisma.worldEvent.rows;
    return {...born(e), zone: zones.findIndex(z => z.id === event.zoneId)};
  },

  // A journey that finds nothing but one event. With `search` the first seed
  // from the given one on whose event is a boss.
  async find({seed, zone, progress, known, turns, occupied, search}) {
    for (; ; seed++) {
      const [end, , ...tape] = land.roll(zone, progress, known, false, turns, seed);
      const hits = tape.flatMap((flags, i) => flags ? [[i + 1, flags]] : []);
      const quiet = hits.length === 1 && hits[0][1] === 32;
      if (search && !quiet) continue;
      if (!quiet) return {code: 'OTHER', hits};
      const [code, last] = await places.event(zone, !occupied, end);
      if (search && code < 10) continue;
      word = last;
      if (code < 10) return {from: seed, turn: hits[0][0], event: code};
      await source.registration.createBossEncounter('event', mobs[code - 10].id, mobs[code - 10].bossBaseHp);
      return {from: seed, turn: hits[0][0], event: code, ...born(prisma.bossEncounter.rows[0]), zone};
    }
  },
};

function born(e) {
  return {mob: mobs.findIndex(m => m.id === e.mobTemplateId), start: now, round: e.roundNumber, hp: e.currentHp, cap: e.maxHp,
    status: e.status, next: +e.nextRoundAt};
}
function reward({loot, xp, recipeUnlocked}) {
  const trophy = loot.at(-1);
  assert.ok(goodsIndex.get(trophy.itemTemplateId) >= 88);
  return {items: loot.slice(0, -1).map(d => [goodsIndex.get(d.itemTemplateId), d.quantity]), trophies: trophy.quantity,
    skill: SKILLS.indexOf(xp.skillType), raw: xp.rawXp, xp: xp.xpAfterEfficiency, level: xp.leveledUp ? xp.newLevel : 0,
    recipe: recipeUnlocked ? recipeCode.get(recipeUnlocked.recipeId) : 0,
    names: [...loot.map(d => d.itemName), ...recipeUnlocked ? [recipeUnlocked.recipeName] : []]};
}

for await (const line of createInterface({input: process.stdin})) {
  const {op, ...scenario} = JSON.parse(line);
  now = scenario.now;
  assert.ok(Number.isSafeInteger(now) && Object.hasOwn(operations, op), 'scenario');
  delete source.seen.result;
  await open(scenario);
  word = scenario.seed;
  const result = {code: 'OK', ...await operations[op](scenario)};
  // Whatever the original added to a character's statistics, for the reader to expect or refuse.
  result.stats = prisma.notes.filter(([kind]) => kind === 'stats').map(([, [id, counters]]) => [actorOf(id), counters]);
  // The fixtures share this client and expect to find it idle.
  for (const key of Object.keys(prisma)) delete prisma[key];
  process.stdout.write(JSON.stringify({...result, seed: word}) + '\n');
}
