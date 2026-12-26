export default async function ({ db, users, call, now }) {
  const { a, b, c } = users
  const playerId = a.id
  const zoneId = a.currentZoneId
  // XP grants recalculate levels. Keep the level-20 fixture eligible for the Arena.
  await db.player.update({ where: { id: playerId }, data: {
    characterXp: 40000n, skills: { updateMany: { where: {}, data: { xp: 40000n } } },
  } })
  const state = await db.playerQuestState.upsert({ where: { playerId }, create: { playerId }, update: {} })

  // A single large roll completing a fresh quest would miss the partial update.
  async function play(name, targets, action, limit = 2) {
    const quests = []
    for (const [questKey, targetValue] of Object.entries(targets)) {
      const weekly = questKey.startsWith('weekly_')
      quests.push(await db.playerQuest.create({ data: {
        playerId, questKey, targetValue, rewardAmount: weekly ? 15 : 5,
        cadence: weekly ? 'weekly' : 'daily',
        filterValue: questKey === 'kill_prefix' ? 'tough' : null,
        expiresAt: new Date(now.getTime() + (weekly ? 7 : 1) * 86400000),
      } }))
    }
    const partial = new Set()
    for (let i = 1; i <= limit; i++) {
      await action(name + '-' + i, i)
      const pending = []
      for (const { id, questKey } of quests) {
        const row = await db.playerQuest.findUniqueOrThrow({ where: { id } })
        if (row.status === 'active') {
          if (row.currentValue > 0 && row.currentValue < row.targetValue) partial.add(id)
          pending.push(questKey)
        } else if (row.status !== 'completed' || !row.completedAt ||
                   row.currentValue !== row.targetValue || !partial.has(id)) {
          throw Error(questKey + ' did not progress through partial credit to completion')
        }
      }
      if (!pending.length) return quests[0]
      if (i === limit) throw Error('Quests still open after ' + name + ': ' + pending.join(', '))
    }
  }

  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  const family = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: mouse.id } })
  const kills = await play('clear-tough-mouse', { kill_mobs: 2, kill_prefix: 2, weekly_kills: 2 }, async name => {
    const site = await db.encounterSite.create({ data: {
      playerId, zoneId, mobFamilyId: family.mobFamilyId, name: 'Mouse Nest', size: 'small',
      currentRoom: 1, totalRooms: 1,
      mobs: { mobs: [{ slot: 1, mobTemplateId: mouse.id, role: 'trash', prefix: 'tough', status: 'alive', room: 1 }] },
    } })
    await call(name, 'a', 'POST /combat/sites/' + site.id + '/auto-resolve')
  })
  const reward = await call('claim-kills', 'a', 'POST /quests/' + kills.id + '/claim')
  if (reward?.tokensAwarded !== kills.rewardAmount || reward.newBalance !== state.questTokens + kills.rewardAmount ||
      (await db.playerQuest.findUniqueOrThrow({ where: { id: kills.id } })).status !== 'claimed')
    throw Error('Claiming the completed kill quest did not award its tokens')

  const copper = await db.resourceNode.findFirstOrThrow({ where: { zoneId, resourceType: 'Copper Ore' } })
  const node = await db.playerResourceNode.create({ data: {
    playerId, resourceNodeId: copper.id, remainingCapacity: 60,
  } })
  await play('mine', { gather_resources: 2, weekly_gather: 2 }, name =>
    call(name, 'a', 'POST /gathering/mine', { playerNodeId: node.id, turns: 30 }))

  await play('travel-road', { travel_zones: 2 }, (name, i) =>
    call(name, 'a', 'POST /zones/travel', { zoneId: i === 1 ? a.homeTownId : zoneId }))

  await play('explore-for-loot', { explore_turns: 800, weekly_explore: 1000, open_chests: 2 }, async name => {
    await db.turnBank.update({ where: { playerId }, data: { currentTurns: 10000 } })
    await db.player.update({ where: { id: playerId }, data: {
      currentZoneId: zoneId, currentHp: 104, currentStamina: 100, isRecovering: false, recoveryCost: null,
    } })
    await db.item.updateMany({ where: { ownerId: playerId, inStash: false, equipment: { none: {} } },
      data: { inStash: true } })
    const result = await call(name, 'a', 'POST /exploration/start', { zoneId, turns: 500 })
    if (!result?.logId) throw Error(name + ' failed to explore for hidden caches')
  }, 40)

  await db.player.update({ where: { id: playerId }, data: {
    currentZoneId: a.homeTownId, currentHp: 104, isRecovering: false, recoveryCost: null,
  } })
  await play('bet-red', { casino_bets: 2, casino_wager: 100 }, name =>
    call(name, 'a', 'POST /casino/roulette/bet', { betType: 'red', betValue: 'red', amount: 50 }))

  // Defending wins reach the route's progress hooks even when attacking wins fail.
  await play('defend-arena', { pvp_wins: 2, pvp_damage: 25 }, async (name, i) => {
    const attacker = i === 1 ? b : c
    await db.player.update({ where: { id: attacker.id }, data: {
      currentZoneId: attacker.homeTownId, currentHp: i === 1 ? 1 : 40, lastHpRegenAt: now,
    } })
    const match = await call(name, i === 1 ? 'b' : 'c', 'POST /pvp/challenge', { targetId: playerId })
    if (match?.winnerId !== playerId) throw Error(name + ' did not result in a defending win')
  })

  const sword = await db.itemTemplate.findFirstOrThrow({ where: { name: 'Wooden Sword' } })
  const recipe = await db.craftingRecipe.findFirstOrThrow({ where: { resultTemplateId: sword.id } })
  await db.playerSkill.update({ where: { playerId_skillType: { playerId, skillType: recipe.skillType } },
    data: { level: 50, xp: 250000n } })
  await db.item.create({ data: { ownerId: playerId, templateId: recipe.materials[0].templateId, quantity: 1440 } })
  let previousBatch
  await play('craft-swords', { craft_items: 24, weekly_craft: 4 }, async name => {
    if (previousBatch) await db.item.updateMany({ where: { id: { in: previousBatch } }, data: { inStash: true } })
    const result = await call(name, 'a', 'POST /crafting/craft', { recipeId: recipe.id, quantity: 12 })
    if (!result?.crafted) throw Error(name + ' failed to craft swords')
    previousBatch = result.crafted.craftedItemIds
  }, 40)
}
