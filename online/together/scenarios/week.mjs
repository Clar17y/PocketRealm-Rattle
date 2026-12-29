// The weekly crowns in every order of the servers. A week passes by moving what they have saved to the Monday before.
import { createRequire } from 'node:module'
import { KINDS, check, one, player, redis, sql, until } from '../world.mjs'

const WEEK = 604800000
process.env.LOG_LEVEL = 'silent'
const { runWeeklyLeaderboardJob: job } = createRequire('/game/apps/api/')('./dist/jobs/weeklyLeaderboardJob.js')

export default async function () {
  const ours = Object.values(KINDS).includes('rattle')
  // 1 January 1970 was a Thursday.
  const monday = Math.floor((Date.now() - 4 * 86400000) / WEEK) * WEEK + 4 * 86400000
  const original = () => job(new Date(monday + 60000))
  const people = []
  for (let i = 0; i < 5; i++) people.push(await player('a', { name: 'Climber' }))
  const crowns = async () => (await sql(`SELECT p.username name, c.category, c.rank FROM player_crowns c JOIN players p ON p.id=c.player_id
    WHERE p.id = ANY($1) ORDER BY c.category, c.rank, 1`, people.map(me => me.id))).map(c => `${c.category} ${c.rank} ${c.name}`)
  const gain = (me, xp) => sql('UPDATE players SET character_xp=character_xp+$2 WHERE id=$1', me.id, xp)
  // Our server works once a minute. Its scores of this Monday become those of the last one, and this Monday comes again.
  const turned = () => sql(`WITH gone AS (DELETE FROM rattle.week_jobs), old AS (DELETE FROM rattle.week_scores WHERE monday < $1::bigint)
    UPDATE rattle.week_scores SET monday = monday - ${WEEK} WHERE monday = $1::bigint`, monday)
  const finished = () => until(async () => (await one('SELECT count(*)::int n, count(earned)::int done FROM rattle.week_jobs WHERE monday=$1::bigint', monday)), 90,
    row => row.n > 0 && row.n === row.done)

  const orders = ours ? ['the original first', 'our server first', 'both in the same moment'] : ['two originals in the same moment']
  for (const order of orders) {
    await redis.del(...await redis.keys('leaderboard:weekly_*'), 'none')
    await sql('DELETE FROM player_crowns')
    if (ours) {
      await sql('DELETE FROM rattle.week_jobs')
      await sql('DELETE FROM rattle.week_scores')
      await redis.set('leaderboard:weekly_job_ran:' + new Date(monday).toISOString().slice(0, 10), '1', 'EX', 600)
      if (!await finished()) throw Error('our server saved no start scores')
    }
    await redis.del(...await redis.keys('leaderboard:weekly_*'), 'none')
    await job(new Date(monday - WEEK + 60000))
    for (const [i, me] of people.entries()) if (i) await gain(me, 1000 * i)
    if (order === 'the original first' || !ours) await Promise.all([original(), original()])
    if (ours) {
      await turned()
      if (order === 'both in the same moment') await until(async () => (await one('SELECT count(*)::int n FROM rattle.week_jobs')).n, 90).then(original)
      if (!await finished()) throw Error('our server did not do the job of the week')
    }
    // Whoever comes later finds other winners, but no crown is left.
    await gain(people[0], 9000)
    await original()
    const got = await crowns()
    const want = ['character_level', 'character_xp'].flatMap(category => [4, 3, 2].map((i, rank) => `${category} ${rank + 1} ${people[i].username}`))
    check('the crowns of a week are given once: ' + order, got.join() === want.join(), got)
  }
}
