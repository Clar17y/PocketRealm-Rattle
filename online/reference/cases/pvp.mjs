export default async function ({ db, users, call, race, now, missing }) {
  const { a, b, c, d } = users

  const restoreTurns = (playerId, currentTurns = 10000) =>
    db.turnBank.update({
      where: { playerId },
      data: { currentTurns, regenProgress: 0, lastRegenAt: now },
    })

  // 1. Not-in-town refusals while players start in Forest Edge
  await call('scout-not-in-town', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('challenge-not-in-town', 'a', 'POST /pvp/challenge', { targetId: b.id })

  // Move a, b, d to town (c stays outside town to verify targets need not be in town)
  await call('travel-a-town', 'a', 'POST /zones/travel', { zoneId: a.homeTownId })
  await call('travel-b-town', 'b', 'POST /zones/travel', { zoneId: b.homeTownId })
  await call('travel-d-town', 'd', 'POST /zones/travel', { zoneId: d.homeTownId })

  // The ladder only sorts by rating. Keep the seeded opponents distinct to
  // avoid ambiguous positions for ties, preserving the players' starting rating.
  const ratings = await db.pvpRating.findMany({ where: { player: { isBot: true } },
    orderBy: [{ rating: 'asc' }, { playerId: 'asc' }] })
  let previous = 0
  for (const bot of ratings) {
    let value = Math.max(previous + 1, bot.rating)
    if (value === 1000) value++
    if (value !== bot.rating) await db.pvpRating.update({
      where: { playerId: bot.playerId }, data: { rating: value, bestRating: Math.max(value, bot.bestRating) },
    })
    previous = value
  }

  // 2. Initial rating & ladder reads
  await call('rating-a-initial', 'a', 'GET /pvp/rating')
  await call('rating-b-initial', 'b', 'GET /pvp/rating')
  await call('ladder-a-initial', 'a', 'GET /pvp/ladder')

  // 3. Activity lockout (active encounter site)
  const mobFamily = await db.mobFamily.findFirst()
  if (!mobFamily) throw Error('expected at least one mobFamily in seed database')
  const site = await db.encounterSite.create({
    data: {
      playerId: a.id,
      zoneId: a.homeTownId,
      mobFamilyId: mobFamily.id,
      name: 'Test Lockout Site',
      size: 'small',
      mobs: [],
    },
  })
  await db.player.update({
    where: { id: a.id },
    data: { activeEncounterSiteId: site.id },
  })
  await call('scout-encounter-locked', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('challenge-encounter-locked', 'a', 'POST /pvp/challenge', { targetId: b.id })
  await db.player.update({
    where: { id: a.id },
    data: { activeEncounterSiteId: null },
  })
  await db.encounterSite.delete({ where: { id: site.id } })

  const guild = await db.guild.create({ data: { name: 'Patrol', tag: 'PAT', leaderId: a.id } })
  const group = await db.guildExpedition.create({ data: {
    guildId: guild.id, tier: 1, status: 'in_progress', totalRooms: 1, roomDefinitions: [], launchedBy: a.id,
  } })
  await db.guildExpeditionMember.create({ data: {
    expeditionId: group.id, playerId: a.id, currentHp: 100, currentStamina: 100, currentMana: 50,
    maxHp: 100, maxStamina: 100, maxMana: 50,
  } })
  await call('scout-on-expedition', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('challenge-on-expedition', 'a', 'POST /pvp/challenge', { targetId: b.id })
  await db.guild.delete({ where: { id: guild.id } })

  // 4. HP & recovery refusals
  await db.player.update({
    where: { id: a.id },
    data: { isRecovering: true, recoveryCost: 10, currentHp: 0, lastHpRegenAt: now },
  })
  await call('scout-recovering', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('challenge-recovering', 'a', 'POST /pvp/challenge', { targetId: b.id })

  await db.player.update({
    where: { id: a.id },
    data: { isRecovering: false, recoveryCost: 0, currentHp: 0, lastHpRegenAt: now },
  })
  await call('challenge-no-hp', 'a', 'POST /pvp/challenge', { targetId: b.id })

  await db.player.update({
    where: { id: a.id },
    data: { currentHp: 200, lastHpRegenAt: now },
  })

  // 5. Target / level / bracket / turn refusals
  await call('challenge-self', 'a', 'POST /pvp/challenge', { targetId: a.id })
  await call('scout-missing-target', 'a', 'POST /pvp/scout', { targetId: missing })
  await call('challenge-missing-target', 'a', 'POST /pvp/challenge', { targetId: missing })

  await db.player.update({ where: { id: a.id }, data: { characterLevel: 5 } })
  await call('challenge-attacker-low-level', 'a', 'POST /pvp/challenge', { targetId: b.id })
  await db.player.update({ where: { id: a.id }, data: { characterLevel: 20 } })

  await db.player.update({ where: { id: c.id }, data: { characterLevel: 5 } })
  await call('challenge-target-low-level', 'a', 'POST /pvp/challenge', { targetId: c.id })
  await db.player.update({ where: { id: c.id }, data: { characterLevel: 20 } })

  await db.pvpRating.upsert({
    where: { playerId: c.id },
    update: { rating: 1500, bestRating: 1500 },
    create: { playerId: c.id, rating: 1500, bestRating: 1500 },
  })
  await call('challenge-out-of-bracket', 'a', 'POST /pvp/challenge', { targetId: c.id })
  await db.pvpRating.update({
    where: { playerId: c.id },
    data: { rating: 1000, bestRating: 1000 },
  })

  await restoreTurns(a.id, 50)
  await call('scout-insufficient-turns', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('challenge-insufficient-turns', 'a', 'POST /pvp/challenge', { targetId: b.id })
  await restoreTurns(a.id, 10000)

  // 6. Scouting & scout notifications
  await call('scout-b', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('scout-c-by-a', 'a', 'POST /pvp/scout', { targetId: c.id })
  await call('scout-b-by-d', 'd', 'POST /pvp/scout', { targetId: b.id })

  await call('scout-notif-count-b', 'b', 'GET /pvp/notifications/scouts/count')
  const scoutNotifsB = await call('scout-notif-list-b', 'b', 'GET /pvp/notifications/scouts')
  const firstScoutId = scoutNotifsB?.notifications?.[0]?.id
  if (!firstScoutId) throw Error('expected scout notification id for player b')
  await call('scout-notif-read-one-b', 'b', 'POST /pvp/notifications/scouts/read', { ids: [firstScoutId] })
  await call('scout-notif-read-all-b', 'b', 'POST /pvp/notifications/scouts/read', {})
  await call('scout-notif-count-b-after', 'b', 'GET /pvp/notifications/scouts/count')

  // 7. Challenge, revenge, cooldown, and admin zero-rating/cooldown-bypass
  const matchAB = await call('challenge-a-vs-b', 'a', 'POST /pvp/challenge', { targetId: b.id })
  if (!matchAB?.matchId) throw Error('expected matchId from challenge-a-vs-b')

  await call('challenge-cooldown-a-vs-b', 'a', 'POST /pvp/challenge', { targetId: b.id })
  await call('ladder-a-excludes-cooldown', 'a', 'GET /pvp/ladder')

  // b challenges a back -> revenge (250 turns)
  // A winning attacker can receive 500 after the original has committed the match.
  await call('challenge-revenge-b-vs-a', 'b', 'POST /pvp/challenge', { targetId: a.id })

  // Use the second fight's defending-win seed for both so the post-win error
  // above cannot hide the admin's rating and cooldown exemptions.
  for (const i of [1, 2]) {
    const result = await call('challenge-admin-d-vs-b-' + i, 'd', 'POST /pvp/challenge', { targetId: b.id },
      i === 1 ? { headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-35a0a4b7c0f3' } } : {})
    if (!result?.matchId || result.attackerRatingChange !== 0 || result.defenderRatingChange !== 0)
      throw Error('Expected two unrated admin challenges without a cooldown')
  }

  // 8. Concurrent challenges from a and b on overlapping target c
  await db.player.updateMany({ where: { id: { in: [a.id, b.id] } }, data: { currentHp: 1, isRecovering: false } })
  await race('race-challenge-c', [
    ['a', 'POST /pvp/challenge', { targetId: c.id }],
    ['b', 'POST /pvp/challenge', { targetId: c.id }],
  ])
  const fights = await db.pvpMatch.count({ where: { defenderId: c.id } })
  if (fights !== 2) throw Error('expected two matches against c')

  // 9. History & match detail (including 404 and 403)
  await call('history-a-default', 'a', 'GET /pvp/history')
  await call('history-a-paged', 'a', 'GET /pvp/history?page=1&pageSize=2')
  await call('history-detail-a', 'a', `GET /pvp/history/${matchAB.matchId}`)
  await call('history-detail-forbidden-c', 'c', `GET /pvp/history/${matchAB.matchId}`)
  await call('history-detail-missing', 'a', `GET /pvp/history/${missing}`)

  // 10. Attack notifications
  await call('notif-count-c', 'c', 'GET /pvp/notifications/count')
  const notifsC = await call('notif-list-c', 'c', 'GET /pvp/notifications')
  const firstMatchNotifId = notifsC?.notifications?.[0]?.matchId
  if (!firstMatchNotifId) throw Error('expected attack notification matchId for player c')
  await call('notif-read-one-c', 'c', 'POST /pvp/notifications/read', { matchIds: [firstMatchNotifId] })
  await call('notif-read-all-c', 'c', 'POST /pvp/notifications/read', {})
  await call('notif-count-c-after', 'c', 'GET /pvp/notifications/count')
  await call('rating-a-final', 'a', 'GET /pvp/rating')
}
