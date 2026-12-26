export default async function ({ db, users, call, now }) {
  const zoneId = users.a.currentZoneId
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const team = ['a', 'b']
  async function spawn(name) {
    const result = await call(name, 'd', 'POST /admin/boss/spawn', { mobTemplateId: wolf.id, zoneId })
    if (!result?.encounter?.id) throw Error(name + ' did not create a boss encounter')
    return result.encounter.id
  }

  async function round(id, name, roundNumber, hp) {
    for (const who of team) {
      const signup = await call(name + '-join-' + who, who, 'POST /boss/' + id + '/signup', {})
      if (signup?.participant?.roundNumber !== roundNumber) throw Error(name + ' missed a signup for ' + who)
    }
    // Synthetic wounds and a due round exercise the real resolver.
    await db.bossEncounter.update({ where: { id }, data: {
      currentHp: hp, maxHp: 300, nextRoundAt: new Date(now.getTime() - 60000),
    } })
    const result = await call(name + '-resolve', 'a', 'GET /boss/' + id)
    const row = await db.bossEncounter.findUniqueOrThrow({ where: { id } })
    if (result?.encounter?.roundNumber !== roundNumber || row.roundNumber !== roundNumber)
      throw Error(name + ' did not resolve the due round')
    return row
  }

  const id = await spawn('spawn-wounded-wolf')
  let boss
  for (let i = 1; i <= 40; i++) {
    boss = await round(id, 'finish-wolf-' + i, i, 1)
    if (boss.status === 'defeated') break
  }
  const event = await db.worldEvent.findUniqueOrThrow({ where: { id: boss.eventId } })
  if (boss.status !== 'defeated' || boss.currentHp !== 0 || !boss.killedBy || boss.nextRoundAt ||
      event.status !== 'completed') throw Error('The kill did not close the boss encounter and event')
  for (const who of team) {
    const playerId = users[who].id
    const reward = boss.rewardsByPlayer?.[playerId]
    const trophy = reward?.loot.find(item => item.itemName === 'Alpha Wolf Fang')
    if (!trophy || !(reward.xp.rawXp > 0) ||
        !await db.item.count({ where: { ownerId: playerId, templateId: trophy.itemTemplateId, quantity: { gte: trophy.quantity } } }) ||
        !await db.playerAchievement.count({ where: { playerId, achievementId: 'combat_boss_1' } }))
      throw Error('Missing XP, trophy or first boss achievement for ' + who)
    const view = await call('read-rewards-' + who, who, 'GET /boss/' + id)
    if (view?.myRewards?.xp?.rawXp !== reward.xp.rawXp) throw Error('Missing personal boss rewards for ' + who)
  }
  for (const scope of ['global', 'zone']) {
    if (!await db.chatActivity.count({ where: { scope, zoneId, eventType: 'boss_defeat', subjectName: wolf.name } }))
      throw Error('The boss kill had no ' + scope + ' announcement')
  }
  const publicView = await call('read-as-bystander', 'c', 'GET /boss/' + id)
  if (publicView?.encounter?.status !== 'defeated' || publicView.myRewards !== null ||
      publicView.encounter.rewardsByPlayer) throw Error('The bystander did not get the public defeat view')

  const second = await spawn('spawn-fresh-wolf')
  for (let i = 1; i <= 40; i++) {
    // Skip straight to a party attack without a matching history of prior rounds.
    // Every fourth action hits the entire party. Either player may dodge.
    const roundNumber = 4 * i
    await db.bossEncounter.update({ where: { id: second }, data: { roundNumber: roundNumber - 1 } })
    await db.player.updateMany({ where: { id: { in: team.map(who => users[who].id) } },
      data: { currentHp: 1, lastHpRegenAt: now } })
    const raid = await round(second, 'face-pack-attack-' + i, roundNumber, 300)
    const down = await db.bossParticipant.count({ where: {
      encounterId: second, roundNumber, status: 'knocked_out',
    } })
    if (down !== 2) continue
    const ongoing = await db.worldEvent.findUniqueOrThrow({ where: { id: raid.eventId } })
    if (raid.status !== 'waiting' || raid.currentHp <= 0 || ongoing.status !== 'active' || raid.rewardsByPlayer)
      throw Error('The wiped raid did not leave an active boss waiting for challengers')
    return
  }
  throw Error('The wolf never knocked out both participants in one round')
}
