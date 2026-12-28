// What the original looks at first when an address or a number is broken.
export default async ({ call }) => {
  // The session and, under /admin, the role come before an address that nobody can decode.
  await call('nobody', null, 'GET /boss/%zz')
  await call('stranger', 'invalid', 'DELETE /friends/%C3%28')
  await call('player', 'a', 'POST /admin/events/%zz/cancel')
  await call('signed-in', 'a', 'GET /boss/%zz')
  // So does all that a router asks at every route: the limit of the duels and the season of the quests.
  await call('duels', 'a', 'GET /pvp/history/%zz')
  await call('season', 'unavailable', 'POST /quests/%zz/claim', {})
  // What belongs to a single route comes later.
  await call('site', 'unavailable', 'POST /combat/sites/%zz/abandon', {})
  await call('log', 'unavailable', 'GET /combat/logs/%C3%28')
  await call('fights', 'a', 'GET /combat/logs/%zz/fights')
  await call('ticket', 'a', 'PATCH /support/tickets/%zz', { status: 'closed' })

  // A place that the table cannot hold is refused after everything else.
  const slots = sortOrder => [{ sortOrder, actionId: 'light_attack' }]
  await call('largest', 'a', 'POST /templates', { name: 'Steady', slots: slots(2147483647) })
  await call('too-large', 'a', 'POST /templates', { name: 'Other', slots: slots(2147483648) })
  const { templates } = await call('list', 'a', 'GET /templates')
  await call('change', 'a', 'PATCH /templates/' + templates[0].id, { name: 'Swift', slots: slots(2147483648) })
  await call('unknown', 'a', 'PATCH /templates/none', { slots: slots(2147483648) })
  await call('after', 'a', 'GET /templates')
}
