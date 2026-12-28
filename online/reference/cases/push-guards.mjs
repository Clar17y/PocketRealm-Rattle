export default async function ({ call, refuse, missing }) {
  for (const [name, route] of [
    ['scout', 'POST /pvp/scout'], ['challenge', 'POST /pvp/challenge'], ['spawn', 'POST /admin/boss/spawn'],
    ['events', 'GET /events'], ['explore', 'POST /exploration/start'],
    ['boss-active', 'GET /boss/active'], ['boss', 'GET /boss/' + missing], ['signup', 'POST /boss/' + missing + '/signup'],
    ['launch', 'POST /expedition/launch'], ['active', 'GET /expedition/active'], ['detail', 'GET /expedition/' + missing],
    ['force', 'POST /expedition/' + missing + '/force-round'], ['auto', 'POST /expedition/' + missing + '/auto-resolve'],
  ]) {
    const body = route.startsWith('POST') ? {} : undefined
    await refuse(401, 'UNAUTHORIZED', name + '-missing', null, route, body)
    await refuse(401, 'INVALID_TOKEN', name + '-invalid', 'invalid', route, body)
  }
  // The Arena shares a ten-request window across both actions.
  const ip = '10.78.1.9'
  for (let i = 1; i <= 10; i++)
    await refuse(400, 'VALIDATION_ERROR', 'count-' + i, 'a', 'POST /pvp/scout', {}, { ip })
  for (const action of ['scout', 'challenge'])
    await call('limit-' + action, 'a', 'POST /pvp/' + action, {}, { ip, expected: '429' })
}
