// Other prices, other chances of exploring and another K-factor, while both sites play. Rules: realm/online/NUMBERS.md
import { after, both, boss, check, guild, one, place, player, sql, tune, until } from '../world.mjs'

// What each action costs in the original and after the change. No two of these are equal.
const PRICES = {
  fight: ['COMBAT_CONSTANTS.ENCOUNTER_TURN_COST', 50, 90],
  gathering: ['GATHERING_CONSTANTS.BASE_TURN_COST', 30, 70],
  boss: ['WORLD_EVENT_CONSTANTS.BOSS_SIGNUP_TURN_COST', 200, 350],
  raid: ['EXPEDITION_CONSTANTS.SIGNUP_TURN_COST', 300, 620],
  scout: ['PVP_CONSTANTS.SCOUT_TURN_COST', 100, 140],
  challenge: ['PVP_CONSTANTS.CHALLENGE_TURN_COST', 500, 580],
  revenge: ['PVP_CONSTANTS.REVENGE_TURN_COST', 250, 400],
}
const [OLD, NEW] = [1, 2]
const FACTOR = 'PVP_CONSTANTS.K_FACTOR'
// The chance of each find, its type among the events of a trip and its name on the page that estimates one.
const FINDS = [
  ['AMBUSH_CHANCE_PER_TURN', 'ambush_victory', 'ambushChance'],
  ['ENCOUNTER_SITE_CHANCE_PER_TURN', 'encounter_site', 'encounterSiteChance'],
  ['RESOURCE_NODE_CHANCE', 'resource_node', 'resourceNodeChance'],
  ['HIDDEN_CACHE_CHANCE', 'hidden_cache', 'hiddenCacheChance'],
]
const TURNS = 1000, TRIPS = 3, FULL = 10000

const text = value => JSON.stringify(value)
const ids = people => people.map(me => me.id)
// A bank gains a turn each second, so a few of them are back.
const paid = (turns, price) => turns <= price && turns > price - 20

/** The next scene finds the numbers as they were, whatever happens here. */
export default async () => {
  // Without the revision: it may only grow.
  const before = await sql("SELECT key, value FROM game_numbers WHERE key<>'STATIC_DATA_REVISION'")
  await play().finally(() => after(async () => { for (const { key, value } of before) await tune(key, value) }))
}

