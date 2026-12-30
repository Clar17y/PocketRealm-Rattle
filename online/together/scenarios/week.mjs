// The weekly crowns on several Mondays in a row. A week passes by moving what the servers have saved into the past.
// The original does its job only in the first two minutes of a real Monday, so the scene runs that job of the original itself.
import { createRequire } from 'node:module'
import { KINDS, check, one, order, player, ready, redis, sql, until, wait } from '../world.mjs'

const WEEK = 604800000, DAY = 86400000
process.env.LOG_LEVEL = 'silent'
const { runWeeklyLeaderboardJob: job } = createRequire('/game/apps/api/')('./dist/jobs/weeklyLeaderboardJob.js')

export default async function () {
  const ours = Object.keys(KINDS).filter(site => KINDS[site] === 'rattle'), us = ours.length > 1 ? 'our two servers' : 'our server'
  // 1 January 1970 was a Thursday.
  const now = Date.now()
  // Leave time for the restarts before rollover and let the real Monday job finish before moving scores.
  let monday = Math.floor((now - 4 * DAY) / WEEK) * WEEK + 4 * DAY
  if (monday + WEEK - now < 15 * 60000) monday += WEEK
  if (now < monday + 901000) await wait(monday + 901000 - now)
  const name = new Date(monday).toISOString().slice(0, 10)
  const RAN = 'leaderboard:weekly_job_ran:' + name, LOCK = 'leaderboard:weekly_job_lock:' + name, MARK = 'leaderboard:weekly_snapshot:permanent'
  const original = () => job(new Date(monday + 60000))
  const people = []
  for (let i = 0; i < 5; i++) people.push(await player('a', { name: 'Climber' }))
  const gain = (me, xp) => sql('UPDATE players SET character_xp=character_xp+$2 WHERE id=$1', me.id, xp)

  // The crowns of every week, the last one first, and what they have to be.
  const crowns = async () => {
    const weeks = {}
    for (const c of await sql(`SELECT c.week_start::text week, p.username name, c.category, c.rank FROM player_crowns c JOIN players p ON p.id=c.player_id
      WHERE p.id = ANY($1) ORDER BY c.week_start DESC, c.category, c.rank, 2`, people.map(me => me.id))) (weeks[c.week] ??= []).push(`${c.category} ${c.rank} ${c.name}`)
    return Object.values(weeks).map(String)
  }
  const want = []
  const right = seen => seen.join(';') === want.join(';')

  // A week ends. Four people have gained something, each week in another order. Older crowns move out of the way of the new ones.
  let week = 0
  const passes = async () => {
    week++
    await redis.del(RAN)
    await sql(`UPDATE player_crowns SET week_start = week_start - ${70 * (20 - week)} * INTERVAL '1 day'
      WHERE week_start >= TIMESTAMP 'epoch' + ${(monday - WEEK) / DAY} * INTERVAL '1 day'`)
    const gains = [1, 2, 3, 4].map(i => [1000 * ((i + week) % 4 + 1), people[i]])
    for (const [xp, me] of gains) await gain(me, xp)
    const best = gains.sort(([a], [b]) => b - a).slice(0, 3)
    want.unshift(['character_level', 'character_xp'].flatMap(category => best.map(([, me], rank) => `${category} ${rank + 1} ${me.username}`)).join())
  }
  // The scores that our servers have saved on this Monday become those of the last one, and this Monday comes again.
  const turned = async () => {
    await sql('DELETE FROM rattle.week_scores WHERE monday < $1::bigint', monday)
    await sql(`WITH gone AS (DELETE FROM rattle.week_jobs), crowns AS (DELETE FROM rattle.cooldowns WHERE subject LIKE 'awards:crowns%')
      UPDATE rattle.week_scores SET monday = monday - ${WEEK} WHERE monday = $1::bigint`, monday)
  }
  // Our server looks at the week as soon as it starts, and then once a minute.
  const restart = async site => {
    await order(site + ' restart')
    await ready()
  }
  const work = async () => {
    for (const site of ours) await restart(site)
    const done = await until(() => one('SELECT count(*)::int n, count(earned)::int done FROM rattle.week_jobs WHERE monday=$1::bigint', monday), 90,
      row => row.n > 0 && row.n === row.done)
    if (!done) throw Error(us + ' did not do the job of the week')
  }

  await redis.del(...await redis.keys('leaderboard:weekly_*'), 'none')
  await sql('DELETE FROM player_crowns')
  if (ours.length) {
    await redis.set(RAN, '1', 'EX', 600)
    await sql('DELETE FROM rattle.week_jobs')
    await sql('DELETE FROM rattle.week_scores')
    await work()
  }
  await job(new Date(monday - WEEK + 60000))

  // The crowns that it reports are the ones that it has judged.
  const judged = async (what, also = true) => {
    const now = await crowns()
    check(what, also && right(now), now)
  }
  await passes()
  await Promise.all([original(), original()])
  const first = await crowns()
  // Whoever comes later finds another winner, but no crown is left.
  await gain(people[0], 9000)
  if (!ours.length) {
    await original()
    await judged('crowns once: two jobs of the original in the same moment', right(first))
    return
  }
  await turned()
  await work()
  await judged(`crowns once: the job of the original first, then ${us}`, right(first))
  await gain(people[0], -9000)

  // Somebody else holds the lock. The scene hears how each of our servers asks for it.
  await redis.set(LOCK, '1', 'EX', 600)
  await passes()
  const before = await crowns(), ear = await redis.monitor()
  let asked = 0
  ear.on('monitor', (time, [verb, key]) => { if (verb.toUpperCase() === 'SET' && key === LOCK) asked++ })
  await turned()
  const tries = []
  for (const site of ours) {
    const known = asked
    await restart(site)
    tries.push(await until(() => asked > known, 90))
  }
  ear.disconnect()
  // A server that did not respect the lock would write its crowns only now.
  await wait(1000)
  await original()
  const { n: pieces } = await one('SELECT count(*)::int n FROM rattle.week_jobs')
  const during = await crowns()
  check(`no crowns from ${us} or the job of the original while somebody else holds the lock of the week`,
    tries.every(Boolean) && !pieces && during.join(';') === before.join(';') && await redis.exists(MARK), { tries, pieces, crowns: during.length })
  await redis.del(LOCK)
  await work()
  await gain(people[0], 9000)
  await original()
  await judged(`crowns once: ${us} first, then the job of the original`)
  await gain(people[0], -9000)

  await passes()
  await turned()
  await work()
  await judged(`crowns once: ${us} alone, and the marks of the original are gone`, !await redis.exists(MARK))

  // The original has missed that Monday. Now it is the first one again, but without marks it gives no crowns.
  await passes()
  await original()
  const without = await crowns()
  await turned()
  await work()
  check(`crowns once on the next Monday: the job of the original first, but without marks, then ${us}`,
    without.length === want.length - 1 && right(await crowns()) && await redis.exists(MARK), { original: want.length - without.length ? 'none' : 'some', crowns: await crowns() })

  await passes()
  await original()
  const again = await crowns()
  await turned()
  await work()
  await judged('crowns once on the Monday after that: the job of the original has its marks again', right(again))
}
