export default async function ({ db, users, call, now, missing }) {
  // --- Quests: lazy generation & listing ---
  const qA = await call('quests-list-init', 'a', 'GET /quests')
  await call('quests-list-repeat', 'a', 'GET /quests')

  // --- Daily bonus refusals before dailies are claimed ---
  await call('bonus-no-dailies', 'c', 'POST /quests/bonus')
  await call('bonus-incomplete', 'a', 'POST /quests/bonus')

  // --- Quest reroll & refusals ---
  const dailyToReroll = qA.quests.find(q => q.cadence === 'daily' && q.status === 'active')
  if (!dailyToReroll) throw Error('Expected an active daily quest for user a')

  await call('reroll-missing', 'a', 'POST /quests/' + missing + '/reroll')
  await call('reroll-other-player', 'b', 'POST /quests/' + dailyToReroll.id + '/reroll')

  const rerolled = await call('reroll-daily', 'a', 'POST /quests/' + dailyToReroll.id + '/reroll')
  if (!rerolled.quest?.id) throw Error('Expected rerolled quest id')

  await call('reroll-no-rerolls', 'a', 'POST /quests/' + rerolled.quest.id + '/reroll')

  // Synthetic full weekly rotation for NO_ALTERNATIVES.
  const qB = await call('quests-list-b', 'b', 'GET /quests')
  const weeklyB = qB.quests.find(q => q.cadence === 'weekly' && q.status === 'active')
  if (!weeklyB) throw Error('Expected an active weekly quest for user b')

  const weeklyKeys = ['weekly_kills', 'weekly_gather', 'weekly_explore', 'weekly_craft']
  const otherWeeklyKeys = weeklyKeys.filter(k => k !== weeklyB.questKey)
  await db.playerQuest.createMany({
    data: otherWeeklyKeys.map(questKey => ({
      playerId: users.b.id,
      questKey,
      cadence: 'weekly',
      targetValue: 10,
      currentValue: 0,
      rewardAmount: 15,
      status: 'active',
      assignedAt: now,
      expiresAt: new Date(weeklyB.expiresAt),
    })),
  })
  await call('reroll-no-alternatives', 'b', 'POST /quests/' + weeklyB.id + '/reroll')

  // --- Quest claim & refusals ---
  await call('claim-active', 'a', 'POST /quests/' + rerolled.quest.id + '/claim')
  await call('claim-missing', 'a', 'POST /quests/' + missing + '/claim')

  const active = await db.playerQuest.findMany({
    where: { playerId: users.a.id, status: 'active' }, orderBy: { id: 'asc' },
  })
  for (const { id, targetValue } of active) {
    await db.playerQuest.update({ where: { id }, data: { status: 'completed', currentValue: targetValue, completedAt: now } })
  }

  const completedA = await db.playerQuest.findMany({
    where: { playerId: users.a.id, status: 'completed' },
    orderBy: [{ assignedAt: 'asc' }, { questKey: 'asc' }],
  })
  if (completedA.length === 0) throw Error('Expected completed quests for user a')

  await call('claim-other-player', 'b', 'POST /quests/' + completedA[0].id + '/claim')
  await call('reroll-completed', 'a', 'POST /quests/' + completedA[0].id + '/reroll')

  for (let i = 0; i < completedA.length; i++) {
    await call('claim-quest-' + i, 'a', 'POST /quests/' + completedA[i].id + '/claim')
  }
  await call('claim-already-claimed', 'a', 'POST /quests/' + completedA[0].id + '/claim')

  // --- Daily bonus claim & repeat refusal ---
  await call('bonus-claim', 'a', 'POST /quests/bonus')
  await call('bonus-already-claimed', 'a', 'POST /quests/bonus')

  // --- Achievements: setup unlocked achievements across reward types ---
  await db.playerAchievement.createMany({
    data: [
      { playerId: users.a.id, achievementId: 'combat_kills_100', unlockedAt: now },
      { playerId: users.a.id, achievementId: 'combat_kills_1000', unlockedAt: now },
      { playerId: users.a.id, achievementId: 'explore_zones_3', unlockedAt: now },
      { playerId: users.a.id, achievementId: 'family_vermin_5000', unlockedAt: now },
      { playerId: users.a.id, achievementId: 'combat_streak_10', unlockedAt: now },
    ],
  })

  await call('ach-list', 'a', 'GET /achievements')
  await call('ach-unclaimed-before', 'a', 'GET /achievements/unclaimed-count')

  await call('ach-claim-attr', 'a', 'POST /achievements/combat_kills_1000/claim')
  await call('ach-claim-turns', 'a', 'POST /achievements/explore_zones_3/claim')
  await call('ach-claim-item', 'a', 'POST /achievements/family_vermin_5000/claim')
  await call('ach-claim-empty', 'a', 'POST /achievements/combat_kills_100/claim')
  await call('ach-unclaimed-after', 'a', 'GET /achievements/unclaimed-count')

  await call('ach-claim-unknown', 'a', 'POST /achievements/nonexistent_ach/claim')
  await call('ach-claim-not-unlocked', 'a', 'POST /achievements/combat_kills_5000/claim')
  await call('ach-claim-already', 'a', 'POST /achievements/combat_kills_1000/claim')

  // --- Achievements: titles ---
  await call('ach-title-get-init', 'a', 'GET /achievements/title')
  await call('ach-title-set', 'a', 'PUT /achievements/title', { achievementId: 'combat_kills_1000' })
  await call('ach-title-get-set', 'a', 'GET /achievements/title')
  await call('ach-title-clear', 'a', 'PUT /achievements/title', { achievementId: null })

  await call('ach-title-unknown', 'a', 'PUT /achievements/title', { achievementId: 'nonexistent_ach' })
  await call('ach-title-no-reward', 'a', 'PUT /achievements/title', { achievementId: 'combat_kills_100' })
  await call('ach-title-not-unlocked', 'a', 'PUT /achievements/title', { achievementId: 'combat_kills_5000' })
}
