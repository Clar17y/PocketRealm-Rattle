// Node 24. Load only pinned Git blobs. Service calls are serial and use
// private clock and RNG bindings, a synthetic deposit and unlimited bag space.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const game = process.argv[3] ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const read = path => execFileSync('git', ['-C', game, 'show', revision + ':' + path], {encoding:'utf8'});
const service = name => read('apps/api/src/services/' + name + '.ts');
const engine = name => read('packages/game-engine/src/' + name + '.ts');
function section(text, start, end) {
  const i = text.indexOf(start), j = end ? text.indexOf(end, i + start.length) : text.length;
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}

const files = {shared};
for (const [name, hash] of Object.entries({
  ids:'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa',
  mobs:'5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea',
  resources:'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36',
  items:'1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444',
  drops:'127a186d703575d391c2f0a6919ddf87cb458e9e3007c24aba4202167f90242e',
})) files[name] = ['packages/database/prisma/seed-data/' + name + '.ts', hash];
const source = pinned(game, files, {
  crypto:stub('let n = 0; export const randomUUID = () => "seed-" + ++n;'),
  './ids':'ids', '@pocketrealm/shared':'shared',
});
const {IDS} = await import(source.urls.ids);
const constants = await import(source.urls.shared);
const {getAllMobTemplates} = await import(source.urls.mobs);
const {getAllResourceNodes} = await import(source.urls.resources);
const {getAllItemTemplates} = await import(source.urls.items);
const {getAllDropTables} = await import(source.urls.drops);
source.close();
const {AppError} = await import(errors);
const {EXPLORATION_CONSTANTS, GATHERING_CONSTANTS, GEM_CONSTANTS, GEM_CRIT_CONSTANTS,
  PREMIUM_CONSTANTS, SELL_CONSTANTS, SKILL_CONSTANTS, levelToGemTier} = constants;

let word, used, now;
const math = Object.create(Math);
math.random = () => {
  used++;
  word = (Math.imul(word, 1664525) + 1013904223) >>> 0;
  return word / 2**32;
};
function reset(seed) {
  assert.equal(seed >>> 0, seed);
  word = seed;
  used = 0;
}
function bind(text, deps, names) {
  const js = stripTypeScriptTypes(text.replace(/^export /gm, ''));
  return compileFunction('"use strict";\n' + js + '\nreturn {' + names + '}',
    ['Math', ...Object.keys(deps)])(math, ...Object.values(deps));
}

export const {zones} = bind(section(read('packages/database/prisma/seed.ts'),
  'const explorationTiers =', 'const zonesWithFlavor'), {IDS}, 'zones');
export const mobs = getAllMobTemplates().filter(m => !m.isExpeditionMob);
export const resources = getAllResourceNodes();
const templates = getAllItemTemplates(), rows = getAllDropTables();
const byId = new Map(templates.map(t => [t.id,t]));
const materials = templates.filter(t => t.itemType === 'resource');
const gemName = n => GEM_CONSTANTS.GEM_BY_SKILL_TIER[n.skillRequired][levelToGemTier(n.levelRequired)];
const material = name => {
  const found = materials.filter(t => t.name === name);
  assert.equal(found.length, 1, name);
  return found[0].id;
};
// Reconstruct the public slot order without consulting the generated tables.
const needed = new Set(rows.map(d => d.itemTemplateId));
for (const n of resources) {
  needed.add(material(n.resourceType));
  needed.add(material(gemName(n)));
}
const first = [IDS.drop.ratTail, IDS.drop.ratPelt, IDS.drop.spiderSilk, IDS.drop.boarHide, IDS.drop.boarTusk,
  IDS.res.copperOre, IDS.res.oakLog, IDS.res.forestSage, IDS.gems.roughRuby, IDS.gems.treeResin,
  IDS.gems.rawAmber, IDS.pots.minorHealthPotion];
export const items = [...first.map(id => byId.get(id)), ...templates.filter(t => needed.has(t.id) && !first.includes(t.id))];
const slots = new Map(items.map((t,i) => [t.id,i]));
assert.deepEqual(new Set(slots.keys()), needed);
assert.ok(items.every(t => t.stackable && ['consumable','resource'].includes(t.itemType)));
export const tables = mobs.map(m => rows.filter(d => d.mobTemplateId === m.id)
  .map(d => ({...d, itemTemplate:byId.get(d.itemTemplateId)})));
