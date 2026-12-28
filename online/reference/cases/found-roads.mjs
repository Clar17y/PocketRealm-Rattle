// Two trips that random walks found. The request IDs fix the draws: both meet an elite monster on the way.
const draws = id => ({ headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-' + id } })

export default async function ({ db, users: { a, b }, call }) {
  // Without a former zone the way home is no free return.
  await db.player.update({ where: { id: a.id }, data: { lastTravelledFromZoneId: null } })
  await call('home', 'a', 'POST /zones/travel', { zoneId: a.homeTownId }, draws('5897b2a17c4d'))
  // The first look at the events starts one of them.
  await call('events', 'b', 'GET /events', undefined, draws('1000752e939f'))
  await call('ambush', 'b', 'POST /exploration/start', { zoneId: b.currentZoneId, turns: 118 }, draws('b1bb874df06e'))
}
