// Node 24. Run the pinned service's refresh, category and all-time read paths.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

export const files = {
  shared,
  player:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  service:['apps/api/src/services/leaderboardService.ts',
    'aa7ff3a292438739a6a4e3198e755e80d92733b54a6d188beec1a777fa0bdbcf'],
  keys:['apps/api/src/services/leaderboardKeys.ts',
    '121abfc2297b4c37223d4a80bdae40d2eda644fe94a04c1d9a87748ebf1a4169'],
  meta:['apps/api/src/services/leaderboardMeta.ts',
    'b7874f6890061e4fdf1ceba1797d860d8f67b8f0944f3a6ae4fe6aeee0070082'],
  pages:['apps/api/src/services/paginatedFindMany.ts',
    'ec0d3ca44a63aca7379e3e3d6e9e292e94c9e125f2a24485ca269925da59c3dd'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');
const member = id => 'P' + String(id).padStart(2,'0');

// Only the sorted set, hash and freshness operations used by this fixture.
// Redis orders tied ASCII members by bytes, descending for reverse queries.
export function memory(ids = /^P\d\d$/) {
  const data = new Map();
  const lookup = (key,id) => data.get(key)?.get(id) ?? null;
  function put(key,pairs,scores) {
    if (!data.has(key)) data.set(key,new Map());
    const map = data.get(key);
    for (let i = 0; i < pairs.length; i += 2) {
      const [id,value] = scores ? [pairs[i+1],pairs[i]] : [pairs[i],pairs[i+1]];
      assert.match(id,ids);
      if (scores) assert.ok(Number.isSafeInteger(value));
      map.set(id,String(value));
    }
  }
  const descending = key => Array.from(data.get(key) ?? []).sort(([a,x],[b,y]) =>
    Number(y) - Number(x) || (a < b ? 1 : a > b ? -1 : 0));
  return {
    del(...keys) { for (const k of keys) data.delete(k); },
    set(key,value) { data.set(key,value); },
    get:key => data.get(key) ?? null,
    exists:key => Number(data.has(key)), // No weekly snapshots.
    zadd:(key,...pairs) => put(key,pairs,true),
    hset:(key,...pairs) => put(key,pairs,false),
    hget:lookup, hmget:(key,...ids) => ids.map(id => lookup(key,id)),
    zcard:key => data.get(key)?.size ?? 0,
    zscore:lookup,
    zrevrank(key,id) {
      const index = descending(key).findIndex(([name]) => name === id);
      return index < 0 ? null : index;
    },
    zrevrange(key,start,stop,mode) {
      assert.equal(mode,'WITHSCORES');
      assert.ok(start >= 0 && stop >= start);
      return descending(key).slice(start,stop+1).flat();
    },
  };
}

// Synthetic, preselected permanent non-bot query results. Respect both the
// skill cursor and the bestiary offset across the original 500-row batches.
function tables(profiles,types,bets) {
  const players = [], skills = [], bestiary = [], bosses = [];
  for (const {id,level,xp,levels,kills,damage = []} of profiles) {
    const playerId = member(id);
    const player = {id:playerId,username:'Pilot'+playerId,characterLevel:level,
      characterXp:BigInt(xp),isBot:false,activeTitle:null,account:{role:'player'}};
    players.push(player);
    types.forEach((skillType,i) => skills.push({
      id:playerId+'-'+String(i).padStart(2,'0'),playerId,player,skillType,level:levels[i],xp:0n,
    }));
    for (const count of kills) bestiary.push({playerId,player,kills:count});
    damage.forEach((totalDamage,i) => bosses.push({id:playerId+'-'+i,playerId,player,totalDamage}));
  }
  function table(rows) {
    return {findMany({take = Infinity,skip = 0,cursor}) {
      const index = cursor ? rows.findIndex(r => r.id === cursor.id) : 0;
      assert.ok(index >= 0);
      return rows.slice(index+skip,index+skip+take);
    }};
  }
  // The casino adds up the paid bets. PostgreSQL refuses a sum beyond 32 bits.
  function sums([sql]) {
    assert.equal(sql.trim().replace(/\s+/g,' '),'SELECT rb.player_id AS "playerId", '+
      'SUM(rb.amount)::int AS "totalWagered", COALESCE(SUM(rb.payout), 0)::int AS "totalPayout" '+
      'FROM roulette_bets rb WHERE rb.payout IS NOT NULL GROUP BY rb.player_id');
    const rows = new Map();
    for (const {playerId,amount,payout} of bets()) {
      if (payout === null) continue;
      const row = rows.get(playerId) ?? {playerId,totalWagered:0,totalPayout:0};
      row.totalWagered += amount;
      row.totalPayout += payout;
      rows.set(playerId,row);
    }
    for (const {totalWagered,totalPayout} of rows.values()) {
      if (Math.max(totalWagered,totalPayout) > 2_147_483_647) throw Object.assign(Error('integer out of range'),{code:'22003'});
    }
    return [...rows.values()];
  }
  const empty = {findMany:() => []};
  return {
    player:table(players), playerSkill:table(skills), playerBestiary:table(bestiary),
    season:empty, pvpRating:empty, bossParticipant:table(bosses), guild:empty, $queryRaw:sums,
  };
}

export async function fixture(profiles,game = fileURLToPath(new URL('../../game/',import.meta.url)),bets = () => []) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const cache = stub('export const redis = {};');
  const source = pinned(game,files,{
    '@pocketrealm/database':database, '@pocketrealm/shared':'shared',
    '@pocketrealm/shared/utils/titleDisplay':stub('export const resolveAchievementTitleDisplay = () => ({});'),
    '../redis':cache, '../middleware/errorHandler':errors,
    '../logger':stub('export const logger = {info(){}, warn({err}){throw err}, error({err}){throw err}};'),
    './crownService':stub('export const getCrownCountsForCategory = () => new Map();'),
    './leaderboardKeys':'keys', './leaderboardMeta':'meta', './paginatedFindMany':'pages',
  });
  try {
    const service = await import(source.urls.service);
    const {leaderboardKey} = await import(source.urls.keys);
    const {ALL_SKILLS} = await import(source.urls.player);
    const {LEADERBOARD_CONSTANTS} = await import(source.urls.shared);
    const {prisma} = await import(database);
    const {redis} = await import(cache);
    assert.equal(LEADERBOARD_CONSTANTS.PAGE_SIZE,25);
    assert.equal(ALL_SKILLS.length,15);
    assert.equal(ALL_SKILLS.at(-1),'jewelcrafting');
    const categories = service.getCategories().groups.flatMap(({name,categories}) =>
      categories.filter(c => name === 'Progression' || name === 'Skills' || c.slug === 'total_kills')
        .map(c => c.slug));
    assert.deepEqual(categories,['character_level','character_xp','total_skill_level',
      ...ALL_SKILLS.slice(0,-1).map(s => 'skill_'+s),'total_kills']);
    Object.assign(prisma,tables(profiles,ALL_SKILLS,bets));
    Object.assign(redis,memory());
    await service.refreshAllLeaderboards();
    assert.ok(redis.get(service.LEADERBOARD_LAST_REFRESH_KEY));

    function normalize({rank,playerId,score,username}) {
      assert.equal(username,'Pilot'+playerId);
      return [rank,Number(playerId.slice(1)),BigInt(score)];
    }
    return {
      categories,refresh:service.refreshAllLeaderboards,clear() { Object.assign(redis,memory()); },
      // Replace just the score set after the refresh tests. Eligibility is a
      // local policy supplied by the caller. Keep the original player metadata.
      seed(rows) {
        const key = leaderboardKey('character_xp');
        redis.del(key);
        if (rows.length) redis.zadd(key,...rows.flatMap(r => [Number(r.score),member(r.id)]));
      },
      async read(category,actor,around) {
        const board = await service.getLeaderboard(category,member(actor),around);
        return {count:board.totalPlayers,mine:board.myRank && normalize(board.myRank),
          rows:board.entries.map(normalize)};
      },
    };
  } finally {
    source.close();
  }
}
