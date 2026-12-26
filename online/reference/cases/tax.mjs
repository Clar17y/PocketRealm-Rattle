export default async function ({ db, users, call, now }) {
  const { a, b } = users
  const playerId = b.id
  const zoneId = b.currentZoneId
  const lastWeek = new Date(now.getTime() - 7 * 86400000)
  const { id: guildId } = await db.guild.create({ data: {
    name: 'Toll Keepers', tag: 'TOLL', leaderId: a.id, taxRate: 10, createdAt: lastWeek,
    members: { create: [
      { playerId: a.id, role: 'leader', joinedAt: lastWeek },
      { playerId, joinedAt: lastWeek, lastActiveAt: lastWeek },
    ] },
  } })
  const guild = () => db.guild.findUniqueOrThrow({ where: { id: guildId } })
  const member = () => db.guildMember.findUniqueOrThrow({ where: { playerId } })
  const bank = () => db.turnBank.findUniqueOrThrow({ where: { playerId } })
  async function spend(name, route, body, amount) {
    const before = await member()
    const { treasuryTurns } = await guild()
    const { currentTurns } = await bank()
    const result = await call(name, 'b', route, body)
    const spent = currentTurns - (await bank()).currentTurns
    if (spent <= 0 || Math.floor(spent / 10) !== amount ||
        (amount === 0 ? result?.tax !== null :
          result?.tax?.amount !== amount || result.tax.rate !== 10 || result.tax.guildId !== guildId))
      throw Error(name + ' did not report the expected tax on the turns spent')
    const after = await member()
    if ((await guild()).treasuryTurns !== treasuryTurns + amount ||
        after.totalTurnsContributed !== before.totalTurnsContributed + amount ||
        after.weeklyTurnsContributed !== before.weeklyTurnsContributed + amount)
      throw Error(name + ' did not credit the treasury and both contribution totals')
  }

  await db.player.update({ where: { id: playerId }, data: {
    currentZoneId: b.homeTownId, lastTravelledFromZoneId: null,
  } })
  const plank = await db.itemTemplate.findFirstOrThrow({ where: { name: 'Oak Plank' } })
  const recipe = await db.craftingRecipe.findFirstOrThrow({ where: { resultTemplateId: plank.id } })
  await db.item.create({ data: { ownerId: playerId, templateId: recipe.materials[0].templateId, quantity: 8 } })
  await spend('craft-below-threshold', 'POST /crafting/craft', { recipeId: recipe.id, quantity: 1 }, 0)
  const { xp } = await guild()
  await spend('craft-three-planks', 'POST /crafting/craft', { recipeId: recipe.id, quantity: 3 }, 1)
  if ((await guild()).xp <= xp) throw Error('Crafting did not earn guild XP')
  await spend('leave-town', 'POST /zones/travel', { zoneId }, 5)
  const copper = await db.resourceNode.findFirstOrThrow({ where: { zoneId, resourceType: 'Copper Ore' } })
  const node = await db.playerResourceNode.create({ data: {
    playerId, resourceNodeId: copper.id, remainingCapacity: 40,
  } })
  await spend('mine-copper', 'POST /gathering/mine', { playerNodeId: node.id, turns: 70 }, 6)
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  const beforeFight = await guild()
  const win = await call('defeat-mouse', 'b', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  if (win?.combat?.outcome !== 'victory' || (await guild()).xp <= beforeFight.xp)
    throw Error('The member did not win and earn guild XP')

  // The clock is fixed. The original increments even a stale weekly counter.
  await db.guildMember.update({ where: { playerId }, data: { lastActiveAt: lastWeek } })
  await spend('explore-odd-turns-new-week', 'POST /exploration/start', { zoneId, turns: 137 }, 13)
  if ((await member()).lastActiveAt <= lastWeek) throw Error('The new spend left the member inactive')
}
