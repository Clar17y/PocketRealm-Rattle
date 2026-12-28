// The Discord bot asks for a code, and the player enters it on the website.
import { bot } from '../services.mjs'

export default async function ({ call, refuse }) {
  const member = { discordUserId: '100000000000000001', discordGuildId: '200000000000000001' }
  await refuse(401, 'BOT_UNAUTHORIZED', 'without-key', null, 'POST /discord/link-codes', member)
  const { code } = await call('code', null, 'POST /discord/link-codes', member, { headers: bot })
  await call('link', 'a', 'POST /discord/link', { code })
  await refuse(400, 'DISCORD_LINK_CODE_INVALID', 'used', 'b', 'POST /discord/link', { code })
  await call('linked', 'a', 'GET /discord/link')
  await call('ticket', 'a', 'POST /support/tickets', {
    privacy: 'public_candidate', category: 'bug', area: 'combat', title: 'The door is stuck',
    description: 'It does not open since this morning.',
  })
}
