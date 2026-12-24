// Node 24. The pinned boss reward service with rows in memory and one seeded
// stream of draws. Experience limits, achievements and Champion status come
// from other services and are supplied here.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture} from './relics-reference.mjs';

const files = {
  shared,
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  drops: ['packages/database/prisma/seed-data/drops.ts',
    '127a186d703575d391c2f0a6919ddf87cb458e9e3007c24aba4202167f90242e'],
  families: ['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  player: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  contribution: ['packages/game-engine/src/combat/bossContribution.ts',
    'd048f90ec782cba53bd18d10202b8d4d51e56438be70289600e9b2cdb0fbe6d2'],
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  loot: ['apps/api/src/services/lootService.ts',
    '2f275539177e3a125522a502e75afd1193dbcaa9d685c07564c26aec0c83f21f'],
  rewards: ['apps/api/src/services/bossLootService.ts',
    '2187e6ab6bc25dc9a533522671eec96f024c1c2f2146b8f6d4118e723d9c9d47'],
};
const never = name => `export const ${name} = () => { throw Error('unexpected ${name}'); };`;
// Every boss drop is stackable and fits, so no rarity roll or pending pack.
const services = stub('export const calls = {};' +
  'export const cachedQuery = (_key, fetch) => fetch();' +
  'export const grantSkillXp = (...args) => calls.grantSkillXp(...args);' +
  'export const checkAchievements = (...args) => calls.checkAchievements(...args);' +
  'export const emitAchievementNotifications = () => {};' +
  'export const getHasActivePremiumEntitlement = (_client, player) => calls.champion(player);' +
  never('storePendingLoot') + never('getInventoryCapacity') + never('rollBonusStatsForRarity') + never('rollDropRarity'));

