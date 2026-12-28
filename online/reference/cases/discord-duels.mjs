import { asBot, channelId, guildId, linked, member, messageId, other } from './discord-link.mjs'

export const challenge = { guildId, channelId, challengerDiscordUserId: member.discordUserId, targetDiscordUserId: other }
export const accept = { acceptedByDiscordUserId: other }

export default async function ({ call, db, users }) {
  const ask = asBot(call)
  await linked(db, users.a)
  await linked(db, users.b, other)
  const { duel } = await ask('challenge', 'duels', challenge, '201')
  await ask('challenge-again', 'duels', challenge, '201')
  const path = 'duels/' + duel.id + '/'
  await ask('pending', path + 'replay')
  await ask('message', path + 'message', { messageId })
  await ask('message-again', path + 'message', { messageId })
  await db.player.update({ where: { id: users.b.id }, data: { currentHp: 1, currentStamina: 0, currentMana: 0 } })
  await call('unlink', 'b', 'DELETE /discord/link', undefined, { expected: '200' })
  await ask('resolve', path + 'resolve', accept)
  await ask('first', path + 'replay?page=1')
  await ask('next', path + 'replay?page=2')
  await ask('last', path + 'replay?page=100')
  await db.player.update({ where: { id: users.a.id }, data: { username: 'OldOak' } })
  await ask('renamed', path + 'replay')
}
