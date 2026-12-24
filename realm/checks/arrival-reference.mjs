// Node 24. Project one fresh, non-seasonal character using only pinned Git blobs.
// No route or account module is imported. Only the starter lookups and character
// writes from registerAccount run, once, against empty in-memory player tables.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {compileFunction} from 'node:vm';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const args = process.argv.slice(2);
assert.ok(!args.length || (args.length === 2 && args[0] === '--game' && args[1]),
  'Usage: node realm/checks/arrival-reference.mjs [--game PATH]');
const game = args[1] ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const timestamp = 1700000000000;
const name = 'Rowan_01';

const modules = {
  shared,
  player: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  tutorial: ['packages/shared/src/constants/tutorialConstants.ts',
    'c1fa85cf0b3d38c7898b6646cd63add9a76c2b649ea9ad62307478c86a5a60f9'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  families: ['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  resources: ['packages/database/prisma/seed-data/resources.ts',
    'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  equipment: ['apps/api/src/services/equipmentService.ts',
    'a6ed7666b9df257ddbe706a4d0d17daedc38a23f3d62eb4311e147f10e62312c'],
  attributes: ['apps/api/src/services/attributesService.ts',
    '914b492c34371eda75287f5e537d554327a2301a792d3c40cb02166b079943e7'],
  discovery: ['apps/api/src/services/zoneDiscoveryService.ts',
    'c1fb75867414f667f08e8ef608358e07156895ffa1525d289e494d1f79d7cdb5'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  stamina: ['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana: ['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  turns: ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  hpService: ['apps/api/src/services/hpService.ts',
    '0513b3f0226005bf61a483c06ff5e70466e30ef206dd6088a82b36415b158dba'],
  resourceService: ['apps/api/src/services/resourceService.ts',
    '7f7d06baf772af2b8023ba190b62fcc7b6a0cfc17093c68ae79ef88678d784a9'],
  turnBankService: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
};
const excerpts = {
  registration: ['apps/api/src/services/authRouteService.ts',
    '474abf08d9e12e59e77e9cdb0763d6b023d33edf92a83ec617fe03354a2d9086'],
  schema: ['packages/database/prisma/schema.prisma',
    'aec080f26a3761471e8ba7dd9cc4d651c109236c935410bf7e59c33bda5345f5'],
  seed: ['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
};

function read([path, hash]) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), hash, path);
  return bytes.toString('utf8');
}
function section(text, start, end) {
  const i = text.indexOf(start), j = text.indexOf(end, i + start.length);
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}
function bind(ts, deps, result) {
  const code = '"use strict";\n' + stripTypeScriptTypes(ts) + '\nreturn ' + result + ';';
  return compileFunction(code, Object.keys(deps))(...Object.values(deps));
}

// Keep the original seed ID relationships. Replace random UUID generation only,
// reporting the stable IDS keys for zones, families and mobs below.
const uuid = stub('let n = 0; export const randomUUID = () => "fixture-" + ++n;');
function barrel(...keys) {
  return stub(keys.map(k => 'export * from ' +
    JSON.stringify(pathToFileURL(resolve(game, modules[k][0])).href) + ';').join('\n'));
}
const {urls, close} = pinned(game, modules, {
  crypto: uuid, './ids': 'ids',
  '@pocketrealm/shared': barrel('shared', 'player'),
  '@pocketrealm/game-engine': barrel('hp', 'stamina', 'mana', 'turns'),
  '@pocketrealm/database': database, '../middleware/errorHandler': errors,
  './attributesService': 'attributes', './equipmentService': 'equipment',
  './resourceService': 'resourceService', './turnBankService': 'turnBankService',
  './cacheService': stub('export const cachedQuery = (_, read) => read(), invalidateCache = () => {};'),
  './premiumEntitlement': stub('export const getHasActivePremiumEntitlement = () => false;'),
  './zoneService': stub('export function invalidateZoneIdCache() { throw Error("Unexpected zone change"); }'),
  './guildTaxService': stub(`
    function unused() { throw Error("Unexpected tax operation"); }
    export {unused as applyGuildTaxTx, unused as getPlayerTaxRateTx,
      unused as calculateInflatedCost, unused as calculateEffectiveTurns};
  `),
});
const {prisma} = await import(database);
const {randomUUID} = await import(uuid);
const {IDS} = await import(urls.ids);
const {getAllItemTemplates} = await import(urls.items);
const {getAllResourceNodes} = await import(urls.resources);
const {getAllMobTemplates} = await import(urls.mobs);
const {getAllMobFamilies, getAllZoneMobFamilies} = await import(urls.families);
const {ALL_SKILLS, ALL_EQUIPMENT_SLOTS, ATTRIBUTE_TYPES} = await import(urls.player);
const {CHARACTER_CONSTANTS, TURN_CONSTANTS, STARTER_LOADOUT} = await import(urls.shared);
const tutorial = await import(urls.tutorial);
const {ensureEquipmentSlots, getEquipmentStats} = await import(urls.equipment);
const {ensureStarterDiscoveries, ensureStarterEncounterAndNodes} = await import(urls.discovery);
const {getPlayerProgressionState} = await import(urls.attributes);
const {getHpState} = await import(urls.hpService);
const {getResourceState} = await import(urls.resourceService);
const {getTurnState, getTurnConfig} = await import(urls.turnBankService);
const {calculateTurnProgress} = await import(urls.turns);
close();

const seed = read(excerpts.seed);
const {zones, rows} = bind(
  section(seed, 'const explorationTiers =', 'const zonesWithFlavor') +
  section(seed, 'const pairs:', 'await p.zoneConnection.createMany'),
  {IDS, randomUUID}, '{zones, rows}');
const templates = getAllItemTemplates();
const resources = getAllResourceNodes();
const mobs = getAllMobTemplates();
const families = getAllMobFamilies();
const zoneFamilies = getAllZoneMobFamilies();
const keys = new Map();
for (const group of ['zones', 'families', 'mobs']) {
  for (const [key, id] of Object.entries(IDS[group])) keys.set(id, group + '.' + key);
}
const byId = (table, id) => {
  const row = table.find(r => r.id === id);
  assert.ok(row, id);
  return row;
};
const zone = id => ({id: keys.get(id), name: byId(zones, id).name});

// Only the scalar defaults needed by this projection. Nullable columns without
// defaults start null. The transaction's explicit values take precedence.
const schema = read(excerpts.schema);
function defaults(model, fields) {
  const lines = section(schema, 'model ' + model + ' {', '\n}').split('\n');
  return Object.fromEntries(fields.split(' ').map(field => {
    const line = lines.find(l => l.trim().startsWith(field + ' '));
    assert.ok(line, model + '.' + field);
    const [, type] = line.trim().split(/\s+/);
    const literal = line.match(/@default\((now\(\)|"(?:[^"\\]|\\.)*"|-?\d+|true|false)\)/)?.[1];
    if (!literal) {
      assert.ok(type.endsWith('?'), line);
      return [field, null];
    }
    if (literal === 'now()') return [field, new Date(timestamp)];
    const value = JSON.parse(literal);
    return [field, type === 'Json' ? JSON.parse(value) : value];
  }));
}
const playerDefaults = defaults('Player', 'seasonId createdAt characterLevel characterXp gold attributes attributePoints ' +
  'currentHp lastHpRegenAt isRecovering recoveryCost currentStamina lastStaminaRegenAt currentMana lastManaRegenAt tutorialStep');
const skillDefaults = defaults('PlayerSkill', 'dailyXpGained lastXpResetAt');
const bankDefaults = defaults('TurnBank', 'currentTurns regenProgress lastRegenAt');

// Only the successful first-create queries are needed. The empty tables below
// are private to this run. No persistence, retry or rollback is being tested.
const slots = [], items = [], discoveries = [], nodes = [], sites = [];
let player;
function findPlayer({where}) {
  assert.deepEqual(where, {id: player.id});
  return player;
}
function forPlayer(read) {
  return ({where}) => {
    assert.deepEqual(where, {playerId: player.id});
    return read();
  };
}
const connections = from => rows.filter(r => r.fromId === from);
const equipped = () => slots.filter(s => s.itemId !== null).map(s => {
  const item = byId(items, s.itemId);
  return {...s, item: {...item, template: byId(templates, item.templateId)}};
});
Object.assign(prisma, {
  zone: {
    findUnique: ({where}) => ({seasonId: null, ...byId(zones, where.id)}),
    findFirst({where}) {
      if (where.isStarter) return zones.find(z => z.isStarter);
      return zones.find(z => where.id.in.includes(z.id) && z.zoneType === where.zoneType);
    },
  },
  zoneConnection: {
    findMany: ({where}) => connections(where.fromId),
    findFirst: ({where}) => connections(where.fromId)
      .map(r => ({...r, toZone: byId(zones, r.toId)}))
      .find(r => r.toZone.zoneType === where.toZone.zoneType),
  },
  itemTemplate: {findUnique: ({where}) => byId(templates, where.id)},
  player: {
    create({data: {skills, turnBank, ...data}}) {
      assert.equal(player, undefined);
      player = {...playerDefaults, ...data, id: 'fixture-player',
        skills: skills.create.map(s => ({...skillDefaults, ...s})),
        turnBank: {...bankDefaults, ...turnBank.create}};
      return player;
    },
    findUniqueOrThrow: findPlayer,
    findUnique: findPlayer,
  },
  turnBank: {findUnique: forPlayer(() => player.turnBank)},
  playerSkill: {findMany: forPlayer(() => player.skills)},
  item: {create({data}) {
    assert.equal(data.ownerId, player.id);
    const item = {...defaults('Item', 'bonusStats inStash isSoulbound createdAt'), ...data, id: randomUUID()};
    items.push(item);
    return item;
  }},
  playerEquipment: {
    findMany({where}) {
      assert.equal(where.playerId, player.id);
      if (!where.itemId) return slots;
      assert.deepEqual(where.itemId, {not: null});
      return equipped();
    },
    createMany: ({data}) => slots.push(...data),
    upsert({where: {playerId_slot: key}, update}) {
      const row = slots.find(s => s.playerId === key.playerId && s.slot === key.slot);
      assert.ok(row, 'ensureEquipmentSlots must precede starter equip');
      Object.assign(row, update);
    },
  },
  playerZoneDiscovery: {createMany: ({data}) => discoveries.push(...data)},
  resourceNode: {findFirst: ({where}) => resources.find(r =>
    r.zoneId === where.zoneId && r.resourceType === where.resourceType)},
  playerResourceNode: {
    findMany: ({where}) => nodes.filter(n =>
      n.playerId === where.playerId && where.resourceNodeId.in.includes(n.resourceNodeId)),
    createMany: ({data}) => nodes.push(...data.map(n => ({...defaults('PlayerResourceNode', 'discoveredAt'), ...n}))),
  },
  zoneMobFamily: {findFirst({where, orderBy}) {
    assert.deepEqual(orderBy, {discoveryWeight: 'desc'});
    const row = zoneFamilies.filter(f => f.zoneId === where.zoneId)
      .sort((a, b) => b.discoveryWeight - a.discoveryWeight)[0];
    return {...row, mobFamily: byId(families, row.mobFamilyId)};
  }},
  mobTemplate: {findFirst: ({where}) => mobs.find(m => m.zoneId === where.zoneId && m.name === where.name)},
  encounterSite: {
    findFirst: ({where}) => sites.find(s => s.playerId === where.playerId && s.zoneId === where.zoneId),
    create: ({data}) => sites.push({...defaults('EncounterSite', 'discoveredAt currentRoom totalRooms'), ...data}),
  },
});

// Skip account creation and activation entirely. The required foreign key is
// an inert placeholder. Pass the same in-memory client for both read and write.
const registration = section(read(excerpts.registration),
  'export async function registerAccount(', 'export async function loginAccount(');
const createCharacter = bind(
  'async function createCharacter(tx) {\n' +
  section(registration, 'const starterTown =', '// Create player with all related records') +
  section(registration, 'const player = await tx.player.create(', 'await tx.account.update(') +
  '\nreturn player;\n}',
  {prisma, body: {username: name}, account: {id: 'unused'}, now: new Date(timestamp),
    TURN_CONSTANTS, CHARACTER_CONSTANTS, ALL_SKILLS, STARTER_LOADOUT, ensureEquipmentSlots,
    ensureStarterDiscoveries, ensureStarterEncounterAndNodes, AppError: (await import(errors)).AppError},
  'createCharacter');
const {id, turnBank} = await createCharacter(prisma);
const initial = structuredClone({player, slots, items, discoveries, nodes, sites});
const progression = await getPlayerProgressionState(id);
const stats = await getEquipmentStats(id);
const {bankCap, regenRate} = await getTurnConfig(prisma, id, new Date(timestamp));

// Each read sees the original stored rows, even after a pool reaches its cap.
async function snapshot(seconds) {
  const now = new Date(timestamp + 1000 * seconds);
  const hp = await getHpState(id, now);
  const {stamina, mana} = await getResourceState(id, now);
  const turns = await getTurnState(id, now);
  const carry = turns.currentTurns >= bankCap ? 0 :
    calculateTurnProgress(turnBank.lastRegenAt, now, regenRate, turnBank.regenProgress);
  return {seconds, hp, stamina, mana, turns, carry};
}
const reads = [];
for (const seconds of [0, 1, 10, 60]) reads.push(await snapshot(seconds));
assert.deepEqual({player, slots, items, discoveries, nodes, sites}, initial);

const {hp, stamina, mana, turns, carry} = reads[0];
const pool = (stored, lastRegenAt, {current, ...rest}) =>
  ({stored, effective: current, ...rest, lastRegenAt: lastRegenAt.getTime()});
const stepNames = Object.entries(tutorial).filter(([key]) => key.startsWith('TUTORIAL_STEP_'))
  .sort((a, b) => a[1] - b[1]).map(([key]) => key.slice('TUTORIAL_STEP_'.length));
const result = {
  revision, timestamp, name: player.username,
  location: zone(player.currentZoneId), home: zone(player.homeTownId),
  previous: zone(player.lastTravelledFromZoneId),
  discovered: discoveries.map(d => zone(d.zoneId)),
  level: progression.characterLevel, xp: progression.characterXp, gold: player.gold,
  attributes: progression.attributes, unspent: progression.attributePoints,
  skills: player.skills.map(s => ({name: s.skillType, level: s.level, xp: Number(s.xp),
    dailyXpGained: s.dailyXpGained, lastXpResetAt: s.lastXpResetAt.getTime()})),
  hp: {stored: player.currentHp, effective: hp.currentHp, max: hp.maxHp,
    regenPerSecond: hp.regenPerSecond, lastRegenAt: Date.parse(hp.lastHpRegenAt),
    isRecovering: hp.isRecovering, recoveryCost: hp.recoveryCost},
  stamina: pool(player.currentStamina, player.lastStaminaRegenAt, stamina),
  mana: pool(player.currentMana, player.lastManaRegenAt, mana),
  turns: {stored: turnBank.currentTurns, effective: turns.currentTurns, cap: bankCap,
    storedCarry: turnBank.regenProgress, carry, regenPerSecond: regenRate,
    lastRegenAt: Date.parse(turns.lastRegenAt), timeToCapMs: turns.timeToCapMs},
  equipment: {slots: slots.map(s => s.slot), stats,
    equipped: equipped().map(({slot, item}) => ({slot, template: item.template,
      rarity: item.rarity, quantity: item.quantity, bonusStats: item.bonusStats,
      currentDurability: item.currentDurability, maxDurability: item.maxDurability,
      inStash: item.inStash, isSoulbound: item.isSoulbound}))},
  nodes: nodes.map(n => {
    const {id, zoneId, ...template} = byId(resources, n.resourceNodeId);
    return {id, zoneId: keys.get(zoneId), ...template, remainingCapacity: n.remainingCapacity,
      decayedCapacity: n.decayedCapacity, discoveredAt: n.discoveredAt.getTime()};
  }),
  sites: sites.map(s => ({
    zoneId: keys.get(s.zoneId), familyId: keys.get(s.mobFamilyId), family: byId(families, s.mobFamilyId).name,
    name: s.name, size: s.size, discoveredAt: s.discoveredAt.getTime(),
    currentRoom: s.currentRoom, totalRooms: s.totalRooms,
    mobs: s.mobs.mobs.map(m => {
      const template = byId(mobs, m.mobTemplateId);
      return {...m, mobTemplateId: keys.get(template.id), name: template.name, level: template.level, hp: template.hp};
    }),
  })),
  tutorial: {step: player.tutorialStep, name: stepNames[player.tutorialStep], stepNames,
    completed: tutorial.TUTORIAL_COMPLETED, skipped: tutorial.TUTORIAL_SKIPPED},
  projections: reads.map(r => ({seconds: r.seconds, hp: r.hp.currentHp, stamina: r.stamina.current,
    mana: r.mana.current, turns: r.turns.currentTurns, carry: r.carry})),
  fixture: {premium: false, seasonId: player.seasonId, source: 'registerAccount',
    boundaries: 'In-memory rows, frozen clock, sequential UUID substitutes and symbolic IDS keys. ' +
      'No account operations, cache, tax or persistent database.'},
  sha256: Object.fromEntries(Object.values({...modules, ...excerpts})),
};

// Fail closed on incomplete source extraction or mismatched in-memory joins.
assert.equal(result.name, name);
for (const row of [...slots, ...discoveries, ...nodes, ...sites]) assert.equal(row.playerId, id);
for (const row of [result.hp, result.stamina, result.mana, result.turns]) assert.equal(row.lastRegenAt, timestamp);
assert.deepEqual([result.level, result.xp, result.gold, result.unspent], [1, 0, 0, 5]);
assert.equal(ATTRIBUTE_TYPES.length, 6);
assert.deepEqual(result.attributes, Object.fromEntries(ATTRIBUTE_TYPES.map(k => [k, 0])));
assert.equal(new Set(ALL_SKILLS).size, 15);
assert.deepEqual(result.skills, ALL_SKILLS.map(name =>
  ({name, level: 1, xp: 0, dailyXpGained: 0, lastXpResetAt: timestamp})));
assert.deepEqual([result.location.name, result.home.name, result.previous.name], ['Forest Edge', 'Millbrook', 'Millbrook']);
assert.deepEqual(result.discovered, [result.home, result.location]);
assert.deepEqual(result.equipment.slots, ALL_EQUIPMENT_SLOTS);
assert.deepEqual([items.length, result.equipment.equipped.length], [1, 1]);
const [buckler] = result.equipment.equipped;
assert.deepEqual([buckler.slot, buckler.template.id, buckler.quantity, buckler.currentDurability,
  buckler.maxDurability, stats.health, stats.accuracy], ['off_hand', STARTER_LOADOUT.tutorialOffHandTemplateId, 1, 40, 40, 4, 7]);
assert.deepEqual(result.nodes.map(n => [n.resourceType, n.remainingCapacity, n.decayedCapacity]),
  [['Copper Ore', 6, 0], ['Oak Log', 6, 0]]);
assert.equal(result.sites.length, 1);
const [site] = result.sites;
assert.equal(site.name, 'Small Vermin Nest');
assert.deepEqual(site.mobs.map(m => [m.name, m.room, m.status]), [['Field Mouse', 1, 'alive']]);
for (const row of [...result.nodes, site]) {
  assert.equal(row.zoneId, result.location.id);
  assert.equal(row.discoveredAt, timestamp);
}
assert.deepEqual([result.tutorial.step, result.tutorial.name], [0, 'WELCOME']);
assert.deepEqual([result.hp, result.stamina, result.mana].map(p => [p.stored, p.effective, p.max]),
  [[100, 100, 104], [100, 100, 103], [50, 50, 53]]);
assert.deepEqual([result.turns.stored, result.turns.storedCarry, bankCap], [86400, 0, 64800]);
assert.deepEqual(result.projections.map(r => [r.hp, r.stamina, r.mana, r.turns, r.carry]), [
  [100, 100, 50, 64800, 0], [100, 101, 50, 64800, 0],
  [104, 103, 53, 64800, 0], [104, 103, 53, 64800, 0],
]);
console.log(JSON.stringify(result));
