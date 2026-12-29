import { subscription } from '../services.mjs'

export default async function ({ call, refuse, db, missing, users, now }) {
  // This fixture token names player a with the season ID "missing".
  const who = 'unavailable'
  const actions = [
    ['scout', 'POST /pvp/scout'], ['challenge', 'POST /pvp/challenge'], ['explore', 'POST /exploration/start'],
    ['signup', 'POST /boss/' + missing + '/signup'], ['launch', 'POST /expedition/launch'],
    ['force', 'POST /expedition/' + missing + '/force-round'], ['auto', 'POST /expedition/' + missing + '/auto-resolve'],
  ]
  for (const [name, route] of actions)
    await refuse(503, 'SEASON_STATE_UNAVAILABLE', name + '-unknown', who, route, {})
  await db.season.create({ data: {
    id: missing, name: 'Short season', status: 'active', startsAt: new Date(now.getTime() - 86400000), endsAt: now, features: [],
  } })
  await db.player.update({ where: { id: users.a.id }, data: { seasonId: missing } })
  await call('end', 'd', 'POST /admin/seasons/' + missing + '/end', {}, { expected: '200' })
  for (const [name, route] of actions)
    await refuse(403, 'SEASON_ENDED', name + '-ended', who, route, {})
  const device = subscription('season')
  await call('subscribe', who, 'POST /notifications/subscribe', device, { expected: '200' })
  await call('subscribed', who, 'GET /notifications/status', undefined, { expected: '200' })
  await call('settings', who, 'PATCH /player/settings', { notifyBossKilled: false }, { expected: '200' })
  await call('profile', who, 'GET /player', undefined, { expected: '200' })
  await call('bootstrap', who, 'GET /game/bootstrap', undefined, { expected: '200' })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  await call('broadcast', 'd', 'POST /admin/boss/spawn', { mobTemplateId: wolf.id, zoneId: users.b.currentZoneId })
  await call('unsubscribe', who, 'DELETE /notifications/unsubscribe', { endpoint: device.endpoint }, { expected: '200' })
  await call('unsubscribed', who, 'GET /notifications/status', undefined, { expected: '200' })
}
