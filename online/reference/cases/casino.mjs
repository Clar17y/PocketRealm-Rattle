export default async function ({ db, users, call, race, now, missing, emit }) {
  const { a, b } = users

  // Seed resolved roulette rounds so history & stats return non-empty data
  await db.rouletteRound.createMany({
    data: [
      { result: 17, startedAt: now, resolvedAt: now },
      { result: 0, startedAt: now, resolvedAt: now },
      { result: 32, startedAt: now, resolvedAt: now },
    ],
  })

  // 1. Not-in-town refusals while players start in Forest Edge
  await call('exchange-not-in-town', 'a', 'POST /casino/exchange', { turns: 10 })
  await call('bet-not-in-town', 'a', 'POST /casino/roulette/bet', {
    betType: 'red',
    betValue: 'red',
    amount: 10,
  })

  // Move a and b to town
  await call('travel-a-town', 'a', 'POST /zones/travel', { zoneId: a.homeTownId })
  await call('travel-b-town', 'b', 'POST /zones/travel', { zoneId: b.homeTownId })

  // Join casino socket room so socket broadcasts are captured
  await emit('join-casino-a', 'a', 'chat:join-casino')
  await emit('join-casino-b', 'b', 'chat:join-casino')

  // 2. Turn-to-gold exchange
  await call('exchange-insufficient-turns', 'a', 'POST /casino/exchange', { turns: 999999 })
  await call('exchange-success-a', 'a', 'POST /casino/exchange', { turns: 100 })

  // 3. Roulette round, history, stats reads
  const round = await call('roulette-round-initial', 'a', 'GET /casino/roulette/round')
  if (!round?.roundId) throw Error('expected roundId from GET /casino/roulette/round')
  await call('roulette-history', 'a', 'GET /casino/roulette/history')
  await call('roulette-stats', 'a', 'GET /casino/roulette/stats')

  // 4. Domain bet validation refusals
  await call('bet-above-max', 'a', 'POST /casino/roulette/bet', {
    betType: 'red',
    betValue: 'red',
    amount: 1001,
  })
  await call('bet-invalid-straight', 'a', 'POST /casino/roulette/bet', {
    betType: 'straight',
    betValue: '37',
    amount: 10,
  })
  await call('bet-invalid-split', 'a', 'POST /casino/roulette/bet', {
    betType: 'split',
    betValue: '1,5',
    amount: 10,
  })
  await call('bet-invalid-dozen', 'a', 'POST /casino/roulette/bet', {
    betType: 'dozen',
    betValue: '1-6',
    amount: 10,
  })
  await call('bet-invalid-column', 'a', 'POST /casino/roulette/bet', {
    betType: 'column',
    betValue: 'col4',
    amount: 10,
  })
  await call('bet-invalid-corner', 'a', 'POST /casino/roulette/bet', {
    betType: 'corner',
    betValue: '1,2,3,4',
    amount: 10,
  })

  // Insufficient gold refusal (set b gold below wager, then restore)
  await db.player.update({ where: { id: b.id }, data: { gold: 50 } })
  await call('bet-insufficient-gold', 'b', 'POST /casino/roulette/bet', {
    betType: 'black',
    betValue: 'black',
    amount: 100,
  })
  await db.player.update({ where: { id: b.id }, data: { gold: 20000 } })

  // 5. Concurrent bets from a and b on the overlapping active round
  const raceBets = await race('race-roulette-bets', [
    ['a', 'POST /casino/roulette/bet', { betType: 'red', betValue: 'red', amount: 100 }],
    ['b', 'POST /casino/roulette/bet', { betType: 'black', betValue: 'black', amount: 100 }],
  ])
  if (!raceBets[0]?.roundId || !raceBets[1]?.roundId) {
    throw Error('expected both concurrent roulette bets to succeed')
  }

  // 6. Cover remaining valid bet types up to MAX_BETS_PER_ROUND (12) for a, then hit BET_LIMIT
  const extraBets = [
    ['straight-0', 'straight', '0', 10],
    ['straight-17', 'straight', '17', 25],
    ['split-adj', 'split', '1,2', 20],
    ['split-zero', 'split', '0,1', 20],
    ['odd', 'odd', 'odd', 50],
    ['even', 'even', 'even', 50],
    ['dozen-1', 'dozen', '1-12', 30],
    ['dozen-3', 'dozen', '25-36', 30],
    ['column-1', 'column', 'col1', 40],
    ['column-2', 'column', 'col2', 40],
    ['corner', 'corner', '1,2,4,5', 50],
  ]
  for (const [slug, betType, betValue, amount] of extraBets) {
    await call('bet-' + slug, 'a', 'POST /casino/roulette/bet', { betType, betValue, amount })
  }
  await call('bet-limit-exceeded', 'a', 'POST /casino/roulette/bet', {
    betType: 'column',
    betValue: 'col3',
    amount: 10,
  })

  // 7. Re-read round to observe placed bets
  await call('roulette-round-after-bets', 'a', 'GET /casino/roulette/round')
  void missing
}