async function play() {
  const forest = await place('Forest Edge')
  const { id: vermin } = await one("SELECT id FROM mob_families WHERE name='Vermin'")
  const { id: mouse } = await one("SELECT id FROM mob_templates WHERE name='Field Mouse' AND season_id IS NULL")
  const { id: ore } = await one("SELECT id FROM resource_nodes WHERE zone_id=$1 AND resource_type='Copper Ore'", forest)
  const strong = { level: 60, zone: 'Forest Edge' }, heroes = {}
  for (const site of ['a', 'b']) heroes[site] = {
    hunter: await player(site, { ...strong, name: 'Hunter' }), delver: await player(site, { ...strong, name: 'Delver' }),
    fighter: await player(site, { ...strong, name: 'Fighter' }), raiders: [await player(site), await player(site)],
    pair: [await player(site, { name: 'Duellist' }), await player(site, { name: 'Duellist' })],
  }
  const { a, b } = heroes, fighters = [a.fighter, b.fighter]
  await sql(`UPDATE players SET attributes='{"vitality":100,"strength":60}' WHERE id = ANY($1)`, ids([a.hunter, b.hunter, a.delver, b.delver]))
  const heal = (me, hp) => sql('UPDATE players SET current_hp=$2, last_hp_regen_at=now(), is_recovering=false, recovery_cost=NULL WHERE id=$1', me.id, hp)
  // A world event could change the yield of a node or the number of monsters.
  const calm = () => sql("UPDATE world_events SET status='expired' WHERE status='active' AND type<>'boss'")

  const fill = people => sql('UPDATE turn_banks SET current_turns=$2, regen_progress=0, last_regen_at=now() WHERE player_id = ANY($1)', ids(people), FULL)
  const taken = async me => FULL - (await one('SELECT current_turns turns FROM turn_banks WHERE player_id=$1', me.id)).turns
  /** What an action takes from the bank, and its answer. */
  const spend = async (me, act) => {
    await fill([me])
    const { status, json } = await act()
    if (status >= 300) throw Error(`${status} ${text(json)}`)
    return [await taken(me), json]
  }

  const burrow = async me => {
    const mobs = [1, 2].map(slot => ({ slot, mobTemplateId: mouse, role: 'trash', prefix: null, status: 'alive', room: 1 }))
    const { id } = await one(`INSERT INTO encounter_sites (id, player_id, zone_id, mob_family_id, name, size, mobs)
      VALUES (gen_random_uuid(), $1, $2, $3, 'Mouse Burrow', 'small', $4::jsonb) RETURNING id`, me.id, forest, vermin, text({ mobs }))
    return `/combat/sites/${id}/`
  }
  const leader = await player('a', { name: 'Leader', level: 60, turns: 60000 })
  await guild([leader, ...a.raiders, ...b.raiders])
  const { json: { expedition: raid } } = await leader.ask('a', 'POST', '/expedition/launch', { tier: 1 })

  /** A challenge on one site and the revenge on the other one, each between two players with 1000 points. Whoever attacks is
   * wounded and loses, because the later original answers with an error when an attacker beats a player. */
  const duel = async (site, [first, second]) => {
    const pair = ids([first, second]), seen = { points: [] }
    await sql('DELETE FROM pvp_matches WHERE attacker_id = ANY($1)', pair)
    await sql('DELETE FROM pvp_cooldowns WHERE attacker_id = ANY($1)', pair)
    for (const [name, where, me, foe] of [['challenge', site, first, second], ['revenge', site === 'a' ? 'b' : 'a', second, first]]) {
      await sql('UPDATE pvp_ratings SET rating=1000 WHERE player_id = ANY($1)', pair)
      await heal(me, 1)
      const [turns, match] = await spend(me, () => me.ask(where, 'POST', '/pvp/challenge', { targetId: foe.id }))
      if (match.isRevenge !== (name === 'revenge')) throw Error(`${name}: ${text(match).slice(0, 300)}`)
      seen[name] = turns
      seen.points.push(match.attackerRatingChange, match.defenderRatingChange)
    }
    return seen
  }
  const costs = when => both(async site => {
    const { hunter, raiders, pair } = heroes[site], seen = {}
    const act = async (name, me, path, body = {}) => { [seen[name]] = await spend(me, () => me.ask(site, 'POST', path, body)) }
    await heal(hunter, 600)
    await act('fight', hunter, '/combat/start', { zoneId: forest, mobTemplateId: mouse })
    await act('room', hunter, await burrow(hunter) + 'auto-resolve')
    // The later original answers a few milliseconds before it lets the hero go, and refuses everything until then.
    await until(async () => (await one('SELECT active_encounter_site_id site FROM players WHERE id=$1', hunter.id)).site === null)
    const { id } = await one(`INSERT INTO player_resource_nodes (id, player_id, resource_node_id, remaining_capacity)
      VALUES (gen_random_uuid(), $1, $2, 1000) RETURNING id`, hunter.id, ore)
    await act('gathering', hunter, '/gathering/mine', { playerNodeId: id, turns: PRICES.gathering[when] })
    await act('raid', raiders[when - OLD], `/expedition/${raid.id}/signup`)
    await act('scout', pair[0], '/pvp/scout', { targetId: pair[1].id })
    return { ...seen, ...await duel(site, pair) }
  })
  const right = (seen, when, points) => seen.every(({ points: moved, room, ...rest }) => text(moved) === text([-points, points, -points, points]) &&
    paid(room, 2 * PRICES.fight[when]) && Object.entries(rest).every(([name, turns]) => paid(turns, PRICES[name][when])))

  await calm()
  const usual = await costs(OLD)
  check('both sites take the prices of the original, and a fight between equals moves 16 points', right(usual, OLD, 16), usual)

  // Two rooms by hand and a boss that begin before the change.
  const rooms = await both(async site => {
    const { delver } = heroes[site], path = await burrow(delver)
    await heal(delver, 600)
    const { status, json } = await delver.ask(site, 'POST', path + 'start-room', {})
    if (status !== 200) throw Error(`room: ${status} ${text(json)}`)
    return [site, delver, path]
  })
  const encounter = await boss(await player('a', { name: 'Host', role: 'admin' }), 'Alpha Wolf'), joined = []
  for (const me of fighters) joined.push((await spend(me, () => me.ask(me.home, 'POST', `/boss/${encounter}/signup`, { autoSignUp: true })))[0])

  const chances = list => Promise.all(FINDS.map(([name], i) => tune('EXPLORATION_CONSTANTS.' + name, list[i])))
  const shown = await after(async () => {
    for (const price of Object.values(PRICES)) await tune(price[0], price[NEW])
    await tune(FACTOR, 100)
    await chances([0, 0, 0, 0.01])
  })
  check('both sites show the new prices', shown.every(({ numbers }) => Object.values(PRICES).every(price => numbers[price[0]] === price[NEW])), shown)
  await calm()
  const changed = await costs(NEW)
  check('both sites take the new prices, and a fight between equals moves 50 points', right(changed, NEW, 50), changed)

  const ends = await Promise.all(rooms.map(async ([site, delver, path]) => {
    const [turns, { outcome }] = await spend(delver, async () => {
      let reply
      for (let i = 0; i < 80 && (reply = await delver.ask(site, 'POST', path + 'round', { action: 'template' })).json?.outcome === 'ongoing'; i++);
      return reply
    })
    return [turns, outcome]
  }))
  check('a room that is fought by hand costs the price of its start', ends.every(([turns, outcome]) => outcome !== 'ongoing' && paid(turns, 2 * PRICES.fight[OLD])), ends)

  const rounds = []
  for (const [round, site] of [[1, 'a'], [2, 'b']]) {
    await sql("UPDATE boss_participants SET current_hp=100000, status='alive' WHERE encounter_id=$1 AND round_number=$2", encounter, round)
    await fill(fighters)
    await sql("UPDATE boss_encounters SET next_round_at=now()-interval '1 second' WHERE id=$1", encounter)
    await leader.ask(site, 'GET', '/boss/' + encounter)
    const places = await until(() => sql('SELECT turns_committed turns FROM boss_participants WHERE encounter_id=$1 AND round_number=$2', encounter, round + 1),
      8, list => list.length === fighters.length)
    rounds.push([places?.map(({ turns }) => turns), await Promise.all(fighters.map(taken))])
  }
  check('the next round of a boss costs what the table says when it is paid, whichever site is asked for it', joined.every(turns => paid(turns, PRICES.boss[OLD])) &&
    rounds.every(([noted, banks]) => text(noted) === text(fighters.map(() => PRICES.boss[NEW])) && banks.every(turns => paid(turns, PRICES.boss[NEW]))), [joined, rounds])
  await sql("UPDATE world_events SET status='expired' WHERE status='active'")

  const trips = () => calm().then(() => both(async site => {
    const { hunter } = heroes[site], found = FINDS.map(() => 0)
    const { json: { estimate } } = await hunter.ask(site, 'GET', `/exploration/estimate?turns=${TURNS}&zoneId=${forest}`)
    for (let i = 0; i < TRIPS; i++) {
      await calm()
      await heal(hunter, 600)
      const [, { events, aborted }] = await spend(hunter, () => hunter.ask(site, 'POST', '/exploration/start', { zoneId: forest, turns: TURNS }))
      if (aborted) throw Error('the hunter fell')
      for (const { type } of events) FINDS.forEach(([, kind], i) => { if (type === kind) found[i]++ })
    }
    return [found, FINDS.map(([, , name]) => estimate[name])]
  }))
  // Give or take four of the steps that chance does.
  const likely = (count, p) => Math.abs(count - TRIPS * TURNS * p) <= 4 * Math.sqrt(TRIPS * TURNS * p)
  const fits = (seen, list) => seen.every(([found, page]) => list.every((p, i) => likely(found[i], p) && Math.abs(page[i] - (1 - (1 - p) ** TURNS)) < 1e-9))
  const caches = await trips()
  check('a trip finds only caches when nothing else has a chance', fits(caches, [0, 0, 0, 0.01]), caches)

  await after(async () => {
    await tune(FACTOR, 0)
    await chances([0.02, 0.01, 0.01, 0])
  })
  const others = await trips()
  check('a trip finds everything but caches when only they have no chance', fits(others, [0.02, 0.01, 0.01, 0]), others)
  const still = await both(site => duel(site, heroes[site].pair))
  check('at K-factor 0 no fight moves a rating', still.every(({ points }) => points.length === 4 && points.every(moved => moved === 0)), still)
}
