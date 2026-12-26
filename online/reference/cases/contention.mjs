// Simultaneous requests from active clients of the same account, all with
// sufficient funds. A stale read must retry before committing a spend.
export default async function ({ db, users, race, call }) {
  const { a } = users
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: a.homeTownId } })
  await call('initial', 'a', 'GET /turns')
  await race('competing-turns', Array.from({ length: 3 }, (_, index) =>
    ['a', 'POST /casino/exchange', { turns: 10 + index }]))
  await call('remaining', 'a', 'GET /turns')
  await call('balance', 'a', 'GET /player')
}
