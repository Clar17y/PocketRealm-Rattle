// Fixed-clock service transcript. Only identities, local limits, form semantics
// and the sparse campaign projection belong to the port.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
// Load serially. Reuse the hunt fixture's original route, bank and prisma
// singleton. kit-reference uses a different database and a throwing bank.
const hunt = await import('./hunt-reference.mjs');
const {damage, runTemplateCombat} = await import('../../measure/combat.mjs');
const {AppError, epoch, playerId, zoneId, prisma, skill, xpForLevel} = hunt;
const game = new URL('../../game/', import.meta.url);
const files = {
  shared,
  player: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  costs: ['packages/shared/src/utils/repairUtils.ts',
    'bc9241a66588b3be04e08100b9e0fb97d47a69602f91be19fa64cbcd1ec205d2'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  routes: ['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  premium: ['apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  bank: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  start: ['apps/api/src/services/combat/startRouteService.ts',
    'f7766d986bd3009efb4686202aae79fea056c8214fa697b7a05ba15be968a10b'],
  grant: ['apps/api/src/services/cacheLootService.ts',
    '34546e2bddd169d7fe0e9b0a681f73c6e2a4a5f422f8f9cddbbf799a9333200f'],
  equipment: ['apps/api/src/services/equipmentService.ts',
    'a6ed7666b9df257ddbe706a4d0d17daedc38a23f3d62eb4311e147f10e62312c'],
  durability: ['apps/api/src/services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
  repair: ['apps/api/src/services/repairService.ts',
    'dd00afddf334c2bdb43bc7d6dfc2550410d219cdf55ebc135875e50c45cf19cf'],
  sale: ['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
};
const source = pinned(fileURLToPath(game), files, {
  '@pocketrealm/database':database,
  '@pocketrealm/shared':stub(['shared','player','costs'].map(key =>
    "export * from '" + new URL(files[key][0], game).href + "';").join('\n')),
  '../constants/gameConstants':'shared', '../middleware/errorHandler':errors,
  '../utils/random':'random', './premiumEntitlement':'premium', './inventoryService':'inventory',
  './equipmentService':'equipment', './turnBankService':'bank',
  './cacheService':stub('export const cachedQuery = (_, read) => read(), invalidateCache = () => {};'),
});
const {urls} = source;
const {ALL_EQUIPMENT_SLOTS} = await import(urls.player);
const {ITEM_RARITY_CONSTANTS:{ORDER}} = await import(urls.shared);
const {getAllItemTemplates} = await import(urls.items);
const {calculateMaxHp, calculateCurrentHp, calculateRegenPerSecond, calculateRecoveryExitHp} =
  await import(urls.hp);
const {assertInTown, assertNotRecovering, getOwnedItem} = await import(urls.routes);
const {spendPlayerTurnsTx} = await import(urls.bank);
const {getInventoryState} = await import(urls.inventory);
const {startZoneCombat} = await import(urls.start);
const {grantCacheLootTx} = await import(urls.grant);
const {equipItem, unequipSlot, getEquipmentStats} = await import(urls.equipment);
const {countCombatHits, degradeEquippedDurability, resolveExplorationDurabilityMultiplier} =
  await import(urls.durability);
const {repairItemDurability, repairTurnCost} = await import(urls.repair);
const {sellItem} = await import(urls.sale);
source.close();

const names = ['Rat Hide Gloves', 'Spider Silk Belt', 'Boar Hide Boots', 'Boar Tusk Mace'];
const templates = getAllItemTemplates();
const gear = names.map(name => templates.find(t => t.name === name));
const slots = gear.map(t => t.slot);
assert.deepEqual(slots, ['gloves', 'belt', 'boots', 'main_hand']);
assert.deepEqual(ORDER, ['common', 'uncommon', 'rare', 'epic', 'legendary']);

// Isolate the equipment grant with a single recipe and no material pool.
// Force a cache hit, the only recipe and one interior roll per rarity.
async function grant(template, rarity) {
  const rolls = [0, 0, [0.1, 0.6, 0.85, 0.97, 0.999][rarity]];
  const original = Math.random;
  let row;
  try {
    Math.random = () => rolls.shift();
    await grantCacheLootTx({
      player:{findUnique:() => ({account:null})},
      resourceNode:{findMany:() => []},
      craftingRecipe:{findMany:() => [{resultTemplate:template, resultTemplateId:template.id}]},
      item:{create({data}) { assert.equal(row, undefined); row = data; return {id:'grant'}; }},
    }, {playerId, zoneId, mobFamilyId:'fixture', luck:0});
  } finally {
    Math.random = original;
  }
  assert.equal(rolls.length, 0);
  assert.deepEqual(row, {ownerId:playerId, templateId:template.id, rarity:ORDER[rarity],
    quantity:1, maxDurability:template.maxDurability, currentDurability:template.maxDurability});
  return {...row, template, isSoulbound:false, inStash:false, bonusStats:null};
}
const grants = [];
for (const template of gear) {
  for (const rarity of ORDER.keys()) grants.push(await grant(template, rarity));
}

// Expand the small synthetic holdings into independent rows, including
// pristine duplicates. Reconstruct sparse edits from surviving rows on save.
function inventory(s) {
  const rows = new Map(), worn = new Map();
  const ids = [];
  for (const [bucket, count] of s.journey.gear.entries()) {
    for (let i = 0; i < count; i++) {
      const id = 1 + bucket + 20*i;
      ids.push(id);
      rows.set(id, {...grants[bucket], id});
    }
  }
  for (const [id, current, maximum] of s.gear?.edits ?? []) {
    assert.ok(rows.has(id));
    if (!maximum) rows.delete(id);
    else Object.assign(rows.get(id), {currentDurability:current/100, maxDurability:maximum});
  }
  s.gear?.slots.forEach((id, i) => {
    if (id) {
      assert.equal(rows.get(id).template.slot, slots[i]);
      worn.set(slots[i], id);
    }
  });
  const equipped = id => worn.get(rows.get(id).template.slot) === id;
  const position = slot => ({slot, item:rows.get(worn.get(slot)) ?? null});
  function assign({where, data, update}) {
    const {slot} = where.playerId_slot;
    const {itemId} = data ?? update;
    if (itemId === null) worn.delete(slot);
    else {
      assert.equal(rows.get(itemId).template.slot, slot);
      worn.set(slot, itemId);
    }
  }
  prisma.playerEquipment = {
    findMany({where}) {
      if (!where.itemId) return ALL_EQUIPMENT_SLOTS.map(position);
      return [...worn.keys()].filter(slot => !where.slot || where.slot.in.includes(slot)).map(position);
    },
    findUnique:({where}) => position(where.playerId_slot.slot),
    update:assign, upsert:assign,
    updateMany({where, data}) {
      assert.equal(data.itemId, null);
      for (const [slot, id] of worn) if (id === where.itemId) worn.delete(slot);
    },
  };
  const stacks = prisma.item;
  prisma.item = {
    ...stacks,
    findMany(args) {
      const items = stacks.findMany(args);
      if (args.where.equipment?.none) items.push(...[...rows.values()].filter(r => !equipped(r.id)));
      return items;
    },
    findUnique({where:{id}}) {
      // One real but foreign instance, distinct from a nonexistent ordinal.
      if (id === 999) return {...grants[18], id, ownerId:'other', equipment:[]};
      if (!rows.has(id)) return null;
      return {...rows.get(id), equipment:equipped(id) ? [playerId] : []};
    },
    updateMany({where, data}) {
      const row = rows.get(where.id);
      for (const key of Object.keys(where)) assert.equal(row[key], where[key]);
      Object.assign(row, data);
      return {count:1};
    },
    update(args) {
      if (!rows.has(args.where.id)) return stacks.update(args);
      Object.assign(rows.get(args.where.id), args.data);
    },
    delete({where:{id}}) {
      assert.ok(!equipped(id) && rows.delete(id));
    },
  };
  return function project() {
    const edits = [];
    for (const id of ids) {
      const row = rows.get(id);
      if (!row) edits.push([id,0,0]);
      else if (row.currentDurability !== row.template.maxDurability ||
               row.maxDurability !== row.template.maxDurability) {
        edits.push([id, Math.round(100*row.currentDurability), row.maxDurability]);
      }
    }
    edits.sort((a,b) => a[0]-b[0]);
    return {slots:slots.map(slot => worn.get(slot) ?? 0), masks:s.gear?.masks ?? [0,0,0], edits};
  };
}

function health(s, stats) {
  const maxHp = calculateMaxHp({vitalityLevel:5, equipmentHealthBonus:stats.health});
  const regenPerSecond = calculateRegenPerSecond(5);
  const last = new Date(s.hp_at);
  const currentHp = calculateCurrentHp(s.hp, last, maxHp, regenPerSecond, !!s.recovery);
  return {currentHp, maxHp, regenPerSecond, lastHpRegenAt:last.toISOString(),
    isRecovering:!!s.recovery, recoveryCost:s.recovery || null};
}

async function read(s) {
  const hp = health(s, await getEquipmentStats(playerId));
  const {usedSlots, capacity} = await getInventoryState(playerId);
  const stacks = [...s.stock, ...s.goods, ...s.extra].filter(Boolean).length;
  const total = s.journey.gear.reduce((sum, copies) => sum + copies, 0);
  const removed = s.gear?.edits.filter(([, , maximum]) => maximum === 0).length ?? 0;
  const worn = s.gear?.slots.filter(Boolean).length ?? 0;
  assert.equal(usedSlots, stacks + total - removed - worn);
  return {hp, usedSlots, capacity};
}

function openRoom(s) {
  if (!s.roomLog) {
    s.roomLog = Array(32).fill(0);
    s.recipes = 0;
    for (const site of s.journey.sites) Object.assign(site, {killed:0, decayed:0, automatic:0});
  }
}

async function fight(s, trace, mob) {
  const equipmentStats = await getEquipmentStats(playerId);
  const {currentHp, maxHp} = health(s, equipmentStats);
  const mask = s.gear.slots.reduce((bits, id, i) =>
    id && !s.gear.edits.some(([key, cur]) => key === id && !cur) ? bits | (1 << i) : bits, 0);
  const prep = await hunt.preparePlayerForCombat(playerId, {maxHp, preloaded:{equipmentStats,
    mainHandAttackSkill:mask & 8 ? 'melee' : null}});
  const {attackLevel, attackSkill, progression, perActionScaling} = prep;
  const stats = damage.buildPlayerCombatStats(currentHp, maxHp, {
    attackStyle:attackSkill, skillLevel:attackLevel, attributes:progression.attributes,
  }, equipmentStats);
  // The old route fixture supplies an unarmed player. Replace just the
  // prepared stats at its engine boundary. Keep its prefix, rewards, flee,
  // bestiary, resource writes and draw stream. Defeats use base HP only.
  let log, history;
  prisma.combat = (player, enemy, options) => {
    s.last = [epoch, mob, trace.prefix, currentHp, player.stamina, player.mana,
      attackLevel, trace.enemy, s.seed, s.gold];
    s.gear.masks[0] = mask;
    const result = runTemplateCombat({...player, stats, perActionScaling}, enemy, options);
    log = result.log;
    history = Array(result.totalRounds);
    for (const entry of log) {
      if (entry.combatantAAction) history[entry.round-1] =
        [entry.round, entry.combatantAHpAfter, entry.combatantBHpAfter];
    }
    history[history.length-1] = [result.totalRounds, result.combatantAHpRemaining, result.combatantBHpRemaining];
    return result;
  };
  const {combat, rewards, pendingLootSessionId} = await startZoneCombat({
    player:{playerId, username:'Player'}, body:{zoneId, mobTemplateId:hunt.mobs[mob].id},
  });
  assert.equal(pendingLootSessionId, null);
  assert.equal(trace.charges, 1);
  // The route's durability hook is a stub. Replay it on the captured log.
  // No intervening settlement in these cases reads or changes worn items.
  const mult = resolveExplorationDurabilityMultiplier(trace.prefix ? 'prefix' : null, 'trash');
  const losses = await degradeEquippedDurability(playerId, log, 'combatantA', mult);
  const [grant] = rewards.skillXpGrants;
  if (grant) s.melee.points += grant.skillPointsGained;
  s.last.push(grant?.boostedXpAfterEfficiency ?? 0, grant?.characterXpGain ?? 0);
  return {outcome:combat.fleeResult?.outcome ?? combat.outcome, history, mask, mult, ...countCombatHits(log),
    warnings:losses.filter(l => l.crossedWarningThreshold).map(l => l.itemId),
    breaks:losses.filter(l => l.isBroken).map(l => l.itemId)};
}

async function act(s, trace, action, {item, slot, mob}) {
  if (action === 'fight') return fight(s, trace, mob);
  if (action === 'recover') {
    // hpService in the shared hunt fixture assumes zero bonus. Follow its
    // transaction with the saved charge and the newly active health bonus.
    const {maxHp} = health(s, await getEquipmentStats(playerId));
    const {spent} = await spendPlayerTurnsTx(prisma, playerId, s.recovery);
    await prisma.player.updateMany({
      where:{id:playerId, isRecovering:true, recoveryCost:spent},
      data:{currentHp:calculateRecoveryExitHp(maxHp), lastHpRegenAt:new Date(),
        isRecovering:false, recoveryCost:null},
    });
    return {spent};
  }
  if (action === 'equip' || action === 'unequip') {
    await assertNotRecovering(playerId);
    if (action === 'equip') {
      const row = await getOwnedItem(playerId, item);
      await equipItem(playerId, item, row.template.slot);
    } else {
      if (!slots[slot-1]) throw new AppError(400, 'Bad slot', 'INVALID_SLOT');
      if (!s.gear?.slots[slot-1]) throw new AppError(404, 'Empty slot', 'NOT_FOUND');
      await unequipSlot(playerId, slots[slot-1]);
    }
    return {};
  }
  if (action === 'sell-gear') {
    await assertInTown(playerId);
    const sale = await sellItem(playerId, item);
    if (sale.newGold > 2147483647) throw new AppError(400, 'Overflow', 'GOLD_LIMIT');
    return sale;
  }
  assert.equal(action, 'repair');
  const row = await getOwnedItem(playerId, item, {requireWeaponOrArmor:true, requireNotStacked:true});
  if (row.currentDurability === row.maxDurability) return {spent:0, newMax:row.maxDurability};
  const cost = repairTurnCost(row.template.tier, row.currentDurability === 0);
  const {spent} = await spendPlayerTurnsTx(prisma, playerId, cost);
  const result = await repairItemDurability(prisma, row);
  assert.deepEqual([spent, trace.charges, trace.draws], [cost, 1, 1]);
  return {spent, ...result};
}

async function submit(state, request) {
  const [action] = request;
  const step = await hunt.withDraft(state, request, async (s, trace, form) => {
    const project = inventory(s);
    const result = await act(s, trace, action, form);
    if (action !== 'fight' && !result.spent) assert.deepEqual([trace.charges, trace.draws], [0,0]);
    if (action !== 'repair' || result.spent) {
      openRoom(s);
      s.gear = project();
    }
    return {...result, view:await read(s)};
  });
  // withDraft normally publishes every successful request. Full repairs
  // discard even the proposed revision and the legacy format stays intact.
  if (action === 'repair' && step.result?.spent === 0) step.stored = state;
  return step;
}

const equip = (item, code=null) => ['equip', {item}, code];
const remove = (slot, code=null) => ['unequip', {slot}, code];
const repair = (item, code=null) => ['repair', {item}, code];
const sell = (item, code=null) => ['sell-gear', {item}, code];
const attack = (mob, code=null) => ['fight', {mob}, code];
const stale = 'STALE_FORM', missing = 'NOT_FOUND', locked = 'IS_RECOVERING';
const games = [];

async function observe(group, initial, requests) {
  const {result:before} = await hunt.withDraft(initial, ['read', {}, null], async s => {
    inventory(s);
    return read(s);
  });
  const steps = [];
  let state = initial;
  for (const request of requests) {
    const step = await submit(state, request);
    assert.equal(step.code, request[2], group + ' ' + JSON.stringify(request) + ' got ' + step.code);
    if (step.code === stale) assert.deepEqual(step.form, steps.at(-1).form);
    steps.push(step);
    state = step.stored;
  }
  games.push({group, initial, before, steps});
  return steps;
}

function campaign(ids, level=8) {
  const s = hunt.field(12345);
  const xp = xpForLevel(level);
  Object.assign(s, {zone:0, previous:1, turns:1500, character_xp:72 + Math.floor(xp*0.3),
    goods:[0,0,2,0,0,0,0], work:[skill(),skill()], extra:[1,0,0,0,0], melee:skill(xp,0,60000),
    last:Array(12).fill(0), records:hunt.mobs.map(() =>
      ({hp:0, maximum:0, damaged_at:0, mask:0, kills:Array(11).fill(0)}))});
  s.attributes = hunt.characterLevelFromXp(s.character_xp)-1;
  const stock = Array(20).fill(0);
  for (const id of ids) stock[(id-1)%20]++;
  // One prior discovery, as in site_bench. Grants predate this journal.
  s.journey = {progress:5400, exits:0, next_id:4, gear:stock, nodes:[], drops:Array(12).fill(0),
    sites:[{id:3, at:epoch, family:0, size:0, count:2, slots:[1,0,0,1,1,0,0,1]}],
    summary:{at:epoch, offered:100, spent:100, tier:1, before:5300, prior_exits:0,
      skill_xp:0, character_xp:0, lost:0, start_hp:125, end_hp:125},
    events:[[42,2,3,0,0,2,0,0]]};
  return s;
}

function equipped(s, slots, edits) {
  openRoom(s);
  s.gear = {slots, masks:[0,0,0], edits};
  return s;
}

async function scenarios() {
  await observe('PR5-swap', campaign([1,1,1,6,11,16,16]), [
    repair(1), repair(1), remove(1,missing), remove(5,'INVALID_SLOT'),
    equip(61,missing), sell(61,missing), repair(61,missing),
    equip(999,missing), sell(999,missing), repair(999,missing),
    equip(1), equip(1,stale), equip(1), equip(41), equip(21), repair(41),
    sell(21,'ITEM_EQUIPPED'), sell(41,'NOT_SELLABLE'), remove(1), remove(1,stale),
    remove(1,missing), equip(6), equip(11), equip(16), sell(16,'ITEM_EQUIPPED'),
    equip(36), sell(16), sell(16,stale), equip(16,missing), repair(16,missing),
    remove(4), sell(36), sell(36,missing), remove(2), remove(3),
  ]);
  const prior = campaign([1,6,11,16,20],7);
  openRoom(prior);
  // A nonzero recipe mask needs an actual room history. At level seven
  // seed zero clears these two mice for eight XP without a new recipe.
  prior.recipes = 5;
  prior.roomLog = [epoch, 3, 1, 1, 125, 103, 53, 7, 0, 119, 2,
    1, 0, 0, 1, 0, 0, ...Array(9).fill(0), 1, 1, 0, 5, 8, 2];
  prior.journey.sites[0].id = 4;
  prior.journey.events[0][2] = 4;
  prior.journey.next_id = 5;
  await observe('PR6-level-seven', prior, [
    repair(20), equip(16,'INSUFFICIENT_LEVEL'), equip(20,'INSUFFICIENT_LEVEL'),
    ...[1,6,11].map(id => sell(id,'NOT_SELLABLE')), sell(20), sell(20,stale),
    equip(16,'INSUFFICIENT_LEVEL'), equip(1), sell(16),
  ]);
  const limit = campaign([16,16]);
  limit.gold = 2147483647-20;
  await observe('wallet', limit, [sell(16), sell(16,stale), sell(36,'GOLD_LIMIT'), equip(36)]);
  const cap = equipped(campaign([6,6,11]), [0,6,11,0], [[26,0,60]]);
  cap.hp = 130;
  await observe('raw-HP', cap, [remove(2), remove(3), equip(26), equip(11), repair(26),
    repair(26,stale), repair(26), equip(6), remove(3), remove(2)]);

  for (const i of ORDER.keys()) {
    const id = 16+i;
    const s = equipped(campaign([id,id,id,id,id,id,1+i]), [0,0,0,id], [
      [1+i,5999,60], [id,0,90], [id+20,4499,90], [id+40,4500,90],
      [id+60,0,90], [id+80,1,1],
    ]);
    s.seed = Math.imul(i+1, 0x9e3779b1) >>> 0;
    await observe('price-and-decay-' + ORDER[i], s, [
      sell(id,'ITEM_EQUIPPED'), repair(id), repair(id,stale), repair(id),
      repair(1+i), repair(1+i), sell(id+20), sell(id+40), sell(id+60),
      repair(id+80), repair(id+80,missing), remove(4), sell(id), equip(id+100),
    ]);
  }
  for (const [id, current, maximum, cost] of [[1,1,60,50],[6,0,60,75],[16,1,90,75],[16,0,90,113]]) {
    const s = equipped(campaign([id,id]), [0,0,0,0], [[id,current,maximum],[id+20,1,maximum]]);
    Object.assign(s, {turns:cost-1, turn_at:epoch});
    const tag = id + '-' + current;
    await observe('short-' + tag, s, [repair(id,'INSUFFICIENT_TURNS'), equip(id),
      repair(id,'INSUFFICIENT_TURNS'), remove(Math.floor((id-1)/5)+1)]);
    const [paid] = await observe('exact-' + tag, {...s, turns:cost}, [
      repair(id), repair(id,stale), repair(id), repair(id+20,'INSUFFICIENT_TURNS')]);
    assert.equal(paid.stored.turns, 0);
  }
  const destroyed = equipped(campaign([1,1,16,16]), [1,0,0,16], [[1,0,1],[16,1,1]]);
  await observe('destroy-occupied', destroyed, [
    repair(16), repair(16,stale), remove(4,missing), sell(16,missing), equip(36),
    repair(1), equip(1,missing), remove(1,missing), equip(21), remove(4), sell(36),
  ]);
  const regen = equipped(campaign([11]), [0,0,11,0], [[11,1,60]]);
  Object.assign(regen, {turns:48, turn_at:epoch-1000, carry:90});
  for (const until of [epoch,epoch+1]) {
    await observe('regen-' + until, {...regen, champion_until:until},
      [repair(11, until === epoch ? 'INSUFFICIENT_TURNS' : null)]);
  }

  // Select by original outcome and hit counts only. In the full-set wins
  // both hit streams cross a warning and the boots break mid-campaign.
  async function select(s, mob, match) {
    for (let i = 0; i < 1024; i++) {
      const candidate = {...s, zone:1, previous:0, seed:Math.imul(i+1,0x9e3779b1) >>> 0};
      const step = await submit(candidate, attack(mob));
      assert.equal(step.code, null);
      if (match(step.result)) return candidate;
    }
    throw Error('Missing combat fixture for ' + match);
  }
  for (const mult of [1,1.5]) {
    const s = equipped(campaign([1,6,11,16,16]), [1,6,11,16],
      [[1,601,60],[11,1,60],[16,901,90]]);
    Object.assign(s, {hp:130, stamina:103, mana:53});
    const start = await select(s, 7, r => r.outcome === 'victory' && r.mult === mult &&
      r.warnings.length === 2 && r.breaks.includes(11));
    await observe('armed-wear-' + mult, start, [
      sell(36,'NOT_IN_TOWN'), attack(7), attack(7,stale), repair(11), repair(11,stale),
      repair(16), equip(36), remove(1), remove(2), remove(3), attack(1),
    ]);
  }
  const fallen = equipped(campaign([1,1,6],1), [1,6,0,0], [[1,1,60],[6,0,60]]);
  fallen.hp = 1;
  const ko = await select(fallen, 10, r => r.outcome === 'knockout' && r.breaks.includes(1));
  const [loss] = await observe('knockout', ko, [
    attack(10), attack(10,stale), remove(1,locked), equip(21,locked),
    repair(1), repair(6), remove(2,locked), ['recover',{},null], equip(21), remove(2),
  ]);
  assert.equal(loss.stored.recovery, 125);
}

await hunt.fixedClock(scenarios);
const steps = games.flatMap(g => g.steps);
assert.ok(steps.length >= 100);
console.log(JSON.stringify({revision, epoch, names, submissions:steps.length, games}));