assert.deepEqual([zones.length, resources.length, mobs.length, rows.length, tables.flat().length, items.length],
  [11,25,107,318,318,88]);
assert.deepEqual(mobs.flatMap((m,i) => m.isBoss ? [i] : []), [14,26]);

// Keep the original route through the transaction, raw XP and gem rolls.
// Omit result presentation, follow-up achievements and state refreshes.
const route = service('gatheringRouteService');
const prisma = {
  $transaction:callback => callback(prisma),
  itemTemplate:{findMany:() => materials, findFirst:({where}) => materials.find(t => t.name === where.name)},
  item:{findFirst:() => ({})},
};
const noop = () => {};
let current;
const {calculateNodeDecay, mineResourceNode, calculateGemCritChance, xpForLevel, levelFromXp} = bind(
  [section(engine('gathering/gatheringCrit'), 'export interface GemCritInput'),
    section(engine('events/applyEventModifiers'), 'export function computeEventTurnCost'),
    section(engine('skills/xpCalculator'), 'export function xpForLevel', 'export function characterLevelFromXp'),
    section(service('guildTaxService'), 'export function calculateInflatedCost', 'export function taxInfoFromResult'),
    section(route, 'function calculateNodeDecay', 'function getNodeSizeName'),
    section(route, 'function toResourceTemplateKey', 'const resultDetails ='),
    section(route, '// Consume shop gathering yield buff', '// --- Achievement tracking'),
    'return {actions, turnSpend, totalYield, newCapacity, decay, rawXp, gemCrit, resourceTemplateId};\n}',
  ].join('\n'),
  {EXPLORATION_CONSTANTS, GATHERING_CONSTANTS, GEM_CONSTANTS, GEM_CRIT_CONSTANTS, PREMIUM_CONSTANTS,
    SKILL_CONSTANTS, levelToGemTier, AppError, prisma, Date:class extends Date { constructor() { super(now); } },
    mineSchema:{parse:x => x}, checkActivityLockout:noop, assertNotRecovering:noop,
    getSkillLevel:(_,skill) => { assert.equal(skill, current.skill); return current.level; },
    getActiveEventsForZone:() => [], getActiveWorldWideEvents:() => [], computeEventSummaries:() => [],
    computeZoneModifiers:() => ({resourceYieldMultiplier:current.event}), getPlayerGuildModifiers:() => ({gatheringYield:current.harvest}),
    getBuffValue:() => current.scroll, consumeBuffStandalone:() => { current.scrolls++; },
    getHasActivePremiumEntitlement:() => current.champion,
    getPlayerTaxRateTx:() => ({taxRate:current.tax}), spendPlayerTurnsTx:(_tx,_id,spent) => ({spent}),
    applyGuildTaxTx:noop, addStackableItemTx:(_tx,_id,itemId) => ({itemId,created:true}),
    grantSkillXp:noop, trackProgress:noop, getEquipmentStats:() => ({luck:current.luck})},
  'calculateNodeDecay, mineResourceNode, calculateGemCritChance, xpForLevel, levelFromXp');
export {xpForLevel, levelFromXp};
export const chance = (level, need, champion, luck=0) =>
  calculateGemCritChance(level, need, luck, champion ? PREMIUM_CONSTANTS.BONUS_MULTIPLIER : 1);

