import { asBot, linked, member, messageId, other } from './discord-link.mjs'
import { challenge, accept } from './discord-duels.mjs'

export default async function ({ call, db, users, now, missing }) {
  const ask = asBot(call)
  const bad = '400 VALIDATION_ERROR'
  const absent = '404 DISCORD_DUEL_NOT_FOUND'
  const wrong = { acceptedByDiscordUserId: member.discordUserId }
  const create = (name, body = challenge, expected = '201') => ask(name, 'duels', body, expected)
  await create('ids', { guildId: '0', channelId: 'x', challengerDiscordUserId: 1, targetDiscordUserId: 'x', extra: 1 }, bad)
  await create('self', { ...challenge, challengerDiscordUserId: other }, '400 DISCORD_DUEL_SELF_CHALLENGE')
  for (const [action, body] of Object.entries({ message: { messageId }, resolve: accept, replay: undefined })) {
    await ask(action + '-id', 'duels/bad/' + action, body, bad)
    await ask(action + '-missing', 'duels/' + missing + '/' + action, body, absent)
  }
  const empty = 'duels/' + missing + '/'
  await ask('message-fields', empty + 'message', { messageId: '9', extra: true }, bad)
  await ask('resolve-fields', empty + 'resolve', { acceptedByDiscordUserId: '0', extra: 1 }, bad)
  for (const page of ['0', '101', '1.5', 'bad', '1&extra=x'])
    await ask('page-' + page, empty + 'replay?page=' + page, undefined, bad)
  await linked(db, users.a)
  await create('target', challenge, '404 DISCORD_DUEL_TARGET_LINK_REQUIRED')
  await create('challenger', { ...challenge, challengerDiscordUserId: other, targetDiscordUserId: member.discordUserId },
    '404 DISCORD_DUEL_CHALLENGER_LINK_REQUIRED')
  await linked(db, users.b, other)
  const active = (who, value) => db.account.update({ where: { id: who.accountId }, data: { activePlayerId: value } })
  await active(users.a, null)
  await create('no-challenger', challenge, '404 DISCORD_DUEL_CHALLENGER_PLAYER_NOT_FOUND')
  await active(users.a, users.a.id)
  await active(users.b, null)
  await create('no-target', challenge, '404 DISCORD_DUEL_TARGET_PLAYER_NOT_FOUND')
  await active(users.b, users.b.id)
  const { duel } = await create('ready')
  const path = 'duels/' + duel.id + '/'
  const change = data => db.discordDuel.update({ where: { id: duel.id }, data })
  await ask('wrong', path + 'resolve', wrong, '403 DISCORD_DUEL_NOT_TARGET')
  await change({ expiresAt: now })
  await ask('deadline', path + 'resolve', wrong, '410 DISCORD_DUEL_EXPIRED')
  await ask('late-bind', path + 'message', { messageId })
  await ask('conflict', path + 'message', { messageId: other }, '409 DISCORD_DUEL_MESSAGE_CONFLICT')
  await change({ status: 'resolving', expiresAt: new Date(+now - 1), summary: [], combatLog: {} })
  await ask('busy', path + 'resolve', wrong, '409 DISCORD_DUEL_NOT_PENDING')
  await ask('legacy', path + 'replay')
  await change({ status: 'pending', expiresAt: new Date(+now + 1) })
  await ask('accept', path + 'resolve', accept)
  await ask('twice', path + 'resolve', accept, '409 DISCORD_DUEL_NOT_PENDING')
  await ask('completed-bind', path + 'message', { messageId })
}
