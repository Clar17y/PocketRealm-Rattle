export default async function ({ db, users, call }) {
  const { a } = users
  const playerId = a.id
  const zoneId = a.currentZoneId
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  const fight = (name, who) => call(name, who, 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  const template = name => db.itemTemplate.findFirstOrThrow({ where: { name } })
  await db.playerSkill.updateMany({ where: { playerId: { in: [users.b.id, users.c.id] } }, data: { xp: 40000n } })

  // Defend only while the five-round effect is live, then attack on expiry.
  for (const [who, effectName, actionId] of [
    ['b', 'Elixir of Power', 'use_elixir_of_power'], ['c', 'Resist Potion', 'use_resist_potion'],
  ]) {
    const potion = await template(effectName)
    const stack = await db.item.create({ data: { ownerId: users[who].id, templateId: potion.id, quantity: 2 } })
    const slots = [{ sortOrder: 0, actionId }]
    for (let sortOrder = 1; sortOrder <= 15; sortOrder++) {
      slots.push({ sortOrder, actionId: 'light_attack', condition: { type: 'has_buff', effectName }, thenActionId: 'defend' })
    }
    const rotation = await call('prepare-potion-' + who, who, 'POST /templates', { name: effectName, slots })
    if (!rotation?.id) throw Error('Could not prepare the rotation for ' + effectName)
    for (let i = 1; i <= 3; i++) {
      const combat = (await fight('drink-' + who + '-' + i, who))?.combat
      const item = await db.item.findUnique({ where: { id: stack.id } })
      const action = round => combat?.log.find(e => e.round === round && e.combatantAAction)?.combatantAAction
      if (!combat || (i === 1 ? item?.quantity !== 1 : item !== null))
        throw Error(effectName + ' did not count down in the backpack')
      if (i <= 2) {
        if (combat.potionsConsumed.length !== 1 || combat.potionsConsumed[0].templateId !== potion.id ||
            action(1) !== actionId || ![2, 3, 4, 5].every(r => action(r) === 'defend') || action(6) !== 'light_attack')
          throw Error(effectName + ' did not apply and expire during combat')
      } else if (combat.potionsConsumed.length || action(1) !== 'defend' || action(2) !== 'light_attack') {
        throw Error('An empty stack still affected combat for ' + effectName)
      }
    }
  }

  // Start near the end of each seeded scroll, keeping its real bonus.
  async function activate(types) {
    for (const buffType of types) {
      const shop = await db.shopItem.findFirstOrThrow({ where: { buffType, enabled: true } })
      await db.playerBuff.create({ data: {
        playerId, buffType, shopItemId: shop.id, bonusValue: shop.buffValue, remainingUses: Math.min(2, shop.buffUses),
      } })
    }
  }
  async function check(buffType, uses) {
    const row = await db.playerBuff.findUnique({ where: { playerId_buffType: { playerId, buffType } } })
    if (uses ? row?.remainingUses !== uses : row !== null)
      throw Error(buffType + ' did not reach ' + uses + ' remaining uses')
  }
  async function countdown(types, action) {
    await activate(types)
    for (let i = 1; i <= 3; i++) {
      const result = await action(i)
      if (!result?.logId) throw Error('Failed to exercise ' + types.join(', '))
      for (const type of types) await check(type, Math.max(0, 2 - i))
    }
  }

  const copper = await db.resourceNode.findFirstOrThrow({ where: { zoneId, resourceType: 'Copper Ore' } })
  const node = await db.playerResourceNode.create({ data: {
    playerId, resourceNodeId: copper.id, remainingCapacity: 80,
  } })
  await countdown(['gathering_yield', 'xp_boost'], i =>
    call('mine-' + i, 'a', 'POST /gathering/mine', { playerNodeId: node.id, turns: 90 }))
  await countdown(['combat_damage', 'combat_defence', 'durability_shield'], i => fight('fight-' + i, 'a'))

  await db.player.update({ where: { id: playerId }, data: { currentZoneId: a.homeTownId } })
  const sword = await template('Wooden Sword')
  const recipe = await db.craftingRecipe.findFirstOrThrow({ where: { resultTemplateId: sword.id } })
  await db.item.create({ data: { ownerId: playerId, templateId: recipe.materials[0].templateId, quantity: 9 } })
  await countdown(['crafting_crit'], i =>
    call('craft-' + i, 'a', 'POST /crafting/craft', { recipeId: recipe.id, quantity: 1 }))

  // Luck is spent on every attempt. Protection is spent only on failure.
  await activate(['forge_luck', 'forge_protection'])
  await db.turnBank.update({ where: { playerId }, data: { currentTurns: 40000 } })
  let protectedUses = 1
  const blade = () => db.item.create({ data: {
    ownerId: playerId, templateId: sword.id, rarity: 'rare', currentDurability: 100, maxDurability: 100,
  } })
  for (let i = 1; i <= 40; i++) {
    const item = await blade()
    const sacrifice = await blade()
    const result = await call('forge-' + i, 'a', 'POST /crafting/forge/upgrade', {
      itemId: item.id, sacrificialItemId: sacrifice.id,
    })
    const forge = result?.forge
    if (typeof forge?.success !== 'boolean' || forge.protected !== (!forge.success && protectedUses === 1))
      throw Error('Unexpected forge protection on attempt ' + i)
    const afterBoth = i > 2 && !protectedUses
    if (!forge.success) protectedUses = 0
    await check('forge_luck', Math.max(0, 2 - i))
    await check('forge_protection', protectedUses)
    if (afterBoth && !forge.success) {
      if (!forge.destroyed || await db.item.findUnique({ where: { id: item.id } }))
        throw Error('The unprotected forge failure did not destroy the sword')
      const remaining = await call('read-empty-buffs', 'a', 'GET /player/buffs')
      if (remaining?.buffs?.length !== 0) throw Error('The player still has scroll buffs after their last uses')
      return
    }
    await db.item.updateMany({ where: { id: item.id }, data: { inStash: true } })
  }
  throw Error('The forge did not fail both with and without protection')
}