// Validate the campaign representation before projecting into the service.
// The local field contract adds a maximum offer and rejects backward clocks.
function deposit(id, remainingCapacity, decayedCapacity, at, time) {
  const resourceNode = resources[id];
  if (!resourceNode) return 'INVALID_NODE';
  if (at < Date.UTC(2000,0) || time < at || time >= Date.UTC(2100,0)) return 'CLOCK_RANGE';
  if (remainingCapacity + decayedCapacity > resourceNode.maxCapacity) return 'INVALID_STATE';
  const row = {id:'node', playerId:'player', remainingCapacity, decayedCapacity, discoveredAt:new Date(at), resourceNode};
  const decay = calculateNodeDecay(row, new Date(time));
  if (decayedCapacity > decay.targetDecay) return 'CLOCK_RANGE';
  return {row, decay};
}
export function available(...args) {
  const d = deposit(...args);
  return typeof d === 'string' ? d : [d.decay.effectiveCapacity];
}
export async function gather(id, remaining, decayed, at, time, zone, offer, level, champion, seed, luck=0, event=1, tax=0, harvest=0, scroll=0) {
  const d = deposit(id, remaining, decayed, at, time);
  if (typeof d === 'string') return d;
  const n = d.row.resourceNode;
  if (remaining && d.decay.effectiveCapacity && level >= n.levelRequired) {
    if (level > SKILL_CONSTANTS.MAX_LEVEL) return 'INVALID_STATE';
    if (offer > 95040) return 'INVALID_TURNS';
  }
  now = time;
  current = {level, champion:!!champion, skill:n.skillRequired, luck, event, tax, harvest, scroll, scrolls:0};
  let saved;
  prisma.player = {findUnique:() => ({currentZoneId:zones[zone]?.id})};
  prisma.playerResourceNode = {
    findUnique:() => remaining ? d.row : null,
    updateMany:({data}) => { saved = data; return {count:1}; },
    deleteMany:() => { saved = null; return {count:1}; },
  };
  reset(seed);
  try {
    const r = await mineResourceNode({player:{playerId:'player'},body:{playerNodeId:'node',turns:offer}});
    assert.equal(r.resourceTemplateId, material(n.resourceType));
    if (r.gemCrit) assert.equal(r.gemCrit.itemTemplateId, material(gemName(n)));
    assert.deepEqual([used, current.scrolls], [r.actions, Number(scroll > 0)]);
    // An event can yield more than the deposit holds. Then it is gone.
    const left = Math.max(0, r.newCapacity);
    assert.deepEqual(saved, left ? {remainingCapacity:left, decayedCapacity:r.decay.targetDecay} : null);
    return [left, r.decay.targetDecay, r.actions, r.turnSpend.spent, r.totalYield,
      r.gemCrit?.gemsFound ?? 0, r.rawXp, word];
  } catch (e) {
    if (!(e instanceof AppError)) throw e;
    assert.deepEqual([used, current.scrolls], [0, 0]);
    // The original says this without a tax too, if an event raises the cost.
    if (tax && e.message === 'Not enough turns after guild tax') return 'TAXED_OFFER';
    return e.code;
  }
}

const {rollAndGrantLoot} = bind(read('apps/api/src/utils/random.ts') +
  section(service('lootService'), 'async function getDropTable', 'export async function enrichLootWithNames'),
  {prisma, cachedQuery:(_,fetch) => fetch()}, 'rollAndGrantLoot');
prisma.dropTable = {findMany:({where}) => tables[mobs.findIndex(m => m.id === where.mobTemplateId)]};
prisma.item.findMany = () => [];
prisma.item.create = ({data}) => ({...data,id:data.templateId});
prisma.item.update = noop;
export async function drops(id, seed) {
  const mob = mobs[id];
  if (!mob) return 'INVALID_MOB';
  reset(seed);
  const won = await rollAndGrantLoot('player', mob.id, mob.level);
  assert.equal(used, tables[id].length + won.length);
  return [word, ...won.flatMap(d => {
    assert.ok(slots.has(d.itemTemplateId) && d.rarity === 'common');
    return [slots.get(d.itemTemplateId),d.quantity];
  })];
}

const {sellItem} = bind(section(engine('inventory/sellPrice'), 'export interface SellPriceInput') +
  section(service('sellService'), 'function itemSellPrice', 'export async function sellBulk'),
  {SELL_CONSTANTS, AppError, prisma}, 'sellItem');
export async function sale(id) {
  const template = items[id];
  prisma.item.findUnique = () => template && ({id, ownerId:'player', template, quantity:1, equipment:[],
    rarity:'common', currentDurability:null, maxDurability:null});
  prisma.item.delete = noop;
  prisma.player = {update:({data}) => ({gold:data.gold.increment})};
  try {
    const {goldEarned} = await sellItem('player', id, 1);
    assert.equal(goldEarned, template.sellPrice);
    assert.equal(goldEarned, template.tier * (template.itemType === 'consumable' ? 2 : 1));
    return [goldEarned];
  } catch (e) {
    if (!(e instanceof AppError) || !['NOT_FOUND','NOT_SELLABLE'].includes(e.code)) throw e;
    return [0];
  }
}
