// Redis stands still, Redis loses everything, a server dies. The laboratory does what `order` says.
import { KINDS, SITES, check, heard, leave, live, one, order, place, player, redis, sql, until, wait } from '../world.mjs'

const said = (me, site) => heard(me, site, 'chat:message').map(m => m.message)
const alive = site => fetch(SITES[site] + '/health/ready').then(r => r.ok, () => false)

export default async function () {
  const anna = await player('a', { name: 'Anna' }), bert = await player('b', { name: 'Bert' })
  const gamblers = []
  for (let i = 0; i < 4; i++) gamblers.push(await player(i % 2 ? 'b' : 'a', { name: 'Gambler' }))
  const say = (me, site, message) => me.socket[site]?.emit('chat:send', { channelType: 'world', channelId: 'world', message })
  const meet = async what => {
    // A message from each site must arrive on the other one. Nobody waits longer than 30 seconds for that.
    for (const [me, site] of [[anna, 'a'], [bert, 'b']]) if (!me.socket[site]?.connected) await live(me, site)
    const good = await until(async () => {
      const mark = what + ' ' + Date.now()
      say(anna, 'a', mark + ' a')
      say(bert, 'b', mark + ' b')
      await wait(2300)
      return [said(anna, 'a'), said(bert, 'b')].every(list => list.includes(mark + ' a') && list.includes(mark + ' b'))
    }, 30)
    check(what, Boolean(good), [said(anna, 'a').at(-1), said(bert, 'b').at(-1)])
  }
  // Everybody bets on both colours, so all of them get the stake back unless the number is 0.
  const bets = async () => {
    await until(async () => (await gamblers[0].ask('a', 'GET', '/casino/roulette/round')).json?.phase === 'betting', 30)
    const placed = []
    for (const me of gamblers) for (const color of ['red', 'black']) {
      placed.push(await me.ask(me.home, 'POST', '/casino/roulette/bet', { betType: color, betValue: color, amount: 100 }))
    }
    return placed.filter(reply => reply.status === 200).map(reply => reply.json.roundId)
  }
  const paid = async (what, rounds, seconds) => {
    const open = () => one('SELECT count(*)::int n, count(payout)::int done, coalesce(sum(payout),0)::int payout FROM roulette_bets WHERE round_id = ANY($1)', [...new Set(rounds)])
    await until(async () => {
      await gamblers[0].ask('a', 'GET', '/casino/roulette/round').catch(() => {})
      const row = await open()
      return row.n === row.done
    }, seconds)
    const row = await open(), { zero } = await one('SELECT bool_or(result=0) zero FROM roulette_rounds WHERE id = ANY($1)', [...new Set(rounds)])
    check(what, rounds.length > 0 && row.n === row.done && (zero || row.payout === 100 * row.n), { rounds: new Set(rounds).size, ...row, zero })
  }
  await meet('both sites hear each other before the faults')

  let rounds = await bets()
  await order('redis pause')
  const started = Date.now()
  const swap = await bert.ask('b', 'POST', '/casino/exchange', { turns: 50 }).catch(error => ({ status: String(error) }))
  if (KINDS.b === 'rattle') check('our server goes on without Redis', swap.status === 200 && Date.now() - started < 4000, [swap.status, Date.now() - started])
  await wait(15000)
  await order('redis unpause')
  await meet('both sites hear each other after Redis stood still')
  await paid('bets from before the standstill are paid once', rounds, 90)

  rounds = await bets()
  await order('redis restart')
  await meet('both sites hear each other after Redis lost everything')
  await paid('bets from before the loss are paid once', rounds, 100)

  // A server that died keeps its lock. The others wait until it runs out.
  const host = await player('a', { name: 'Host', role: 'admin' }), fighter = await player('b', { name: 'Fighter', zone: 'Forest Edge' })
  await sql("UPDATE world_events SET status='expired' WHERE status='active'")
  const mob = await one('SELECT id FROM mob_templates WHERE season_id IS NULL AND boss_base_hp IS NOT NULL ORDER BY level DESC LIMIT 1')
  const boss = (await host.ask('a', 'POST', '/admin/boss/spawn', { mobTemplateId: mob.id, zoneId: await place('Forest Edge') })).json.encounter.id
  await fighter.ask('b', 'POST', `/boss/${boss}/signup`, {})
  await redis.set('boss_resolve:' + boss, 'a server that died', 'EX', 30)
  await sql("UPDATE boss_encounters SET next_round_at=now() WHERE id=$1", boss)
  const from = Date.now(), round = () => one('SELECT round_number round FROM boss_encounters WHERE id=$1', boss)
  const played = await until(async () => {
    await Promise.all(['a', 'b'].map(site => fighter.ask(site, 'GET', '/boss/' + boss)))
    return (await round()).round === 1 && Date.now() - from
  }, 60)
  check('the round of a dead server is played when its lock has run out', played > 24000 && played < 45000, played)

  rounds = await bets()
  await order('b kill')
  const alone = await anna.ask('a', 'POST', '/casino/exchange', { turns: 50 })
  check('the other site goes on when a server dies', alone.status === 200, alone.status)
  await paid('bets at a dead server are paid once', rounds, 100)
  await order('b start')
  check('the dead server comes back', await until(() => alive('b'), 60), null)
  await meet('and hears the other site again')
  ;[anna, bert].forEach(leave)
}
