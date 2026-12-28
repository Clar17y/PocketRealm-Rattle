import { botRoutes } from './discord-guards.mjs'

export default async function ({ refuse }) {
  const headers = { 'x-pocketrealm-bot-key': 'wrong-fixture-value' }
  for (const route of botRoutes()) {
    await refuse(401, 'BOT_UNAUTHORIZED', route, 'a', route, route.startsWith('POST') ? {} : undefined, { headers })
  }
}
