// A manual encounter charges its bank when a fight ends. Change the
// prerequisites after admission, while the original Redis session is live.
export default async function ({ db, users, call, missedRace }) {
  for (const [actor, condition] of [['a', 'empty'], ['b', 'concurrent'], ['c', 'gone'], ['d', 'missing-bank']]) {
    const playerId = users[actor].id
    const site = await db.encounterSite.findFirstOrThrow({ where: { playerId } })
    const path = 'POST /combat/sites/' + site.id
    await call(condition + '-start', actor, path + '/start-room')
    if (condition === 'empty')
      await db.turnBank.update({ where: { playerId }, data: { currentTurns: 0 } })
    if (condition === 'missing-bank') await db.turnBank.delete({ where: { playerId } })
    if (condition === 'gone')
      await db.encounterSite.delete({ where: { id: site.id } })
    let response
    for (let n = 1; n <= 15; n++) {
      response = await call(condition + '-round-' + n, actor, path + '/round',
        { action: 'template', targetMobSlot: 0 }, { contend: condition === 'concurrent', fullReply: true })
      if (response.json?.outcome !== 'ongoing') break
    }
    if (condition === 'concurrent' && (response.status !== 409 || response.json?.error?.code !== 'TURN_STATE_CHANGED'))
      missedRace('Expected a turn conflict at room completion')
    await call(condition + '-check', actor, 'GET /player')
  }
}
