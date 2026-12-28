// Which checks come before a limit, what counts for it, and which answer wins when it is used up.
export default async ({ call }) => {
  let n = 0
  const type = { 'content-type': 'application/json' }
  const broken = { headers: type, raw: '{"' }
  const stranger = { headers: { origin: 'https://other.example.invalid' } }
  const from = (host, name) => (who, route, body, options) => call(`${++n}-${name}`, who, route, body, { ip: '10.77.0.' + host, ...options })
  const used = async (ask, times, tries) => {
    for (let i = 0; i < times; i++) await ask(...tries[i % tries.length])
  }

  const arena = from(1, 'arena')
  await arena(null, 'GET /pvp/rating')
  await arena('invalid', 'POST /pvp/scout', {})
  await arena('a', 'POST /pvp/challenge', undefined, broken)
  await used(arena, 10, [['a', 'GET /pvp/ladder?page=x'], ['b', 'POST /pvp/scout', {}], ['unavailable', 'POST /pvp/challenge', {}], ['c', 'GET /pvp/rating']])
  await arena('a', 'GET /pvp/rating')
  await arena('unavailable', 'POST /pvp/challenge', {})
  await arena(null, 'GET /pvp/rating')
  await arena('a', 'POST /pvp/challenge', undefined, broken)

  const bench = from(2, 'bench')
  await used(bench, 20, ['craft', 'forge/reroll', 'forge/upgrade', 'salvage', 'salvage/batch'].map((route, i) =>
    [['a', 'unavailable', 'b'][i % 3], 'POST /crafting/' + route, {}]))
  await bench('a', 'POST /crafting/salvage', {})
  await bench('unavailable', 'POST /crafting/craft', {})
  await bench(null, 'POST /crafting/craft', {})

  const road = from(3, 'road')
  await used(road, 30, [['a', 'GET /exploration/estimate?turns=x'], ['unavailable', 'POST /exploration/start', {}]])
  await road('a', 'GET /exploration/estimate?turns=100')
  await road('unavailable', 'POST /exploration/start', {})

  // These two ask for the season first.
  const hunt = from(4, 'hunt')
  await hunt('unavailable', 'POST /combat/start', {})
  await used(hunt, 30, [['a', 'POST /combat/start', {}], ['a', 'POST /combat/start', { zoneId: 7 }]])
  await hunt('a', 'POST /combat/start', {})
  await hunt('unavailable', 'POST /combat/start', {})

  const tavern = from(5, 'tavern')
  await tavern('unavailable', 'POST /casino/exchange', {})
  await used(tavern, 30, [['a', 'POST /casino/exchange', {}], ['b', 'POST /casino/roulette/bet', {}]])
  await tavern('a', 'POST /casino/roulette/bet', {})
  await tavern('unavailable', 'POST /casino/exchange', {})
  await tavern('a', 'POST /casino/exchange', undefined, broken)

  const gate = from(6, 'gate')
  await gate(null, 'POST /auth/login', undefined, broken)
  await used(gate, 10, [[null, 'POST /auth/login', {}], [null, 'POST /auth/login', { email: 'nobody@example.org', password: 'Wrong-Password-1' }]])
  await gate(null, 'POST /auth/login', {})
  await gate(null, 'POST /auth/login', undefined, broken)
  await used(gate, 6, [[null, 'POST /auth/register', { username: 'x' }]])

  const world = from(7, 'world')
  await world(null, 'GET /health')
  await world(null, 'GET /leaderboard/categories', undefined, stranger)
  await used(world, 119, [[null, 'GET /leaderboard/categories']])
  await world('a', 'PATCH /player/settings', undefined, broken)
  await world('a', 'PATCH /player/settings', undefined, broken)
  await world(null, 'GET /leaderboard/categories', undefined, stranger)
  await world(null, 'GET /leaderboard/categories', undefined, { headers: { origin: 'http://localhost:3002' } })
  await world(null, 'GET /player')
  await world(null, 'GET /health')
}
