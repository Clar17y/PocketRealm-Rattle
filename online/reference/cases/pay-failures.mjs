// Each prepared reply is consumed once. A missing status closes the connection without an answer.
import { create, retrieve, session } from './pay-checkout.mjs'

export default async function ({ call, answer, users }) {
  const failed = '500 INTERNAL_ERROR'
  const error = (status, type = 'api_error') => ({ status, body: { error: { type, message: 'Unavailable' } } })
  const down = error(503)
  for (const operation of ['create', 'retrieve']) {
    const checkout = operation === 'create'
    const path = checkout ? 'POST /premium/checkout' : 'POST /premium/confirm'
    const run = (name, sequence, expected = failed) => {
      const sessionId = 'cs_' + name
      const route = checkout ? create : retrieve(sessionId)
      for (const reply of sequence)
        answer('stripe', route, reply ?? { status: 200, body: session(users.a.id, sessionId) })
      return call(operation + '-' + name, 'a', path, checkout ? {} : { sessionId }, { expected })
    }
    await run('missing', [error(404, 'invalid_request_error')])
    await run('denied', [error(401, 'authentication_error')])
    await run('busy', [error(429, 'rate_limit_error')])
    await run('conflict', [error(409), null], '200')
    await run('server', [error(500), down, down])
    await run('recovered', [down, null], '200')
    await run('broken', [{}, {}, {}])
    await run('reconnected', [{}, null], '200')
    await run('not-json', [{ status: 200, text: 'not JSON' }])
    await run('empty', [{ status: 200, text: '' }])
    await run('incomplete', [{ status: 200, body: {} }],
      checkout ? '502 STRIPE_CHECKOUT_URL_MISSING' : '400 STRIPE_PLAYER_ID_MISSING')
    await run('error-body', [error(200, 'invalid_request_error')])
  }
  await call('after-retries', 'a', 'GET /premium/purchases')
}
