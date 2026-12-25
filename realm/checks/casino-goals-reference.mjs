// Node 24. The pinned casino again, now with the pinned statistics, achievements
// and rankings behind it. All of them work on the same tables in memory.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {stub} from '../../inventory/pinned.mjs';
import {files as badges} from './badge-reference.mjs';
import {casino,exportsFrom,files} from './casino-reference.mjs';
import {files as rankings,fixture} from './rank-reference.mjs';

const more = {prefixes:badges.prefixes,definitions:badges.definitions,stats:badges.stats,achievements:badges.service};
export const source_sha256 = createHash('sha256').update(JSON.stringify([files,more,rankings])).digest('hex');
export const TOTALS = ['peakGoldHeld','totalBetsPlaced','totalGoldWagered','totalTurnsExchanged'];

export async function parlor() {
  const c = await casino({files:more,names:{
    '@pocketrealm/shared':exportsFrom(files.shared,files.types,more.prefixes),
    '@pocketrealm/shared/constants/achievementDefinitions':'definitions','./gameConstants':'shared',
    './statsService':'stats','../services/statsService.js':'stats',
    './achievementService':'achievements','../services/achievementService.js':'achievements',
    './chatActivityService':stub('export const broadcastAchievementActivity = async () => {};'),
  }});
  // The place in the original list is the number that the native game uses.
  const catalogue = c.added.definitions.ALL_ACHIEVEMENTS.map((d,n) => ({...d,n}));
  const byId = new Map(catalogue.map(d => [d.id,d]));
  let counters, unlocked, logged;
  Object.assign(c.prisma,{
    playerStats:{
      findUnique:({where:{playerId}}) => ({...counters.get(playerId),peakGoldHeld:c.player(playerId).peak}),
      upsert({where:{playerId},create,update}) {
        const row = counters.get(playerId);
        if (row) for (const [key,{increment}] of Object.entries(update)) row[key] = (row[key] ?? 0)+increment;
        else counters.set(playerId,{...create});
      },
    },
    playerAchievement:{
      findMany:({where:{playerId}}) => unlocked.filter(row => row.playerId === playerId),
      createMany({data,skipDuplicates}) {
        assert.equal(skipDuplicates,true);
        unlocked.push(...data);
        return {count:data.length};
      },
    },
    activityLog:{createMany:({data}) => logged.push(...data)},
    playerCrown:{findMany:() => []},
    // Nothing outside the casino has happened to these players.
    $queryRaw({strings}) {
      const sql = strings.join('?');
      if (sql.includes('AS guild_level')) return [];
      assert.match(sql,/AS total_kills/);
      return [{highest_character_level:1,highest_skill_level:1}];
    },
  });
  const boards = await fixture(Array.from({length:64},(_,i) =>
    ({id:i+1,level:1,xp:0,levels:Array(15).fill(1),kills:[]})),undefined,() => c.db?.bets ?? []);
  return {
    c, boards, goals:catalogue.filter(d => d.category === 'casino'),
    // `counts` and `owned` are what somebody brings along from earlier.
    open(players) {
      counters = new Map(players.filter(p => p.counts).map(({id,counts}) =>
        [id,Object.fromEntries(TOTALS.slice(1).map((key,i) => [key,counts[i]]))]));
      unlocked = players.flatMap(({id,owned = []}) => owned.map(n => ({playerId:id,achievementId:catalogue[n].id})));
      logged = [];
      boards.clear();
      c.open(players.map(({counts,owned,...player}) => player));
    },
    totals:id => [c.player(id).peak,...TOTALS.slice(1).map(key => counters.get(id)?.[key] ?? 0)],
    owned:id => unlocked.filter(row => row.playerId === id).map(row => byId.get(row.achievementId).n).sort((a,b) => a-b),
    async request(id,path,body) {
      const old = unlocked.length, told = logged.length;
      c.calls.length = 0;
      const answer = await c.request(id,path,body);
      const fresh = unlocked.slice(old).map(row => [row.playerId,byId.get(row.achievementId)]);
      // Everybody hears about their own goals, also after a payment that somebody else's request caused.
      assert.deepEqual(answer.notices,fresh.map(([player,{id,title,category}]) =>
        [player,'achievement_unlocked',{id,title,category}]));
      assert.deepEqual(logged.slice(told).map(row => [row.playerId,row.result.achievementId]),
        fresh.map(([player,{id}]) => [player,id]));
      return {...answer,fresh:fresh.map(([player,{n}]) => [player,n])};
    },
  };
}
