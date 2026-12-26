export default async function ({ db, users, call, missing }) {
  const get = (name, route, who = 'a') => call(name, who, 'GET ' + route)
  await get('snapshot', '/health', null)
  await get('liveness', '/health/live', null)
  await get('readiness', '/health/ready', null)
  await get('zones', '/zones')
  await get('events', '/events')
  const event = await db.worldEvent.findFirstOrThrow()
  await get('event', '/events/' + event.id)
  await get('missing-event', '/events/' + missing)
  await get('zone-events', '/events/zone/' + users.a.currentZoneId)
  await get('missing-zone', '/events/zone/' + missing)
  for (const [name, path] of Object.entries({
    journal: '/bestiary', bosses: '/bestiary/bosses', expeditions: '/bestiary/expeditions',
    premium: '/premium/status', categories: '/leaderboard/categories',
    summary: '/leaderboard/public-summary', crowns: '/leaderboard/crowns',
    leaders: '/leaderboard/character_level', weekly: '/leaderboard/character_level?period=weekly',
    noCategory: '/leaderboard/missing', around: '/leaderboard/crowns?around_me=true&limit=2',
  })) await get(name, path)
  await get('anonymous-leaderboard', '/leaderboard/character_level?around_me=true', null)
  await get('anonymous-crowns', '/leaderboard/crowns', null)
}