export async function reference(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  // This also gives every seeded row a readable, repeatable ID.
  const {byId, bound, gear} = await fixture(game);
  const {urls, close} = pinned(game, files, {
    crypto: stub('let n = 0; export const randomUUID = () => "boss-" + ++n;'),
    './ids': 'ids', '@pocketrealm/database': database, '../middleware/errorHandler': errors,
    '@pocketrealm/shared': 'constants', '@pocketrealm/game-engine': 'engine',
    '../utils/random': 'random', './lootService': 'loot', './inventoryService': 'inventory',
    './cacheService': services, './pendingLootService': services, './xpService': services,
    './achievementService': services, './premiumEntitlement': services,
  });
  const join = names => stub(names.map(name => `export * from ${JSON.stringify(urls[name] ?? name)};`).join(''));
  urls.constants = join(['shared', 'player']);
  urls.engine = join(['contribution', services]);
  const {prisma} = await import(database);
  const {calls} = await import(services);
  const {getAllMobTemplates} = await import(urls.mobs);
  const {getAllDropTables} = await import(urls.drops);
  const {getAllMobFamilyMembers} = await import(urls.families);
  const {distributeBossLoot} = await import(urls.rewards);
  close();

  const mobs = getAllMobTemplates().filter(m => !m.isExpeditionMob);
  const rows = getAllDropTables(), members = getAllMobFamilyMembers();
  const templates = [...byId.values()];
  const code = recipe => gear.indexOf(recipe.resultTemplateId) + 1;
  const table = mob => rows.filter(d => d.mobTemplateId === mob.id)
    .map(d => ({...d, itemTemplate: byId.get(d.itemTemplateId)}));
  const family = mob => {
    const found = members.filter(m => m.mobTemplateId === mob.id);
    assert.equal(found.length, 1, mob.name);
    return found[0].mobFamilyId;
  };
  // Real recipe IDs are random. Seed order stands in for them at equal levels.
  const lessons = id => bound.filter(r => r.mobFamilyId === id)
    .sort((a, b) => a.requiredLevel - b.requiredLevel);

  let bag, party;
  prisma.mobTemplate = {findUnique({where}) {
    const mob = mobs.find(m => m.id === where.id);
    return {name: mob.name, familyMembers: [{mobFamily: {id: family(mob)}}]};
  }};
  prisma.dropTable = {findMany: ({where}) => table(mobs.find(m => m.id === where.mobTemplateId))};
  prisma.itemTemplate = {
    findUnique: ({where}) => byId.get(where.id),
    findMany: ({where}) => templates.filter(t => where.name ? where.name.in.includes(t.name) : where.id.in.includes(t.id)),
  };
  // Return copies. The service also updates the rows it has already read.
  prisma.item = {
    findMany: ({where}) => [...bag.values()].filter(r => r.ownerId === where.ownerId &&
      where.templateId.in.includes(r.templateId)).map(r => ({...r})),
    findFirst: ({where}) => bag.get(where.ownerId + '/' + where.templateId) ?? null,
    create({data}) {
      const id = data.ownerId + '/' + data.templateId;
      assert.ok(!bag.has(id) && data.rarity === 'common', id);
      bag.set(id, {id, ...data});
      return {...bag.get(id)};
    },
    update({where, data: {quantity}}) {
      const row = bag.get(where.id);
      row.quantity = typeof quantity === 'number' ? quantity : row.quantity + quantity.increment;
      return {...row};
    },
  };
  prisma.craftingRecipe = {findMany({where, orderBy}) {
    assert.deepEqual(orderBy, [{requiredLevel: 'asc'}, {id: 'asc'}]);
    assert.deepEqual(Object.keys(where), ['isAdvanced', 'mobFamilyId']);
    return lessons(where.mobFamilyId).map(r => ({...r, id: r.resultTemplateId}));
  }};
  prisma.playerRecipe = {
    findMany: ({where}) => where.recipeId.in.filter(id => party.get(where.playerId).recipes.has(id))
      .map(recipeId => ({recipeId})),
    create({data}) {
      const {recipes} = party.get(data.playerId);
      assert.ok(!recipes.has(data.recipeId), 'learned twice');
      recipes.add(data.recipeId);
    },
  };
  calls.champion = player => party.get(player).champion;

  // Each effort has damage, healed, lost, absorbed, rounds, champion and known,
  // the learned recipes with recipe 1 in the lowest bit.
  async function share(id, tier, efforts, seed) {
    const mob = mobs[id], drops = table(mob), pool = lessons(family(mob));
    const knows = (e, recipe) => Boolean(e.known >> BigInt(code(recipe) - 1) & 1n);
    party = new Map(efforts.map((e, i) => ['P' + i, {...e, skill: ['melee', 'ranged', 'magic'][i % 3],
      recipes: new Set(bound.filter(r => knows(e, r)).map(r => r.resultTemplateId))}]));
    bag = new Map();
    // Every second member already carries seven of each drop.
    for (const ownerId of [...party.keys()].filter((_, i) => i % 2)) {
      for (const {itemTemplateId: templateId} of drops) {
        prisma.item.create({data: {ownerId, templateId, quantity: 7, rarity: 'common'}});
      }
    }
    const before = new Map([...bag].map(([key, row]) => [key, row.quantity]));
    const paid = new Map(), checked = new Map();
    calls.grantSkillXp = (player, skill, xp) => {
      assert.ok(!paid.has(player) && skill === party.get(player).skill, 'experience');
      paid.set(player, xp);
      return {boostedXpAfterEfficiency: xp, skillLeveledUp: false, newLevel: 1};
    };
    calls.checkAchievements = (player, {statKeys}) => { checked.set(player, statKeys); return []; };

    const random = Math.random, words = [];
    let word = seed, result;
    Math.random = () => {
      word = (Math.imul(word, 1664525) + 1013904223) >>> 0;
      words.push(word);
      return word / 2 ** 32;
    };
    try {
      result = await distributeBossLoot(mob.id, mob.level, [...party].map(([playerId, e]) => ({
        playerId, totalDamage: e.damage, totalHealing: e.healed - e.lost, damageAbsorbed: e.absorbed,
        roundsSurvived: e.rounds, attackSkill: e.skill,
      })), tier);
    } finally {
      Math.random = random;
    }

    let used = 0;
    const shares = [...party].map(([player, e]) => {
      const {loot, xp, recipeUnlocked} = result[player], open = pool.filter(r => !knows(e, r));
      const trophy = loot.pop();
      assert.equal(trophy.itemName, {14: 'Alpha Wolf Fang', 26: 'Spirit Essence'}[id]);
      // The bag must hold exactly what the reward lists.
      for (const d of [...loot, trophy]) {
        const key = player + '/' + d.itemTemplateId;
        assert.equal(bag.get(key).quantity, (before.get(key) ?? 0) + d.quantity, key);
      }
      assert.equal(paid.get(player), xp.rawXp);
      // One draw for each drop row, win, trophy count and recipe chance.
      used += drops.length + loot.length + 2;
      const taught = words[used - 1] / 2 ** 32 < 0.15;
      const pick = open.findIndex(r => r.resultTemplateId === recipeUnlocked?.recipeId);
      assert.equal(pick >= 0, taught && open.length > 0, 'recipe');
      used += Number(pick >= 0);
      assert.deepEqual(checked.get(player),
        ['totalBossKills', 'totalBossDamage', ...pick >= 0 ? ['totalRecipesLearned'] : []]);
      return {trophies: trophy.quantity, xp: xp.rawXp, recipe: pick < 0 ? 0 : code(open[pick]),
        items: loot.map(d => [d.itemName, d.quantity]), taught, open: open.length, pick};
    });
    assert.deepEqual([Object.keys(result), words.length], [[...party.keys()], used]);
    return {word, shares};
  }
  return {share, drops: id => table(mobs[id]).map(d => [d.itemTemplate.name, d.minQuantity, d.maxQuantity]),
    pool: id => lessons(family(mobs[id])).map(code)};
}
