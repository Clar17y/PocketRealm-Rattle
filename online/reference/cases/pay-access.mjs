// The player check runs before field validation. The admin role comes from the current account.
export default async function ({ db, users, call, refuse, now }) {
  const grant = 'POST /admin/premium/grant'
  const list = 'GET /admin/premium/purchases/' + users.a.id
  const routes = [
    ['checkout', 'POST /premium/checkout', {}],
    ['confirm', 'POST /premium/confirm', {}],
    ['status', 'GET /premium/status'],
    ['purchases', 'GET /premium/purchases'],
    ['grant', grant, {}],
    ['history', list],
  ]
  for (const [name, route, body] of routes) {
    await refuse(401, 'UNAUTHORIZED', 'anonymous-' + name, null, route, body)
    await refuse(401, 'UNAUTHORIZED', 'scheme-' + name, null, route, body, { headers: { authorization: 'Basic wrong' } })
    await refuse(401, 'INVALID_TOKEN', 'invalid-' + name, 'invalid', route, body)
    await refuse(401, 'INVALID_TOKEN', 'expired-' + name, 'expired', route, body)
  }

  const denied = async (name, who) => {
    await refuse(403, 'FORBIDDEN', name + '-history', who, list)
    await refuse(403, 'FORBIDDEN', name + '-grant', who, grant, {})
  }
  await db.player.update({ where: { id: users.a.id }, data: { lastActiveAt: new Date(now.getTime() - 120000) } })
  await denied('player', 'a')
  await denied('gone', 'gone')
  await db.account.update({ where: { id: users.d.accountId }, data: { role: 'player' } })
  await denied('revoked', 'd')
  await db.account.update({ where: { id: users.b.accountId }, data: { role: 'admin' } })
  await call('promoted-history', 'b', list, undefined, { expected: '200' })
  await call('promoted-grant', 'b', grant, { playerId: users.a.id, days: 1 }, { expected: '200' })

  await refuse(404, 'NOT_FOUND', 'gone-checkout', 'gone', 'POST /premium/checkout', {})
  await refuse(404, 'NOT_FOUND', 'gone-status', 'gone', 'GET /premium/status')
  await call('gone-purchases', 'gone', 'GET /premium/purchases', undefined, { expected: '200' })
  await refuse(500, 'INTERNAL_ERROR', 'bad-json', null, 'POST /premium/confirm', {}, { raw: '{' })
  await refuse(500, 'INTERNAL_ERROR', 'bad-origin', 'a', 'GET /premium/status', undefined,
    { headers: { origin: 'https://other.example.invalid' } })
  await call('allowed-origin', 'a', 'GET /premium/status', undefined,
    { headers: { origin: 'http://localhost:3002' }, expected: '200' })
}
