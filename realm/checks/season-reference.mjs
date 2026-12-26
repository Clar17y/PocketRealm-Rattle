// Node 24. Run the pinned season, crown and weekly job code on stubs.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const api = 'apps/api/src/';
const files = {
  shared,
  crowns:[api+'services/crownService.ts','03fb82237f9c5cb754ce7aefd9cc12ebc954d4febb8a78f1f98bab33273663d2'],
  groups:[api+'services/crownCategories.ts','7f1ece172933d1fe1f7a6d760b3f92cfc630c773a85d956ef1c92d7a525b2f02'],
  collectors:[api+'services/crownLeaderboardService.ts','ba7d43eace45be4978b77dff4898a2ab2f3e2da80e419cec1e7002ddab6f5e47'],
  job:[api+'jobs/weeklyLeaderboardJob.ts','6f57fa93edb3d1ddb7265e51d425594499e6f2e1c46c296a7fa2ee4fa82443be'],
  schedule:[api+'jobs/weeklyLeaderboardSchedule.ts','ced7f3fac1587eb44abd9dda8796c141b8cca159ad8122f4c8d226bfe4cf4fe9'],
  guard:[api+'middleware/seasonGuard.ts','2bc937fcdfdc623ac2610a5509513d96c29a141bb293c47a4ab366bd59974677'],
  lifecycle:[api+'services/seasonLifecycleService.ts','c2ea08e248898fc7521fd6af01f0fb1ab0f0565557c4629f38f86cf1de91662d'],
  bootstrap:[api+'services/seasonBootstrapService.ts','7b438018b7e723e179698a8b43f5b443ddc93a3dbcde8cec7750d935aa0e4a96'],
  merge:[api+'services/seasonMergeService.ts','f6771bd47f276fdf235a5311e497fb5d25bbfc5e4e09e138e87d9645e30f918e'],
  rewards:[api+'services/seasonRewardService.ts','3fa1da8e914e24525dd205aa0fe19e8f41c8751883182fc2869f35410d05d498'],
  admin:[api+'services/admin/seasonAdminService.ts','f53f630a560eac9964d1db8d219f25ae126ca794998cb6547fc16b1d378ff420'],
  keys:[api+'services/leaderboardKeys.ts','121abfc2297b4c37223d4a80bdae40d2eda644fe94a04c1d9a87748ebf1a4169'],
  meta:[api+'services/leaderboardMeta.ts','b7874f6890061e4fdf1ceba1797d860d8f67b8f0944f3a6ae4fe6aeee0070082'],
  pages:[api+'services/paginatedFindMany.ts','ec0d3ca44a63aca7379e3e3d6e9e292e94c9e125f2a24485ca269925da59c3dd'],
  schema:['packages/database/prisma/schema.prisma','aec080f26a3761471e8ba7dd9cc4d651c109236c935410bf7e59c33bda5345f5'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');
export const member = id => 'P' + String(id).padStart(2,'0');
const number = key => Number(key.slice(1));

// Sorted sets as Redis orders them: score, then member bytes, both descending.
function memory() {
  const data = new Map();
  const descending = key => Array.from(data.get(key) ?? []).sort(([a,x],[b,y]) =>
    y - x || (a < b ? 1 : a > b ? -1 : 0));
  return {
    clear() { data.clear(); },
    put(key,rows) { data.set(key,new Map(rows)); },
    get:key => data.get(key) ?? null,
    set(key,value) { data.set(key,value); return 'OK'; },
    del(key) { data.delete(key); },
    eval() {},
    zrevrange(key,start,stop,mode) {
      assert.equal(mode,'WITHSCORES');
      assert.ok(start >= 0 && stop >= start);
      return descending(key).slice(start,stop+1).flatMap(([id,score]) => [id,String(score)]);
    },
    pipeline() {
      const calls = [];
      return {hget() { calls.push(null); }, exec:() => calls.map(() => [null,null])};
    },
    hget:() => null,
  };
}

// The column types decide which sums the original can store.
function columns(game) {
  const text = execFileSync('git',['-C',game,'show',revision+':'+files.schema[0]],{encoding:'utf8',maxBuffer:1 << 26});
  const type = (model,field) => text.split('model '+model+' {\n')[1].split('\n}')[0]
    .match(new RegExp('^  '+field+'\\s+(\\w+)\\s','m'))[1];
  assert.deepEqual([['Player','gold'],['Player','characterXp'],['PlayerSkill','xp'],['PlayerBestiary','kills'],
    ['PlayerBestiaryPrefix','kills']].map(([model,field]) => type(model,field)),['Int','BigInt','BigInt','Int','Int']);
}
// A statement whose result does not fit an Int column fails.
function int4(value) {
  if (!Number.isInteger(value) || Math.abs(value) > 2147483647) throw Error('Unable to fit integer value into an INT4');
  return value;
}

const nothing = {findFirst:() => null, findMany:() => [], createMany:() => ({count:0})};

export async function fixture(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const cache = stub('export const redis = {};');
  const quiet = stub('export const logger = {info(){}, debug(){}, warn({err}){throw err}, error({err}){throw err}};');
  const levels = stub('export const levelFromXp = xp => globalThis.seasonLevel(xp), characterLevelFromXp = levelFromXp;');
  columns(game);
  const source = pinned(game,files,{
    '@pocketrealm/database':database, '@pocketrealm/shared':'shared', '@pocketrealm/game-engine':levels,
    '@pocketrealm/shared/utils/titleDisplay':stub('export const resolveAchievementTitleDisplay = () => ({});'),
    express:stub(''), '../redis':cache, '../logger':quiet,
    './errorHandler':errors, '../middleware/errorHandler':errors, '../../middleware/errorHandler':errors,
    '../socket':stub('export const getIo = () => null;'),
    '../services/systemMessageService':stub('export const emitSystemMessage = () => {};'),
    './achievementService':stub('export const checkAchievements = async () => [];'),
    './leaderboardService':stub('export const getCategories = () => ({groups:[]}), refreshAllLeaderboards = () => {};'),
    '../services/leaderboardService':stub('export const getCategories = () => ({groups:[]}), refreshAllLeaderboards = () => {};'),
    './seasonCacheService':stub('export const refreshSeasonCache = () => {};'),
    './adminAuditService':stub('export const adminAudit = () => {};'),
    './crownService':'crowns', '../services/crownService':'crowns', './crownCategories':'groups',
    './crownLeaderboardService':'collectors', '../services/crownLeaderboardService':'collectors',
    './leaderboardKeys':'keys', '../services/leaderboardKeys':'keys', './leaderboardMeta':'meta',
    './paginatedFindMany':'pages', '../services/paginatedFindMany':'pages',
    './weeklyLeaderboardJob':'job', '../seasonBootstrapService':'bootstrap', '../seasonMergeService':'merge',
    '../seasonRewardService':'rewards', '../seasonLifecycleService':'lifecycle',
  });
  try {
    const crowns = await import(source.urls.crowns);
    const {crownGroupForCategory} = await import(source.urls.groups);
    const collectors = await import(source.urls.collectors);
    const job = await import(source.urls.job);
    const schedule = await import(source.urls.schedule);
    const {requireActiveSeason} = await import(source.urls.guard);
    const lifecycle = await import(source.urls.lifecycle);
    const {bootstrapSeason} = await import(source.urls.bootstrap);
    const merge = await import(source.urls.merge);
    const admin = await import(source.urls.admin);
    const keys = await import(source.urls.keys);
    const {CROWN_CONSTANTS, CACHED_SEASON_STATUSES, SEASON_STATUSES, LEADERBOARD_CONSTANTS} = await import(source.urls.shared);
    const {prisma} = await import(database);
    const {redis} = await import(cache);
    Object.assign(redis,memory());
    const groupNames = Object.keys(CROWN_CONSTANTS.CATEGORY_GROUPS);
    const slugs = Object.values(CROWN_CONSTANTS.CATEGORY_GROUPS).flat();
    const states = [SEASON_STATUSES.UPCOMING,SEASON_STATUSES.ACTIVE,SEASON_STATUSES.ENDED,SEASON_STATUSES.ARCHIVED];
    assert.equal(slugs.length,25);
    assert.equal(new Set(slugs).size,25);
    assert.deepEqual([CROWN_CONSTANTS.MIN_DELTA,CROWN_CONSTANTS.MAX_CROWNS_PER_CATEGORY,LEADERBOARD_CONSTANTS.PAGE_SIZE,
      LEADERBOARD_CONSTANTS.WEEKLY_SNAPSHOT_MARKER_TTL_SECONDS],[1,5,25,1209600]);

    async function refused(run) {
      try { await run(); return 'OK'; } catch (error) {
        assert.ok(error.code,error.stack);
        return 'ERR\t'+error.code;
      }
    }
    // One season `s` with the stated status. Another active one may exist.
    function world(status,prepared,other) {
      const season = {id:'s',name:'S',status:states[status]};
      const content = {findFirst:() => prepared ? {id:'x'} : null, findMany:() => [], createMany:() => ({count:0})};
      const tx = {
        season:{
          findUniqueOrThrow:() => season,
          findFirst:() => other ? {id:'t'} : season.status === 'active' ? {id:'s'} : null,
          update:({data}) => Object.assign(season,data),
        },
        zone:content, itemTemplate:content, mobTemplate:content, craftingRecipe:content,
        mobFamilyMember:content, zoneMobFamily:content, dropTable:content, chestDropTable:content,
        resourceNode:content, zoneConnection:nothing, worldEvent:{updateMany:() => {}},
      };
      Object.assign(prisma,tx,{$transaction:run => run(tx)});
      return season;
    }

    return {
      slugs,
      category(c) {
        const slug = slugs[c];
        if (!slug) return [7,0];
        return [groupNames.indexOf(crownGroupForCategory(slug)),+CROWN_CONSTANTS.XP_BASED_CATEGORIES.includes(slug)];
      },
      // The delta set of one category, read and ranked as the award does.
      async win(rows) {
        redis.clear();
        redis.put(keys.leaderboardWeeklyDeltaKey('total_kills',null),rows.map(([id,gain]) => [member(id),gain]));
        prisma.playerCrown = {createManyAndReturn:({data}) => data};
        const week = new Date(Date.UTC(2026,3,20));
        const won = await crowns.awardCrownsForCategory('total_kills',week,null);
        const direct = crowns.computeCrownWinners(redis.zrevrange(keys.leaderboardWeeklyDeltaKey('total_kills',null),0,499,'WITHSCORES')
          .reduce((out,x,i,all) => i % 2 ? out : [...out,{playerId:x,score:Number(all[i+1]),isBot:false}],[]));
        assert.deepEqual(won,direct);
        return won.map(w => [number(w.playerId),w.rank]);
      },
      week(now) {
        const date = new Date(now);
        const monday = keys.leaderboardUtcMondayFor(date);
        const previous = new Date(monday);
        previous.setUTCDate(previous.getUTCDate() - 7);
        assert.equal(keys.leaderboardWeekKeyFor(date),monday.toISOString().slice(0,10));
        return [monday.getTime(),previous.getTime(),+job.isWeeklyLeaderboardWindow(date),
          schedule.msUntilNextWeeklyLeaderboardWindow(date),
          schedule.msUntilNextWeeklyLeaderboardWindow(date,{includeCurrentWindow:false})];
      },
      order:(a,b) => Math.sign(a.localeCompare(b)),
      // Crown rows of named characters, then the page a viewer is served.
      async collect(names,rows,viewer,limit,around) {
        redis.clear();
        const table = rows.map(([id,category,rank],i) => ({id:'c'+String(i).padStart(5,'0'),playerId:member(id),
          category:slugs[category],rank,player:{username:names[id-1],characterLevel:1,isBot:false,activeTitle:null}}));
        prisma.playerCrown = {findMany({take,skip = 0,cursor}) {
          const index = cursor ? table.findIndex(r => r.id === cursor.id) : 0;
          return table.slice(index+skip,index+skip+take);
        }};
        const board = await collectors.getCrownCollectorLeaderboard(viewer ? member(viewer) : undefined,around,limit);
        return {count:board.totalPlayers,mine:board.myRank?.rank ?? 0,
          rows:board.entries.map(e => [e.rank,names.indexOf(e.username)+1,
            e.topGroups.map(g => groupNames.indexOf(g.group)+'='+g.count).join(',')])};
      },
      guard(seasonal,status) {
        const cached = CACHED_SEASON_STATUSES.includes(states[status]);
        const req = {player:{seasonId:seasonal ? 's' : null},season:seasonal && cached ? {status:states[status]} : undefined};
        return refused(() => requireActiveSeason(req,null,() => {}));
      },
      prepare(status,prepared) { world(status,prepared,false); return refused(() => bootstrapSeason('s')); },
      async activate(status,prepared,other) {
        const season = world(status,prepared,other);
        const reply = await refused(() => lifecycle.activateSeason('s'));
        assert.equal(season.status,reply === 'OK' ? 'active' : states[status]);
        return reply;
      },
      async end(status) {
        const season = world(status,true,false);
        const reply = await refused(() => lifecycle.endSeason('s'));
        assert.equal(season.status,reply === 'OK' ? 'ended' : states[status]);
        return reply;
      },
      settle(status) {
        world(status,true,false);
        Object.assign(prisma,{seasonRewardTier:nothing});
        return refused(() => admin.evaluateAdminSeasonRewards('a','s'));
      },
      // Positions a reward tier takes from the final board.
      async tier(count,first,last) {
        world(2,true,false);
        redis.clear();
        redis.put(keys.leaderboardKey('total_kills','s'),Array.from({length:count},(_,i) => [member(i+1),i+1]));
        const seen = [];
        Object.assign(prisma,{
          seasonRewardTier:{findMany:() => [{category:'total_kills',minRank:first,maxRank:last,rewards:{}}]},
          player:{findUnique:({where}) => ({accountId:where.id,username:where.id}), findFirst:() => null},
          hallOfFameEntry:{upsert:({create}) => seen.push([create.rank,number(create.username)])},
          seasonArchive:{findUnique:() => null, updateMany:() => {}},
        });
        const {entries} = await admin.evaluateAdminSeasonRewards('a','s');
        assert.deepEqual(seen,Array.from({length:entries},(_,i) => [first+i,count-first+1-i]));
        return entries;
      },
      // One seasonal character folded into a permanent one.
      async merge({xp,level,spare,earned,reached,gold,purse,skill,trained,badge,other,killed,slain}) {
        globalThis.seasonLevel = () => reached;
        const change = {gold:purse,characterXp:BigInt(xp),characterLevel:level,attributePoints:spare};
        let skillXp = BigInt(skill), held = badge && {...badge}, kills = killed;
        const tx = {
          player:{
            findUniqueOrThrow:({where}) => where.id === 'S'
              ? {gold,characterXp:BigInt(earned)}
              : {characterXp:BigInt(xp),characterLevel:level,attributePoints:spare},
            update({data}) {
              for (const [key,value] of Object.entries(data)) {
                if (value === undefined) continue;
                change[key] = value?.increment === undefined ? value : int4(change[key] + value.increment);
              }
            },
          },
          item:{findMany:() => [], updateMany:() => {}, deleteMany:() => ({count:0})},
          playerSkill:{
            findMany:({where}) => [{skillType:'melee',xp:BigInt(where.playerId === 'S' ? trained : skill)}],
            upsert({update}) { skillXp = update.xp; },
          },
          playerAchievement:{
            findMany:() => other ? [{achievementId:'a',unlockedAt:new Date(other.at),rewardClaimed:other.claimed}] : [],
            findUnique:() => held && {unlockedAt:new Date(held.at),rewardClaimed:held.claimed},
            create({data}) { held = {at:data.unlockedAt.getTime(),claimed:data.rewardClaimed}; },
            update({data}) { held = {at:data.unlockedAt.getTime(),claimed:data.rewardClaimed}; },
          },
          playerCrown:nothing,
          playerBestiary:{
            findMany:() => [{mobTemplateId:'m',kills:slain,firstEncounteredAt:new Date(0)}],
            findUnique:() => ({kills,firstEncounteredAt:new Date(0)}),
            update({data}) { kills = int4(kills + data.kills.increment); },
          },
          playerBestiaryPrefix:nothing, playerRecipe:nothing, playerZoneDiscovery:nothing,
        };
        Object.assign(prisma,{$transaction:run => run(tx)});
        const log = await merge.mergeSeasonalPlayer('S','P','s');
        assert.equal(log.gold.amount,gold);
        assert.equal(log.characterXp.amount,earned);
        return {xp:change.characterXp,level:change.characterLevel,points:change.attributePoints,
          gold:change.gold,skill:skillXp,badge:held,kills};
      },
      // The whole run. A purse of null means no permanent character. A failed
      // member keeps both characters because its transaction is undone.
      async settleAll(status,rows) {
        const season = world(status,true,false);
        globalThis.seasonLevel = () => 1;
        let players = new Map();
        rows.forEach(({gold,purse},i) => {
          const base = {accountId:'a'+i,isBot:false,characterXp:0n,characterLevel:1,attributePoints:0};
          players.set('S'+i,{...base,id:'S'+i,seasonId:'s',gold,username:'n'+i,attributes:{},skills:[],stats:null});
          if (purse !== null) players.set('P'+i,{...base,id:'P'+i,seasonId:null,gold:purse});
        });
        const matches = where => Array.from(players.values()).filter(p => Object.entries(where).every(([k,v]) => p[k] === v));
        const archived = new Set(), empty = {findMany:() => []};
        const tx = {
          player:{
            findMany:({where}) => matches(where), findFirst:({where}) => matches(where)[0] ?? null,
            findUniqueOrThrow:({where}) => matches(where)[0],
            update({where,data}) { const p = matches(where)[0]; p.gold = int4(p.gold + data.gold.increment); },
            delete:({where}) => players.delete(where.id),
          },
          season:{findUniqueOrThrow:() => season, update:({data}) => Object.assign(season,data)},
          seasonArchive:{upsert:({where}) => archived.add(where.accountId_seasonId.accountId), update:() => {}},
          account:{updateMany:() => {}}, guild:{deleteMany:() => {}}, combatTemplate:empty,
          item:{findMany:() => [], deleteMany:() => ({count:0})}, playerSkill:empty, playerAchievement:empty,
          playerCrown:nothing, playerBestiary:empty, playerBestiaryPrefix:empty, playerRecipe:empty, playerZoneDiscovery:empty,
        };
        Object.assign(prisma,tx,{async $transaction(run) {
          const before = structuredClone(players);
          try { return await run(tx); } catch (error) { players = before; throw error; }
        }});
        const {merged,errors} = await merge.runSeasonMerge('s');
        return {merged,failed:errors.length,status:states.indexOf(season.status),
          gold:rows.map((_,i) => players.get('P'+i)?.gold ?? null),left:rows.map((_,i) => players.has('S'+i))};
      },
    };
  } finally {
    source.close();
  }
}
