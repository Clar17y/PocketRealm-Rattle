export default async function ({ call, db, users, now }) {
  const endpoint = 'https://example.invalid/subscription'
  const keys = { p256dh: 'public', auth: 'first' }
  const routes = [
    ['status', 'GET /notifications/status'],
    ['subscribe', 'POST /notifications/subscribe', { endpoint, keys }],
    ['unsubscribe', 'DELETE /notifications/unsubscribe', { endpoint }],
    ['purchases', 'GET /premium/purchases'],
    ['checkout', 'POST /premium/checkout', {}],
    ['confirm', 'POST /premium/confirm', { sessionId: 'session' }],
    ['linked', 'GET /discord/link'],
    ['link', 'POST /discord/link', { code: ' abcd1234 ' }],
  ]
  for (const [name, path, body] of routes) await call('anonymous-' + name, null, path, body)
  for (const [index, bodies] of [
    [1, [{}, { endpoint: 7, keys: false }, { endpoint: 'bad', keys: {} },
      { endpoint, keys: { p256dh: '', auth: '' } }, { endpoint, keys: { p256dh: 2, auth: null } }]],
    [2, [{}, { endpoint: 1 }, { endpoint: '/relative' }]],
    [5, [{}, { sessionId: 1 }, { sessionId: '' }]],
    [7, [{}, { code: 1 }, { code: 'abc' }, { code: '12345678', extra: true }]],
  ]) {
    const [name, path] = routes[index]
    for (const [i, body] of bodies.entries()) await call('bad-' + name + '-' + i, 'a', path, body)
  }
  for (const [name, path, body] of routes) {
    await call(name, 'a', path, body)
    if (name === 'subscribe') {
      await call('subscribed', 'a', routes[0][1])
    }
    if (name === 'purchases') {
      await db.premiumPurchase.create({ data: {
        playerId: users.a.id, provider: 'admin', productType: 'champion', status: 'paid',
        amount: 0, currency: 'gbp', championDaysGranted: 1, grantedFrom: now,
        grantedUntil: new Date(now.getTime() + 86400000), metadata: { source: 'test' },
      } })
    }
    await call(name + '-again', 'a', path, name === 'subscribe' ? { endpoint, keys: { ...keys, auth: 'changed' } } : body)
  }
}
