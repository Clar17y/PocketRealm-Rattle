// Three rounds and six simultaneous opening bets. Compare each player's purse with their own bets.
import { KINDS, bag, both, check, heard, leave, live, one, player, purses, redis, sql, until, wait } from '../world.mjs'

const red = new Set([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36])
const STAKES = [['red', 'red', 100], ['black', 'black', 100], ['straight', '0', 10]]
/** How many times its stake a bet gets back. */
export const pays = ([kind, value], result) => kind === 'straight' ? (Number(value) === result ? 36 : 0) : result && (kind === 'red') === red.has(result) ? 2 : 0

async function settlement(people, before, bets) {
  const rounds = [...new Set(bets.map(b => b.round).filter(Boolean))]
  const rows = await sql(`SELECT r.id, r.result, b.player_id, b.bet_type, b.bet_value, b.amount, b.payout
    FROM roulette_rounds r JOIN roulette_bets b ON b.round_id=r.id WHERE r.id = ANY($1)`, rounds)
  const stored = bag(rows.map(b => [b.id, b.player_id, b.bet_type, b.bet_value, b.amount]))
  const expected = bag(bets.map(b => [b.round, b.me.id, ...b.stake]))
  const after = await purses(people)
  const owed = b => b.amount * pays([b.bet_type, b.bet_value], b.result)
  const wrong = []
  for (const me of people) {
    const due = rows.filter(b => b.player_id === me.id).reduce((sum, b) => sum + owed(b) - b.amount, 0)
    const gained = after.get(me.id) - before.get(me.id)
    if (due !== gained) wrong.push({ player: me.username, due, gained })
  }
  return { bets: bets.filter(b => b.status === 200).length, inRound: rows.length, matched: stored === expected,
    paid: rows.every(b => b.result !== null && b.payout === owed(b)) && !wrong.length, wrong }
}

export default async function () {
  const people = []
  for (let i = 0; i < 6; i++) people.push(await player(i % 2 ? 'b' : 'a', { name: 'Gambler' }))
  for (const me of people) {
    await live(me, me.home)
    me.socket[me.home].emit('chat:join-casino')
  }
  await wait(300)
  const round = site => people[0].ask(site, 'GET', '/casino/roulette/round').then(r => r.json)
  const bet = async (me, stake) => {
    const [betType, betValue, amount] = stake
    const reply = await me.ask(me.home, 'POST', '/casino/roulette/bet', { betType, betValue, amount })
    return { me, stake, status: reply.status, round: reply.json?.roundId }
  }
  // A bet notice carries no round ID. Separate the streams at each settlement, before the next bets.
  const offsets = new Map(), missed = []
  const notices = (bets, turn) => {
    const expected = bag(bets.map(b => [b.me.username, ...b.stake]))
    for (const me of people) {
      const all = heard(me, me.home, 'casino:bet')
      const calls = all.slice(offsets.get(me.id) ?? 0).map(b => [b.playerName, b.betType, b.betValue, b.amount])
      if (bag(calls) !== expected) missed.push({ player: me.username, turn, calls })
      offsets.set(me.id, all.length)
    }
  }
  // A result names no round. An original draws an older round only when somebody asks for the wheel, so its result comes before the first bets here.
  const seen = [], results = me => heard(me, me.home, 'casino:result').map(r => r.result)
  let older
  for (let turn = 0; turn < 3; turn++) {
    // One site opens the round alone. Two openers at the same instant are the original's own weakness.
    await until(async () => (await round('a')).phase === 'betting', 20)
    if (!older) {
      await wait(300)
      older = people.map(me => results(me).length)
    }
    const views = await both(round)
    const before = await purses(people), bets = []
    for (const me of people) for (const stake of STAKES) bets.push(await bet(me, stake))
    // Both sites are asked again and again while the round ends. In the second round only site a is asked when the draw is due,
    // in the third one only site b, so each of them draws, unless the clock of our server is faster.
    const due = Date.parse(views[0].startedAt) + 60000
    while (Date.now() < due + 3000) {
      const near = turn && Math.abs(Date.now() - due) < 700, sites = near ? ['ab'[turn - 1]] : ['a', 'b']
      await Promise.all([...sites, ...sites].map(round))
      await wait(150)
    }
    const row = await one('SELECT result FROM roulette_rounds WHERE id=$1', views[0].roundId)
    const same = views[0].roundId === views[1].roundId && bets.every(b => b.round === views[0].roundId)
    seen.push({ round: views[0].roundId, same, ...row, ...await settlement(people, before, bets) })
    notices(bets, turn)
  }
  check('both sites show the same round', seen.every(r => r.same), seen.map(r => r.same))
  check('every bet of both sites is in this round', seen.every(r => r.bets === 18 && r.matched), seen)
  check('the round is paid once and correctly', seen.every(r => r.result !== null && r.matched && r.paid), seen)
  const told = people.map((me, i) => results(me).slice(older[i]))
  check('everybody hears every result once', told.every(list => list.join() === seen.map(r => r.result).join()), told)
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
  // Now the first bets of both sites open a round in the same moment. Two originals can begin two rounds and then forget one.
  await until(async () => !await redis.exists('roulette:current_round', 'roulette:resolved_round'), 20)
  const before = await purses(people)
  const opening = await Promise.all(people.map((me, i) => bet(me, STAKES[i % STAKES.length])))
  for (const last = Date.now() + 66000; Date.now() < last; await wait(250)) await both(round)
  const opened = await settlement(people, before, opening)
  check('bets that open a round in the same moment are all drawn', opened.bets === 6 && opened.matched && opened.paid, opened)
  notices(opening, 'opening')
  check('everybody hears every bet once', !missed.length, missed)
  const lost = await sql('SELECT r.spin_number FROM roulette_rounds r JOIN roulette_bets b ON b.round_id=r.id WHERE r.result IS NULL GROUP BY 1')
  check('no bet is left in a forgotten round', !lost.length, lost)
  people.forEach(leave)
}
