// Hold the source address fixed within a window. Use inexpensive invalid bodies
// to fill the original middleware's counters without repeatedly mutating players.
export default async function ({ call }) {
  const windows = [
    ['register', 5, 'POST /auth/register', null],
    ['login', 10, 'POST /auth/login', null],
    ['forgot', 5, 'POST /auth/forgot-password', null],
    ['resend', 3, 'POST /auth/resend-verification', 'a'],
    ['arena', 10, 'POST /pvp/challenge', 'a'],
    ['combat', 30, 'POST /combat/start', 'a'],
    ['craft', 20, 'POST /crafting/craft', 'a'],
    ['exploration', 30, 'POST /exploration/start', 'a'],
    ['casino', 30, 'POST /casino/exchange', 'a'],
    ['global', 120, 'GET /player', null],
  ]
  for (const [i, [key, max, route, who]] of windows.entries()) {
    const ip = '192.0.2.' + (i + 1)
    for (let n = 1; n <= max + 1; ++n)
      await call(key + '-' + n, who, route, route.startsWith('POST') ? {} : undefined, { ip })
  }
}
