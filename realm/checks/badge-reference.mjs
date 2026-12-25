// Node 24, offline. Execute only pinned service bodies and pure seed data.
// No native catalogue, database client, socket, route or application startup.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {errors, revision, shared} from '../../inventory/pinned.mjs';

assert.equal(revision, '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31');
export const files = {
  shared,
  prefixes:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  definitions:['packages/shared/src/constants/achievementDefinitions.ts',
    'c13ebd63bc8305cd203231d33963c3ee9e01481f6199fee18fa9c638b5b0d684'],
  chains:['packages/shared/src/utils/achievementChains.ts',
    'a635847f4b506ce94bd5edf50986acf0ba00b8498efb1524ba5ef1decfc80eb1'],
  stats:['apps/api/src/services/statsService.ts',
    'b902164d8b27fe6cae088e82e5216c7bc88c9019ca6708c7ccc15ba70183bd83'],
  service:['apps/api/src/services/achievementService.ts',
    '1ace5c86c7d2cdd30690a384843ace211a13c03337d5d0afb8c11c8895965efe'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  families:['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  items:['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  seed:['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
  shop:['apps/api/src/services/questShopService.ts',
    'dd2fc370bc65d8ab59e6eaea1adf6307bbba9f1d0c4c97bddbf3caaf10746363'],
};
const hash = data => createHash('sha256').update(data).digest('hex');
export const source_sha256 = hash(JSON.stringify(files));
const {AppError} = await import(errors);
const playerId = 'fixture', now = 1700000000000;
const statKeys = [
  'totalKills','totalZonesDiscovered','totalZonesFullyExplored','totalCrafts',
  'totalRaresCrafted','totalEpicsCrafted','totalForgeUpgrades','highestCharacterLevel',
  'highestSkillLevel','totalGatheringActions','totalUniqueMonsterKills','totalBestiaryCompleted',
  'totalTurnsSpent','totalDeaths','totalRecipesLearned','totalLegendariesCrafted',
  'totalSalvages','totalBossKills','totalPvpWins','bestPvpWinStreak','guildContractsCompleted',
  'guildLevel','guildMemberCount','guildTurnsContributed','peakGoldHeld','totalBetsPlaced',
  'totalGoldWagered','totalTurnsExchanged','tutorialCompleted','crowns_pvp','crowns_combat',
  'crowns_skills','crowns_crafting','crowns_gathering','crowns_progression','crowns_casino',
];
const counters = new Set(['totalCrafts','totalRaresCrafted','totalEpicsCrafted',
  'totalLegendariesCrafted','totalSalvages','totalForgeUpgrades','totalGatheringActions',
  'totalTurnsSpent','totalDeaths','tutorialCompleted','totalBetsPlaced','totalGoldWagered',
  'totalTurnsExchanged','peakGoldHeld']);

function load(game) {
  function body([path, digest], start, end) {
    const bytes = execFileSync('git', ['-C',game,'show',revision + ':' + path], {
      env:{...process.env, GIT_NO_LAZY_FETCH:'1', GIT_ALLOW_PROTOCOL:'none'},
      timeout:10000, maxBuffer:1024 * 1024,
    });
    assert.equal(hash(bytes), digest, path);
    const code = bytes.toString(), i = code.indexOf(start);
    const j = end ? code.indexOf(end, i) : code.length;
    assert.ok(i >= 0 && j > i, path);
    return code.slice(i, j).replace(/^export /gm, '');
  }
  const code = [
    body(files.shared, 'export const TURN_CONSTANTS'),
    body(files.prefixes, 'export const NO_PREFIX_WEIGHT'),
    body(files.ids, 'export const IDS'),
    // Preserve seed keys across calls without generating actual UUIDs.
    'for (const [group, values] of Object.entries(IDS)) ' +
      'for (const key of Object.keys(values)) values[key] = group + "." + key;',
    body(files.items, 'type ConsumableEffectJson'),
    body(files.families, 'const f = IDS.families'),
    body(files.definitions, 'const COMBAT_ACHIEVEMENTS'),
    body(files.chains, 'export function groupAchievementChains'),
    body(files.shop, 'async function applyEffect(', 'async function applyBuff('),
    'function bind(prisma) {',
    body(files.seed, 'async function seedShopItems()', '\n}') + '\n}',
    body(files.stats, 'type CounterKey'),
    body(files.service, 'const FAMILY_NAME_TO_KEY', '/** Log + emit'),
    'return {seedShopItems, incrementStats, resolveAllStats, checkAchievements, getPlayerAchievements,' +
      'getUnclaimedCount, claimReward, setActiveTitle}; }',
  ].join('\n');
  const factory = compileFunction(stripTypeScriptTypes(code) +
    '\nreturn {bind, applyEffect, groupAchievementChains, catalogue:ALL_ACHIEVEMENTS,' +
    'families:getAllMobFamilies(), items:getAllItemTemplates(), groups:CROWN_CONSTANTS.CATEGORY_GROUPS};',
    ['randomUUID','AppError','Prisma','refundPlayerTurnsTx','console']);
  return factory(() => '', AppError, {sql:(strings,...args) => ({sql:strings.join('?'), args})},
    (tx,id,amount) => tx.refund(id,amount), {log() {}});
}

function unlock(achievementId, claimed = false) {
  return {playerId, achievementId, rewardClaimed:claimed, unlockedAt:new Date(now)};
}

// Supply synthetic SQL aggregate rows. The original resolvers still select
// keys, fold crowns, count family kills and read persisted counters.
function database(state, families, templates, groups, values) {
  const aggregate = {total_boss_damage:0}, crowns = [], kills = new Map();
  for (const [index,key] of statKeys.entries()) {
    const n = values[index] ?? 0;
    if (key.startsWith('crowns_')) {
      const [category] = groups[key.slice(7)];
      for (let i = 0; i < n; i++) crowns.push({category});
    } else if (!counters.has(key)) {
      aggregate[key.replace(/[A-Z]/g, c => '_' + c.toLowerCase())] = n;
    }
  }
  for (const [i,f] of families.entries()) {
    if (values[i + statKeys.length]) kills.set(f.id, values[i + statKeys.length]);
  }
  const keyOf = where => {
    const key = where.playerId_achievementId;
    assert.equal(key.playerId, playerId);
    return key.achievementId;
  };
  function models(s) {
    return {
      playerAchievement:{
        findMany({where}) {
          assert.equal(where.playerId, playerId);
          return [...s.rows.values()].filter(row =>
            where.rewardClaimed === undefined || row.rewardClaimed === where.rewardClaimed);
        },
        findUnique:({where}) => s.rows.get(keyOf(where)) ?? null,
        createMany({data,skipDuplicates}) {
          assert.equal(skipDuplicates, true);
          const before = s.rows.size;
          for (const row of data) {
            assert.equal(row.playerId, playerId);
            if (!s.rows.has(row.achievementId)) s.rows.set(row.achievementId, unlock(row.achievementId));
          }
          return {count:s.rows.size - before};
        },
        upsert({where,create,update}) {
          const id = keyOf(where);
          assert.deepEqual(create, {playerId,achievementId:id});
          assert.deepEqual(update, {});
          if (!s.rows.has(id)) s.rows.set(id, unlock(id));
          return s.rows.get(id);
        },
        updateMany({where,data}) {
          assert.equal(where.playerId, playerId);
          assert.equal(where.rewardClaimed, false);
          assert.deepEqual(data, {rewardClaimed:true});
          const row = s.rows.get(where.achievementId);
          if (row?.rewardClaimed !== false) return {count:0};
          row.rewardClaimed = true;
          return {count:1};
        },
      },
      player:{update({where,data}) {
        assert.equal(where.id, playerId);
        if ('activeTitle' in data) {
          s.active = data.activeTitle;
          return {activeTitle:s.active};
        }
        s.points += data.attributePoints.increment;
      }},
      refund(id,amount) {
        assert.equal(id, playerId);
        s.turns += amount;
      },
      itemTemplate:{findUnique:({where}) => templates.get(where.id)},
      item:{create:({data}) => s.items.push(data)},
    };
  }
  return {
    ...models(state),
    async $transaction(run) {
      const draft = structuredClone(state);
      const result = await run(models(draft));
      Object.assign(state, draft);
      return result;
    },
    $queryRaw({sql,args}) {
      assert.equal(args[0], playerId);
      if (sql.includes('GROUP BY mfm.mob_family_id'))
        return Array.from(kills, ([mob_family_id,kills]) => ({mob_family_id,kills}));
      if (sql.includes('AS kills')) return [{kills:kills.get(args[1]) ?? 0}];
      assert.match(sql, /AS (total_kills|guild_level)/);
      return [aggregate];
    },
    playerStats:{
      findUnique:() => state.stats,
      upsert({where,create,update}) {
        assert.equal(where.playerId, playerId);
        if (!state.stats) state.stats = create;
        else for (const [key,{increment}] of Object.entries(update))
          state.stats[key] = (state.stats[key] ?? 0) + increment;
        return state.stats;
      },
    },
    playerCrown:{findMany:() => crowns},
    mobFamily:{findMany:() => families, findUnique:({where}) => families.find(f => f.id === where.id)},
  };
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const {bind, applyEffect, catalogue, families, items, groups, groupAchievementChains} = load(game);
  const ids = new Map(catalogue.map((d,i) => [d.id,i]));
  const keys = [...statKeys, ...families.map(f => f.id.slice('families.'.length))];
  assert.deepEqual([catalogue.length, ids.size, statKeys.length, keys.length], [155,155,36,55]);
  assert.deepEqual(new Set(catalogue.map(d => d.statKey ?? d.familyKey)), new Set([...keys,undefined]));
  const metrics = catalogue.map(d => {
    assert.ok(!d.statKey || !d.familyKey);
    if (!d.statKey && !d.familyKey) {
      assert.equal(d.threshold, 0);
      return keys.length;
    }
    const metric = keys.indexOf(d.statKey ?? d.familyKey);
    assert.equal(metric < statKeys.length, !!d.statKey);
    assert.ok(d.threshold > 0);
    return metric;
  });

  // The final 19 equipment seed entries retain their one-based positions
  // when the wardrobe moves the 36 craftable pieces to the front.
  const equipment = items.filter(t => ['armor','weapon'].includes(t.itemType));
  const templates = new Map(equipment.slice(-19).map(t => [t.id,t]));
  assert.equal(equipment.length, 162);
  assert.deepEqual(catalogue.flatMap(d => d.rewards ?? [])
    .filter(r => r.type === 'item').map(r => r.itemTemplateId), [...templates.keys()]);
  function reward(def) {
    const rewards = def.rewards ?? [];
    assert.ok(rewards.length <= 1);
    if (!rewards.length) return [0,0,0];
    const [{type,amount,itemTemplateId}] = rewards;
    assert.ok(Number.isInteger(amount) && amount > 0);
    if (type === 'attribute_points') return [amount,0,0];
    if (type === 'turns') return [0,amount,0];
    assert.equal(type, 'item');
    assert.equal(amount, 1);
    assert.ok(templates.has(itemTemplateId));
    return [0,0,equipment.indexOf(templates.get(itemTemplateId)) + 1];
  }

  async function player(values = {}, rows = []) {
    const s = {rows:new Map(rows.map(r => [r.achievementId,r])), active:null,
      stats:null, points:0, turns:0, items:[]};
    const db = database(s, families, templates, groups, values);
    const api = bind(db);
    const increments = Object.fromEntries(Object.entries(values)
      .filter(([k]) => counters.has(keys[k])).map(([k,n]) => [keys[k],n]));
    await api.incrementStats(playerId, increments);
    return {s,db,api};
  }
  const owned = (id,status) => status && catalogue[id] ? [unlock(catalogue[id].id, status === 2)] : [];
  async function check(metric, value, already) {
    const {s,api} = await player({[metric]:value});
    const options = metric < statKeys.length ? {statKeys:[keys[metric]]} :
      {familyId:families[metric - statKeys.length].id};
    const run = async () => (await api.checkAchievements(playerId,options)).map(d => ids.get(d.id));
    const fresh = await run();
    assert.deepEqual(fresh, catalogue.flatMap((d,i) =>
      metrics[i] === metric && d.threshold <= value ? [i] : []));
    const result = already ? await run() : fresh;
    if (already) assert.deepEqual(result, []);
    assert.deepEqual([...s.rows.keys()], fresh.map(i => catalogue[i].id));
    return result;
  }

  async function permission(verb,id,status) {
    const {s,api} = await player({},owned(id,status));
    const before = structuredClone(s), def = catalogue[id], key = def?.id ?? 'missing';
    try {
      if (verb === 'TITLE') {
        const {activeTitle} = await api.setActiveTitle(playerId, id === catalogue.length ? null : key);
        assert.equal(activeTitle, s.active);
        assert.deepEqual(s, {...before,active:activeTitle});
        return ['OK',activeTitle === null ? catalogue.length : ids.get(activeTitle)];
      }
      assert.equal(verb, 'CLAIM');
      const result = await api.claimReward(playerId,key);
      assert.deepEqual(result, {success:true,rewards:def.rewards ?? []});
      const [points,turns,item] = reward(def);
      const items = item ? [{ownerId:playerId,templateId:equipment[item - 1].id,
        rarity:'legendary',quantity:1}] : [];
      const claimed = {...before,rows:new Map([[key,unlock(key,true)]]),points,turns,items};
      assert.deepEqual(s, claimed);
      await assert.rejects(api.claimReward(playerId,key), {code:'ALREADY_CLAIMED'});
      assert.deepEqual(s, claimed);
      return ['OK',s.points,s.turns,item];
    } catch (e) {
      assert.deepEqual(s, before);
      if (e instanceof AppError) return ['ERR',e.code];
      throw e;
    }
  }

  async function progress(id,value,status) {
    const {s,api} = await player({[metrics[id]]:value},owned(id,status));
    const {achievements} = await api.getPlayerAchievements(playerId);
    const a = achievements[id], def = catalogue[id];
    assert.equal(a.id, def.id);
    assert.equal(a.progress, Math.min(value,def.threshold));
    assert.equal(a.unlocked, !!status);
    assert.deepEqual([...s.rows.values()], owned(id,status));
    return a;
  }

  async function chains(pattern) {
    assert.match(pattern, /^[012]{155}$/);
    const rows = [...pattern].flatMap((status,i) => owned(i,+status));
    const {api} = await player({},rows);
    const {achievements,unclaimedCount} = await api.getPlayerAchievements(playerId);
    assert.equal(await api.getUnclaimedCount(playerId), unclaimedCount);
    assert.equal(unclaimedCount, rows.filter(r =>
      !r.rewardClaimed && catalogue[ids.get(r.achievementId)].rewards?.length).length);
    const entries = groupAchievementChains(achievements);
    const fields = entries.flatMap(({achievement,currentTier,totalTiers,completedTiers,allComplete}) => {
      assert.equal(allComplete, completedTiers === totalTiers);
      return [ids.get(achievement.id),currentTier,totalTiers,completedTiers];
    });
    return ['OK',unclaimedCount,entries.length,...fields];
  }

  async function controls() {
    // One subscription overlaps two later ones. A counter update alone
    // cannot unlock anything, including on a subsequent progress read.
    const {s,api} = await player({0:100,36:5000,3:1});
    await api.incrementStats(playerId, {totalCrafts:99999,totalDeaths:-1,totalTurnsSpent:0});
    const stats = await api.resolveAllStats(playerId);
    assert.deepEqual([stats.totalCrafts,stats.totalDeaths,stats.totalTurnsSpent], [100000,0,0]);
    await api.getPlayerAchievements(playerId);
    assert.equal(s.rows.size, 0);
    const familyId = families[0].id;
    const first = await api.checkAchievements(playerId,{statKeys:['totalKills'],familyId});
    assert.deepEqual(first, catalogue.filter(d => d.statKey === 'totalKills' && d.threshold <= 100 ||
      d.familyKey === keys[36] && d.threshold <= 5000));
    const both = {statKeys:['totalKills','totalCrafts'],familyId};
    const second = await api.checkAchievements(playerId,both);
    assert.deepEqual(second, catalogue.filter(d => d.statKey === 'totalCrafts' && d.threshold <= 100000));
    assert.deepEqual(await api.checkAchievements(playerId,both), []);
    assert.equal(s.rows.size, first.length + second.length);

    // Exercise the original prestige effect independently of charging.
    const products = [], prestige = [];
    await bind({shopItem:{upsert:({create}) => products.push(create)}}).seedShopItems();
    for (const product of [16,17]) {
      const item = products[product], {db,s,api} = await player();
      assert.deepEqual([item.cost,item.lifetimeLimit], [product === 16 ? 500 : 1000,1]);
      const effect = await applyEffect(db,playerId,item);
      const key = 'shop_' + item.key;
      assert.deepEqual(effect, {type:'prestige',achievementId:key});
      assert.equal(s.active,null);
      assert.deepEqual([...s.rows.values()], [unlock(key)]);
      await api.setActiveTitle(playerId,key);
      await api.claimReward(playerId,key);
      const before = structuredClone(s);
      await applyEffect(db,playerId,item);
      assert.deepEqual(s,before);
      await api.setActiveTitle(playerId,null);
      assert.equal(s.active,null);
      prestige.push({product,id:ids.get(key),key});
    }
    return prestige;
  }
  return {catalogue,metrics,keys,reward,check,permission,progress,chains,controls};
}
