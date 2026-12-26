// Simultaneous requests from active clients of the same account, all with
// sufficient funds. A stale read must retry before committing a spend.
export default async function ({ db, users, race, call }) {
  const { a } = users
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: a.homeTownId } })
  const initial = await call('initial', 'a', 'GET /turns')
  const replies = await race('competing-turns', Array.from({ length: 3 }, (_, index) =>
    ['a', 'POST /casino/exchange', { turns: 10 + index }]))
  const remaining = await call('remaining', 'a', 'GET /turns')
  if (replies.some((reply, i) => reply?.turnsSpent !== 10 + i) ||
      initial.currentTurns - remaining.currentTurns !== 33)
    throw Error('Three successful exchanges must spend 33 turns')
  await call('balance', 'a', 'GET /player')
}
