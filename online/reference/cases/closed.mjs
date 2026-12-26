// Use the real Redis keys to distinguish the end of betting, a resolver already
// holding the lock, and actual settlement. No background timer or sleep as game time.
export default async function ({ db, call, users, cache, now, missing, emit }) {
  const { a } = users
  const endpoint = 'POST /casino/roulette/bet'
  const bet = { amount: 10, betType: 'red', betValue: 'red' }
  // Synthetic missing zone for the NO_ZONE guards.
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: null } })
  await call('exchange-no-zone', 'a', 'POST /casino/exchange', { turns: 1 })
  await call('bet-no-zone', 'a', endpoint, bet)
  await call('training-no-zone', 'a', 'POST /training/fight', { mobTemplateId: missing })
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: a.homeTownId } })
  await emit('join', 'a', 'chat:join-casino')
  const status = name => call(name, 'a', 'GET /casino/roulette/round')
  const { roundId } = await status('open')
  const advance = async elapsed => {
    const startedAt = now.getTime() - elapsed
    await db.rouletteRound.update({ where: { id: roundId }, data: { startedAt: new Date(startedAt) } })
    cache('roulette:current_round', { roundId, startedAt })
  }
  await advance(49999)
  await call('last-millisecond', 'a', endpoint, bet)
  await advance(50000)
  await status('spinning')
  await call('closed', 'a', endpoint, bet)
  await advance(60000)
  cache('roulette:lock:' + roundId, 1)
  await status('resolution-busy')
  await call('bet-busy', 'a', endpoint, bet)
  cache('roulette:lock:' + roundId, null)
  await status('settle')
  await status('show-result')
  await call('bet-during-result', 'a', endpoint, bet)
  await call('results', 'a', 'GET /casino/roulette/history')

  // Malformed loot entry to exercise rollback and restoration.
  const sessionId = '80000000-0000-4000-8000-000000000001'
  cache('pending_loot:' + a.id + ':' + sessionId, [{}])
  await call('bad-loot', 'a', 'POST /inventory/loot/claim', { sessionId, selectedIndices: [0] })
  await call('bad-loot-restored', 'a', 'POST /inventory/loot/claim', { sessionId, selectedIndices: [0] })
}
