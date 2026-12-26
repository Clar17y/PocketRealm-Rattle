export default async function ({ db, users, call, now }) {
  const { a, b, c } = users
  const zoneId = a.currentZoneId
  // Keep the defender's level through mining and exploration XP grants.
  await db.player.update({ where: { id: a.id }, data: { characterXp: 40000n } })
  const weekStartedAt = new Date(now)
  weekStartedAt.setUTCHours(0, 0, 0, 0)
  weekStartedAt.setUTCDate(weekStartedAt.getUTCDate() - (weekStartedAt.getUTCDay() + 6) % 7)
  const keys = ['kill_count', 'kill_family', 'boss_rounds', 'craft_items', 'craft_rare',
    'gather_actions', 'exploration_turns', 'pvp_wins']
  const { id: guildId } = await db.guild.create({ data: {
    name: 'Wayfarers', tag: 'WAYS', leaderId: a.id, taxRate: 0,
    members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: b.id }] },
    contracts: { create: keys.map(contractKey => ({
      contractKey, weekStartedAt, expiresAt: new Date(weekStartedAt.getTime() + 7 * 86400000),
      targetValue: contractKey === 'gather_actions' ? 2 : 1000,
      rewardGuildXp: 50, rewardTreasuryTurns: 125, rewardRenown: 7,
    })) },
  } })
  const guild = () => db.guild.findUniqueOrThrow({ where: { id: guildId } })
  const contract = contractKey => db.guildContract.findFirstOrThrow({ where: { guildId, contractKey } })
  const copper = await db.resourceNode.findFirstOrThrow({ where: { zoneId, resourceType: 'Copper Ore' } })
  // The miner already earned Dedicated. Its chat announcement would race the
  // guild's asynchronous completion notifications on the second action.
  await db.playerAchievement.create({ data: { playerId: b.id, achievementId: 'skill_any_10' } })
  const before = await guild()
  for (const [i, who] of ['a', 'b', 'a'].entries()) {
    const node = await db.playerResourceNode.create({ data: {
      playerId: users[who].id, resourceNodeId: copper.id, remainingCapacity: 40,
    } })
    const mine = await call(['start-gathering', 'finish-gathering', 'mine-after-reward'][i],
      who, 'POST /gathering/mine', { playerNodeId: node.id, turns: 30 })
    const row = await contract('gather_actions')
    const after = await guild()
    const paid = i === 0 ? 0 : 1
    if (!mine?.logId || row.currentValue !== Math.min(i + 1, 2) || row.status !== (paid ? 'completed' : 'active') ||
        after.treasuryTurns !== before.treasuryTurns + paid * row.rewardTreasuryTurns ||
        after.renown !== before.renown + paid * row.rewardRenown ||
        after.xp !== before.xp + BigInt(paid * row.rewardGuildXp) ||
        await db.guildLog.count({ where: { guildId, eventType: 'contract_completed' } }) !== paid)
      throw Error('Gathering action ' + (i + 1) + ' did not advance or pay the contract exactly once')
  }

  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  await call('hunt-mouse', 'b', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  for (const key of ['kill_count', 'kill_family']) {
    if ((await contract(key)).currentValue !== 1) throw Error('The kill did not advance ' + key)
  }
  await call('explore-for-contract', 'a', 'POST /exploration/start', { zoneId, turns: 100 })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const spawn = await call('spawn-wolf', 'd', 'POST /admin/boss/spawn', { mobTemplateId: wolf.id, zoneId })
  if (!spawn?.encounter?.id) throw Error('Could not spawn the contract boss')
  await call('join-boss-round', 'b', 'POST /boss/' + spawn.encounter.id + '/signup', {})

  await db.player.update({ where: { id: c.id }, data: {
    currentZoneId: c.homeTownId, currentHp: 1, lastHpRegenAt: now,
  } })
  await call('defend-arena', 'c', 'POST /pvp/challenge', { targetId: a.id })

  await db.player.update({ where: { id: a.id }, data: { currentZoneId: a.homeTownId } })
  const sword = await db.itemTemplate.findFirstOrThrow({ where: { name: 'Wooden Sword' } })
  const recipe = await db.craftingRecipe.findFirstOrThrow({ where: { resultTemplateId: sword.id } })
  await db.playerSkill.update({ where: { playerId_skillType: { playerId: a.id, skillType: recipe.skillType } },
    data: { level: 50, xp: 250000n } })
  await db.item.create({ data: { ownerId: a.id, templateId: recipe.materials[0].templateId, quantity: 1440 } })
  for (let i = 1; i <= 40; i++) {
    const result = await call('craft-for-rarity-' + i, 'a', 'POST /crafting/craft', { recipeId: recipe.id, quantity: 12 })
    if (!result?.crafted) throw Error('Could not craft weapons for the guild')
    if ((await contract('craft_rare')).currentValue > 0) break
    await db.item.updateMany({ where: { id: { in: result.crafted.craftedItemIds } }, data: { inStash: true } })
  }
  const list = await call('read-weekly-contracts', 'b', 'GET /guild/' + guildId + '/contracts')
  for (const key of keys) {
    if (!list?.contracts?.some(row => row.contractKey === key && row.currentValue > 0))
      throw Error('The weekly contract did not advance for ' + key)
  }
}
