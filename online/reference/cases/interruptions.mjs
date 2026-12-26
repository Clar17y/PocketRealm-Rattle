import { expeditionMember, tierOneRooms } from '../fixtures.mjs'

export default async function ({ db, users, cache, call, now }) {
  const { a, c } = users
  const site = await db.encounterSite.findFirstOrThrow({ where: { playerId: c.id } })
  const key = 'encounter-combat:' + c.id + ':' + site.id
  const path = 'POST /combat/sites/' + site.id
  cache(key, 'invalid session storage', 'list')
  await call('cannot-read-start', 'c', path + '/start-room')
  await call('cannot-read-round', 'c', path + '/round', { action: 'template' })
  cache(key, null)
  await call('resumed', 'c', path + '/start-room')
  await call('abandon', 'c', path + '/abandon')

  // A wiped expedition references a theme no longer present in the catalogue.
  const guild = await db.guild.create({ data: { leaderId: a.id, name: 'Old Patrol', tag: 'OLD' } })
  await db.guildMember.create({ data: { guildId: guild.id, playerId: a.id, role: 'leader' } })
  const expedition = await db.guildExpedition.create({ data: {
    guildId: guild.id, ...await tierOneRooms(db), themeId: 'retired', launchedBy: a.id, status: 'in_progress',
    members: { create: { ...expeditionMember(a.id), currentHp: 0, isKnockedOut: true } },
    nextRoundAt: new Date(now.getTime() - 10000),
  } })
  const id = expedition.id
  await call('check-due', 'a', 'GET /expedition/active')
  await call('check-room', 'a', 'GET /expedition/' + id)
  await call('force-wipe', 'a', 'POST /expedition/' + id + '/force-round')
  await call('auto-wipe', 'a', 'POST /expedition/' + id + '/auto-resolve')
}
