// Three rounds at the wheel with players of both sites. Whoever bets the same on red and on black gets the stake back,
// so a round that is paid twice shows at once.
import { KINDS, both, check, gold, heard, leave, live, one, player, redis, sql, until, wait } from '../world.mjs'

const red = new Set([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36])
const STAKES = [['red', 'red', 100], ['black', 'black', 100], ['straight', '7', 10]]
/** How many times its stake a bet gets back. */
export const pays = ([kind, value], result) => kind === 'straight' ? (Number(value) === result ? 36 : 0) : result && (kind === 'red') === red.has(result) ? 2 : 0

export default async function () {
  const people = []
  for (let i = 0; i < 6; i++) people.push(await player(i % 2 ? 'b' : 'a', { name: 'Gambler' }))
  for (const me of people) {
    await live(me, me.home)
    me.socket[me.home].emit('chat:join-casino')
  }
  await wait(300)
  const round = site => people[0].ask(site, 'GET', '/casino/roulette/round').then(r => r.json)
  const seen = []
  for (let turn = 0; turn < 3; turn++) {
    // One site opens the round alone. Two openers at the same instant are the original's own weakness.
    await until(async () => (await round('a')).phase === 'betting', 20)
    const views = await both(round)
    const bets = []
    for (const me of people) for (const [betType, betValue, amount] of STAKES) {
      bets.push((await me.ask(me.home, 'POST', '/casino/roulette/bet', { betType, betValue, amount })).status)
    }
    const before = await gold(people)
    // Both sites are asked again and again while the round ends. In the second round only site a is asked when the draw is due,
    // in the third one only site b, so each of them draws, unless the clock of our server is faster.
    const due = Date.parse(views[0].startedAt) + 60000
    while (Date.now() < due + 3000) {
      const near = turn && Math.abs(Date.now() - due) < 700, sites = near ? ['ab'[turn - 1]] : ['a', 'b']
      await Promise.all([...sites, ...sites].map(round))
      await wait(150)
    }
    const after = await gold(people)
    const row = await one('SELECT result FROM roulette_rounds WHERE id=$1', views[0].roundId)
    const paid = await one('SELECT count(*)::int bets, coalesce(sum(payout),0)::int payout FROM roulette_bets WHERE round_id=$1', views[0].roundId)
    const owed = people.length * STAKES.reduce((sum, stake) => sum + stake[2] * pays(stake, row.result), 0)
    seen.push({ round: views[0].roundId, same: views[0].roundId === views[1].roundId, bets: bets.filter(status => status === 200).length, ...row, inRound: paid.bets, payout: paid.payout, due: owed, gained: after - before })
  }
  check('both sites show the same round', seen.every(r => r.same), seen.map(r => r.same))
  check('every bet of both sites is in this round', seen.every(r => r.bets === 18 && r.inRound === 18), seen.map(r => [r.bets, r.inRound]))
  check('the round is paid once and correctly', seen.every(r => r.result !== null && r.payout === r.due && r.gained === r.due), seen)
  const results = people.map(me => heard(me, me.home, 'casino:result').map(r => r.result))
  check('everybody hears every result once', results.every(list => list.join() === seen.map(r => r.result).join()), results)
  // An original can announce any phase twice. Two servers of ours can do that only with "result". The first round may have begun
  // before the players came. Only a result has a number, and the original leaves out a field that it does not know.
  const ours = Object.values(KINDS).every(kind => kind === 'rattle')
  const phases = people.map(me => seen.map(r => {
    const told = heard(me, me.home, 'casino:phase').filter(p => p.roundId === r.round), names = told.map(p => p.phase)
    return { all: names.join(' '), names: [...new Set(names)].join(' '), right: told.every(p => p.phase === 'result' ? p.result === r.result : !('result' in p)) }
  }))
  check('everybody hears every change of the phase' + (ours ? ', and only the result can come twice' : ''),
    phases.every(list => list.every(({ all, names, right }, i) => right && (names === 'betting spinning result' || !i && names === 'spinning result')
      && (!ours || /^(betting )?spinning result( result)?$/.test(all)))), phases)
  const calls = people.map(me => heard(me, me.home, 'casino:bet').length)
  check('everybody hears every bet once', calls.every(n => n === 54), calls)
  // Now the first bets of both sites open a round in the same moment. Two originals can begin two rounds and then forget one.
  await until(async () => !await redis.exists('roulette:current_round', 'roulette:resolved_round'), 20)
  const same = await Promise.all(people.map(me => me.ask(me.home, 'POST', '/casino/roulette/bet', { betType: 'straight', betValue: '7', amount: 10 })))
  const opened = [...new Set(same.filter(reply => reply.status === 200).map(reply => reply.json.roundId))]
  for (const last = Date.now() + 66000; Date.now() < last; await wait(250)) await both(round)
  const rows = await sql('SELECT r.result, count(*)::int bets, count(b.payout)::int paid FROM roulette_rounds r JOIN roulette_bets b ON b.round_id=r.id WHERE r.id = ANY($1) GROUP BY r.id', opened)
  check('bets that open a round in the same moment are all drawn', opened.length > 0 && rows.every(r => r.result !== null && r.bets === r.paid), rows)
  const lost = await sql('SELECT r.spin_number FROM roulette_rounds r JOIN roulette_bets b ON b.round_id=r.id WHERE r.result IS NULL GROUP BY 1')
  check('no bet is left in a forgotten round', !lost.length, lost)
  people.forEach(leave)
}
