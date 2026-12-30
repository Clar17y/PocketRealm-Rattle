// Redis stands still, Redis loses everything, a server dies. The laboratory does what `order` says.
import { KINDS, PASSWORD, alive, boss, check, gold, heard, http, leave, live, one, order, player, redis, sql, until, wait } from '../world.mjs'
import { pays } from './wheel.mjs'

const said = (me, site) => heard(me, site, 'chat:message').map(m => m.message)

export default async function () {
  const anna = await player('a', { name: 'Anna' }), bert = await player('b', { name: 'Bert' })
  // Each player risks 200. Red and black balance across the table, but every draw must move every wallet.
  const red = [80, 90, 110, 120], gamblers = []
  for (let i = 0; i < red.length; i++) gamblers.push(await player(i % 2 ? 'b' : 'a', { name: 'Gambler' }))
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
  // An original that stops between its two commands leaves a count without an end. Our server gives it one.
  for (const site of Object.keys(KINDS).filter(site => KINDS[site] === 'rattle')) {
    const key = 'login:lockout:' + anna.account, seen = []
    for (const password of [PASSWORD, 'Wrong-Only-4567']) {
      await redis.set(key, 5)
      const { status } = await http(site, 'POST', '/auth/login', { email: anna.email, password })
      seen.push(status, await redis.ttl(key))
    }
    await redis.del(key)
    check(`a count of failed sign-ins without an end gets one at site ${site}`,
      seen[0] === 423 && seen[2] === 401 && [seen[1], seen[3]].every(ttl => ttl > 890 && ttl <= 900), seen)
  }

  const wallets = () => Promise.all(gamblers.map(me => gold([me])))
  const atFirst = await wallets()
  // The accepted bets of a stage. Every site that is alive must have at least one, or the stage shows nothing about it.
  const accepted = []
  let stage = {}
  const bets = async () => {
    stage = { a: 0, b: 0 }
    await until(async () => (await gamblers[0].ask('a', 'GET', '/casino/roulette/round')).json?.phase === 'betting', 30)
    for (const [i, me] of gamblers.entries()) for (const color of ['red', 'black']) {
      const amount = color === 'red' ? red[i] : 200 - red[i]
      const { status, json } = await me.ask(me.home, 'POST', '/casino/roulette/bet', { betType: color, betValue: color, amount })
      if (status !== 200) continue
      accepted.push({ player: me.id, round: json.roundId, kind: color, value: color, amount })
      stage[me.home]++
    }
  }
  // The gold decides. A second draw would write over the payouts of the first one, but its gold would come on top.
  // Each check counts all bets since the beginning, so it also sees a round before that somebody has paid again.
  const paid = async (what, seconds) => {
    const all = () => sql(`SELECT b.player_id player, b.round_id round, b.bet_type kind, b.bet_value value, b.amount, b.payout, r.result
      FROM roulette_bets b JOIN roulette_rounds r ON r.id=b.round_id WHERE b.player_id = ANY($1)`, gamblers.map(me => me.id))
    await until(async () => {
      await gamblers[0].ask('a', 'GET', '/casino/roulette/round').catch(() => {})
      return (await all()).every(bet => bet.payout !== null)
    }, seconds)
    const rows = await all(), owed = bet => bet.amount * pays([bet.kind, bet.value], bet.result)
    const tickets = bets => bets.map(b => [b.player, b.round, b.kind, b.value, b.amount].join(':')).sort().join()
    const matched = tickets(rows) === tickets(accepted)
    const due = gamblers.map(me => rows.filter(b => b.player === me.id).reduce((sum, bet) => sum + owed(bet) - bet.amount, 0))
    const gained = (await wallets()).map((balance, i) => balance - atFirst[i])
    check(what, Object.values(stage).every(bets => bets > 0) && matched
      && rows.every(bet => bet.result !== null && bet.payout === owed(bet)) && gained.every((amount, i) => amount === due[i]),
      { stage, bets: rows.length, matched, results: [...new Set(rows.map(bet => bet.result))], due, gained })
  }
  await meet('both sites hear each other before the faults')

  await bets()
  await order('redis pause')
  const started = Date.now()
  const swap = await bert.ask('b', 'POST', '/casino/exchange', { turns: 50 }).catch(error => ({ status: String(error) }))
  if (KINDS.b === 'rattle') check('our server goes on without Redis', swap.status === 200 && Date.now() - started < 4000, [swap.status, Date.now() - started])
  await wait(15000)
  await order('redis unpause')
  await meet('both sites hear each other after Redis stood still')
  await paid('bets from before the standstill are paid once', 90)

  await bets()
  await order('redis restart')
  await meet('both sites hear each other after Redis lost everything')
  await paid('bets from before the loss are paid once', 100)

  // A server that died keeps its lock. The others wait until it runs out.
  const host = await player('a', { name: 'Host', role: 'admin' }), fighter = await player('b', { name: 'Fighter', zone: 'Forest Edge' })
  const enemy = await boss(host)
  await fighter.ask('b', 'POST', `/boss/${enemy}/signup`, {})
  await redis.set('boss_resolve:' + enemy, 'a server that died', 'EX', 30)
  await sql("UPDATE boss_encounters SET next_round_at=now() WHERE id=$1", enemy)
  const from = Date.now(), round = () => one('SELECT round_number round FROM boss_encounters WHERE id=$1', enemy)
  const played = await until(async () => {
    await Promise.all(['a', 'b'].map(site => fighter.ask(site, 'GET', '/boss/' + enemy)))
    return (await round()).round === 1 && Date.now() - from
  }, 60)
  check('the round of a dead server is played when its lock has run out', played > 24000 && played < 45000, played)

  await bets()
  await order('b kill')
  const alone = await anna.ask('a', 'POST', '/casino/exchange', { turns: 50 })
  check('the other site goes on when a server dies', alone.status === 200, alone.status)
  await paid('bets at a dead server are paid once', 100)
  await order('b start')
  check('the dead server comes back', await until(() => alive('b'), 60), null)
  await meet('and hears the other site again')
  await paid('nobody has paid a round again until the end', 1)
  ;[anna, bert].forEach(leave)
}
