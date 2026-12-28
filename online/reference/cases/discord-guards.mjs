import { load } from '../storage.mjs'
import { bot } from '../services.mjs'

export function botRoutes() {
  return Object.keys(load('routes.json').excluded)
    .filter(key => key.includes('/discord/') && !key.startsWith('DELETE '))
    .map(key => key.replace('/api/v1', '').replace(/:\w+/g, 'bad'))
}

export default async function ({ refuse }) {
  // Bad parameters must not take precedence over the missing key.
  for (const route of botRoutes()) {
    await refuse(401, 'BOT_UNAUTHORIZED', route, null, route, route.startsWith('POST') ? {} : undefined)
  }
  for (const method of ['GET', 'POST', 'DELETE']) {
    const route = method + ' /discord/link'
    const body = method === 'POST' ? {} : undefined
    await refuse(401, 'UNAUTHORIZED', 'missing-' + method, null, route, body)
    await refuse(401, 'UNAUTHORIZED', 'bot-' + method, null, route, body, { headers: bot })
    await refuse(401, 'INVALID_TOKEN', 'invalid-' + method, 'invalid', route, body)
    await refuse(401, 'INVALID_TOKEN', 'expired-' + method, 'expired', route, body)
  }
}
