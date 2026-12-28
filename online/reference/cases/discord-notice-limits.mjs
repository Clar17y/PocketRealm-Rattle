import { asBot, guildId, linked, member, other } from './discord-link.mjs'
import { prefs, readPrefs, pending, ack } from './discord-notices.mjs'

export default async function ({ call, db, users, missing, now }) {
  const ask = asBot(call)
  const bad = '400 VALIDATION_ERROR'
  const noLink = '404 DISCORD_LINK_REQUIRED'
  const preference = { ...member, type: 'turns_capped', enabled: true }
  await ask('missing', prefs, undefined, bad)
  await ask('bad-ids', prefs + '?guildId=not&discordUserId=0&extra=x', undefined, bad)
  await ask('invalid', prefs, { discordGuildId: 'x', discordUserId: 'x', type: 'unknown', enabled: 1, extra: 1 }, bad)
  await ask('required', prefs, {}, bad)
  await ask('read-unlinked', readPrefs, undefined, noLink)
  await ask('write-unlinked', prefs, preference, noLink)
  await linked(db, users.b)
  await ask('other-guild', prefs, { ...preference, discordGuildId: other }, noLink)
  await db.account.update({ where: { id: users.b.accountId }, data: { activePlayerId: null } })
  await ask('no-player', prefs, { ...preference, enabled: false })
  await ask('read-no-player', readPrefs)
  for (const limit of ['0', '51', '1.5', 'bad', '2&extra=y'])
    await ask('limit-' + limit, pending + '?limit=' + limit, undefined, bad)
  const receipt = (name, deliveredIds, failedIds, expected) => ask(name, ack, { deliveredIds, failedIds }, expected)
  await ask('no-arrays', ack, { extra: true }, bad)
  await receipt('wrong-types', 1, 'x', bad)
  await receipt('bad-id', ['x'], ['y'], bad)
  const ids = Array(100).fill(missing)
  await receipt('max-delivered', ids, [])
  await receipt('max-failed', [], ids)
  await receipt('too-many', [...ids, missing], [...ids, other], bad)
  const event = (attempts, deliveredAt) => db.discordNotificationEvent.create({ data: {
    discordGuildId: guildId, type: 'turns_capped', payload: {}, attempts, deliveredAt,
  } })
  const sent = await event(5, now)
  const waiting = await event(4, null)
  await receipt('overlap', [waiting.id], [waiting.id], bad)
  await receipt('already-sent', [], [sent.id])
  await receipt('unknown', [missing], [])
  await receipt('terminal', [], [waiting.id])
  await ask('finished', pending)
}
