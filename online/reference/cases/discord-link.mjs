// The bot issues a code, the player claims it and the bot acknowledges the role.
import { bot } from '../services.mjs'

export const guildId = '20000000000000000001'
export const member = { discordUserId: '10000000000000001', discordGuildId: guildId }
export const other = '10000000000000000002'
export const channelId = '30000000000000001'
export const messageId = '40000000000000001'

export function asBot(call) {
  return (name, path, body, expected = '200') =>
    call(name, null, (body === undefined ? 'GET' : 'POST') + ' /discord/' + path, body, { headers: bot, expected })
}

export function linked(db, player, discordUserId = member.discordUserId, extra = {}) {
  return db.discordAccountLink.create({ data: { accountId: player.accountId, discordGuildId: guildId, discordUserId, ...extra } })
}

export default async function ({ call, refuse, db, users, now }) {
  const ask = asBot(call)
  const list = 'links/unsynced?guildId=' + guildId
  await call('empty', 'a', 'GET /discord/link', undefined, { expected: '200' })
  await refuse(401, 'BOT_UNAUTHORIZED', 'without-key', null, 'POST /discord/link-codes', member)
  const { code } = await ask('code', 'link-codes', member, '201')
  const next = await ask('another-code', 'link-codes', member, '201')
  const { link } = await call('link', 'a', 'POST /discord/link', { code }, { expected: '201' })
  await refuse(400, 'DISCORD_LINK_CODE_INVALID', 'used', 'b', 'POST /discord/link', { code })
  await call('linked', 'a', 'GET /discord/link')
  await call('ticket', 'a', 'POST /support/tickets', {
    privacy: 'public_candidate', category: 'bug', area: 'combat', title: 'The door is stuck',
    description: 'It does not open since this morning.',
  }, { expected: '201' })
  await linked(db, users.b, other, { linkedAt: new Date(+now - 1) })
  await ask('waiting', list)
  await ask('other-guild', 'links/unsynced?guildId=' + other)
  await ask('sync', 'links/' + link.id + '/synced', {})
  await ask('sync-again', 'links/' + link.id + '/synced', { ignored: true })
  await ask('still-waiting', list)
  await call('synced', 'a', 'GET /discord/link')
  await call('unlink', 'a', 'DELETE /discord/link', undefined, { expected: '200' })
  await call('unlink-again', 'a', 'DELETE /discord/link', undefined, { expected: '200' })
  await call('gone', 'a', 'GET /discord/link')
  await call('relink', 'a', 'POST /discord/link', { code: next.code }, { expected: '201' })
  await ask('waiting-again', list)
}
