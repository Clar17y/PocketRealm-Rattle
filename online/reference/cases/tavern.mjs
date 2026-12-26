export default async function ({ db, users, call, now }) {
  const { a, b, c } = users
  const zoneId = a.currentZoneId
  const copper = await db.resourceNode.findFirstOrThrow({ where: { zoneId, resourceType: 'Copper Ore' } })
  const node = await db.playerResourceNode.create({ data: {
    playerId: a.id, resourceNodeId: copper.id, remainingCapacity: 40,
  } })
  await call('mine-for-achievement', 'a', 'POST /gathering/mine', { playerNodeId: node.id, turns: 60 })

  // Finishing a zone discovers its remaining neighbors even without an exit roll.
  const zone = await db.zone.findUniqueOrThrow({ where: { id: zoneId } })
  const turnsExplored = zone.turnsToExplore - 1
  await db.playerZoneExploration.upsert({
    where: { playerId_zoneId: { playerId: a.id, zoneId } },
    create: { playerId: a.id, zoneId, turnsExplored }, update: { turnsExplored },
  })
  await call('discover-neighbors', 'a', 'POST /exploration/start', { zoneId, turns: 100 })

  for (const [npcKey, eventType] of [['millbrook-quest-board', 'achievement'], ['town-guard', 'zone_discovery']]) {
    const activity = await db.chatActivity.findFirst({ where: { actorPlayerId: a.id, eventType } })
    if (!activity?.chatMessageId) throw Error('No announcement was posted for ' + eventType)
    const ask = (suffix, who) => call(npcKey + '-' + suffix, who, 'GET /chat/activity/npc-reaction?npcKey=' + npcKey)
    const first = await ask('first', 'b')
    if (!first?.reaction?.line || first.reaction.activityId !== activity.id || first.reaction.eventType !== eventType ||
        !await db.playerNpcActivityReaction.count({ where: { playerId: b.id, npcKey, activityId: activity.id } }))
      throw Error(npcKey + ' did not react to the announcement for the listener')
    if ((await ask('again', 'b'))?.reaction !== null) throw Error(npcKey + ' repeated the announcement')

    await db.chatActivity.update({ where: { id: activity.id }, data: {
      createdAt: new Date(now.getTime() - 3600000), expiresAt: new Date(now.getTime() - 1000),
    } })
    if ((await ask('expired', 'b'))?.reaction !== null || (await ask('expired-unseen', 'c'))?.reaction !== null ||
        await db.playerNpcActivityReaction.count({ where: { playerId: c.id, npcKey, activityId: activity.id } }))
      throw Error(npcKey + ' reacted after the announcement expired')
  }
}
