import { createHmac } from 'node:crypto'
import { asBot, guildId, linked, member, other } from './discord-link.mjs'

export default async function ({ call, db, users, now, missing }) {
  const ask = asBot(call)
  const bad = '400 VALIDATION_ERROR'
  const claim = (name, code, expected, who = 'a') => call(name, who, 'POST /discord/link', { code }, { expected })
  await ask('short', 'link-codes', { ...member, discordUserId: '1'.repeat(16) }, bad)
  await ask('long', 'link-codes', { ...member, discordGuildId: '2'.repeat(21) }, bad)
  await ask('letters', 'link-codes', { ...member, discordUserId: 'a'.repeat(17) }, bad)
  await ask('missing', 'link-codes', {}, bad)
  await ask('extra', 'link-codes', { ...member, extra: 0 }, bad)
  await ask('no-guild', 'links/unsynced', undefined, bad)
  await ask('bad-guild', 'links/unsynced?guildId=x&extra=1', undefined, bad)
  await ask('bad-id', 'links/1/synced', {}, bad)
  await ask('absent', 'links/' + missing + '/synced', {}, '404 DISCORD_LINK_NOT_FOUND')
  for (const [name, code] of Object.entries({ seven: 'A'.repeat(7), nine: 'B'.repeat(9), symbol: 'ABC1234!', number: 12345678 }))
    await claim(name, code, bad)
  await call('extra-code', 'a', 'POST /discord/link', { code: 'ABCD1234', extra: true }, { expected: bad })
  await claim('unknown', 'abcd1234', '400 DISCORD_LINK_CODE_INVALID')
  // A fixed fixture lets replay submit a mixed-case code with surrounding spaces.
  const codeHash = createHmac('sha256', process.env.DISCORD_LINK_CODE_SECRET).update('ABCD1234').digest('hex')
  const where = { codeHash }
  await db.discordLinkCode.create({ data: { ...member, codeHash, expiresAt: now } })
  await claim('deadline', 'abcd1234', '400 DISCORD_LINK_CODE_INVALID')
  await db.discordLinkCode.update({ where, data: { expiresAt: new Date(+now - 1) } })
  await claim('old', 'abcd1234', '400 DISCORD_LINK_CODE_INVALID')
  await db.discordLinkCode.update({ where, data: { expiresAt: new Date(+now + 1) } })
  const link = await linked(db, users.b)
  await claim('user-taken', 'abcd1234', '409 DISCORD_USER_ALREADY_LINKED')
  await claim('both-taken', 'abcd1234', '409 DISCORD_USER_ALREADY_LINKED', 'b')
  await call('other-account', 'a', 'DELETE /discord/link', undefined, { expected: '200' })
  await call('remove', 'b', 'DELETE /discord/link', undefined, { expected: '200' })
  await ask('stale', 'links/' + link.id + '/synced', {}, '409 DISCORD_LINK_INACTIVE')
  await linked(db, users.a, other, { discordGuildId: other })
  await claim('account-taken', 'abcd1234', '409 DISCORD_ACCOUNT_ALREADY_LINKED')
  await claim('no-player', 'abcd1234', '404 PLAYER_NOT_FOUND', 'retired')
  await claim('normalized', '  aBcd1234  ', '201', 'd')
  await claim('consumed', 'abcd1234', '400 DISCORD_LINK_CODE_INVALID', 'd')
  await ask('opposite-edges', 'link-codes', { discordGuildId: member.discordUserId, discordUserId: guildId }, '201')
}
