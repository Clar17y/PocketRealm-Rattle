import { asBot, guildId, linked, member, other } from './discord-link.mjs'

export const prefs = 'notifications/preferences'
export const readPrefs = prefs + '?guildId=' + guildId + '&discordUserId=' + member.discordUserId
export const pending = 'notifications/pending'
export const ack = 'notifications/ack'

export default async function ({ call, db, users, now, missing }) {
  const ask = asBot(call)
  await linked(db, users.b)
  const { preferences } = await ask('defaults', readPrefs)
  const set = (name, type, enabled) => ask(name, prefs, { ...member, type, enabled })
  for (const { type } of preferences) await set(type, type, true)
  await db.discordNotificationPreference.create({ data: { ...member, type: 'retired', enabled: true } })
  await ask('enabled', readPrefs)
  const disarm = () => db.discordNotificationPreference.updateMany({
    where: { type: 'turns_capped' }, data: { armed: false, lastFiredAt: now },
  })
  await disarm()
  await set('repeat', 'turns_capped', true)
  await disarm()
  await set('disable', 'turns_capped', false)
  await set('re-enable', 'turns_capped', true)
  await call('travel', 'a', 'POST /zones/travel', { zoneId: users.a.homeTownId }, { expected: '200' })
  const scout = name => call(name, 'a', 'POST /pvp/scout', { targetId: users.b.id }, { expected: '200' })
  await scout('scout')
  await set('mute', 'pvp_scout', false)
  await scout('muted')
  await call('unlink', 'b', 'DELETE /discord/link', undefined, { expected: '200' })
  const failed = await db.discordNotificationEvent.create({ data: {
    discordGuildId: other, type: 'boss_appeared', payload: { bossName: 'Rat King', zoneName: 'Cave' },
    createdAt: new Date(+now - 1),
  } })
  await ask('oldest', pending + '?limit=1')
  const { events } = await ask('waiting', pending)
  await ask('unchanged', pending)
  const sent = events[1].id
  const mixed = { deliveredIds: [sent, sent, missing], failedIds: [failed.id, failed.id] }
  await ask('mixed', ack, mixed)
  await ask('again', ack, mixed)
  await ask('remaining', pending + '?limit=50')
  for (let i = 3; i <= 6; i++) await ask('attempt-' + i, ack, { deliveredIds: [], failedIds: [failed.id] })
  await ask('empty', pending)
  await ask('late-success', ack, { deliveredIds: [failed.id], failedIds: [] })
  await ask('nothing', ack, { deliveredIds: [], failedIds: [] })
}
