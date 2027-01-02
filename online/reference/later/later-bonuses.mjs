import assert from 'node:assert/strict'
import { draws, itemFixtures, stateFixtures } from '../fixtures.mjs'

// One piece for every slot, for weapons and gloves of every style, and for both ends of the levels. The plain gloves have neither
// power nor a weight class, so they can get all three kinds of power. The Wraith's bow has two kinds.
const GEAR = ['Mithril Blade', 'Wraith Bow', 'Copper Dagger', 'Hydra Scale Shield', 'Mithril Helm', 'Copper Chainmail', 'Spectral Pants',
  'Croc Scale Boots', 'Mithril Gauntlets', 'Naga Scale Gloves', 'Spectral Gloves', 'Plain Gloves', 'Mithril Belt',
  'Coven Amulet', 'Ancient Ring', 'Copper Charm', "Ranger's Haversack", 'Cloth Satchel']
const BONUSES = ['attack', 'rangedPower', 'magicPower', 'accuracy', 'armor', 'magicDefence', 'health', 'dodge', 'luck', 'critChance',
  'critDamage', 'inventorySlots']

/** Every way to a piece of gear gives it bonuses that fit its slot, its level, its weight class and what it already has. */
export default async function ({ db, users, call, now }) {
  const { a, b, c } = users
  const { setTurns, setZone } = stateFixtures(db)
  const { findTemplate, findRecipeByResult, giveItem } = itemFixtures(db)
  const ok = (name, who, route, body, more) => call(name, who, route, body, { expected: '200', ...more })
  const heal = () => db.player.updateMany({ where: { id: { in: [a.id, b.id] } }, data: { currentHp: 400, lastHpRegenAt: now,
    currentStamina: 200, lastStaminaRegenAt: now } })

  // New pieces have random ids. With these dice no two pieces of an answer are equal, so every one of them can be told apart.
  const differ = items => assert.equal(new Set(items.map(({ rarity, bonusStats }) => rarity + JSON.stringify(bonusStats))).size, items.length)

  // The server keeps what it reads for a while, and here the clock stands still. So the number of caches and all gear come first.
  await db.gameNumber.create({ data: { key: 'EXPLORATION_CONSTANTS.HIDDEN_CACHE_CHANCE', value: 0.01, lowest: 0, highest: 1,
    whole: false, note: 'Trial' } })
  const { id: handle } = await db.itemTemplate.create({ data: { id: 'loose_handle', name: 'Loose Handle', itemType: 'weapon', tier: 1,
    requiredLevel: 1, baseStats: { attack: 1 }, maxDurability: 10 } })
  await db.itemTemplate.create({ data: { id: 'plain_gloves', name: 'Plain Gloves', itemType: 'armor', slot: 'gloves', tier: 4,
    requiredLevel: 20, baseStats: { armor: 2 }, maxDurability: 10 } })
  // Fights list the gear that they wear off in no certain order. So whoever fights has a single piece.
  const wear = async ({ id: playerId }, gear) => {
    await db.playerEquipment.updateMany({ where: { playerId }, data: { itemId: null } })
    for (const [slot, [name, bonusStats]] of Object.entries(gear)) {
      const { id: itemId } = await giveItem(playerId, (await findTemplate(name)).id,
        { rarity: 'rare', bonusStats, currentDurability: 200, maxDurability: 200 })
      await db.playerEquipment.update({ where: { playerId_slot: { playerId, slot } }, data: { itemId } })
    }
    await db.player.update({ where: { id: playerId }, data: { attributes: { vitality: 60, strength: 90, dexterity: 0, intelligence: 0,
      luck: 10, evasion: 0 } } })
  }
  // One of the two hunters has room for everything that follows.
  await wear(a, { belt: ['Mithril Belt', { attack: 60, armor: 40, health: 60, inventorySlots: 500 }] })
  await wear(b, { belt: ['Mithril Belt', { attack: 60, armor: 40, health: 60 }] })
  // The Arena counts only the strongest of the three kinds of power on a piece.
  await wear(c, { neck: ['Iron Chain', { magicPower: 7, luck: 1 }], ring: ['Iron Band', { attack: 9, rangedPower: 12, magicPower: 3, health: 2 }] })

  // A monster that always leaves twelve pieces. For the second hunter they wait outside of the full bag.
  const { id: mobTemplateId, zoneId: grove } = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Treant Patriarch', isExpeditionMob: false } })
  for (const name of ['Iron Band', 'Iron Breastplate'])
    await db.dropTable.create({ data: { mobTemplateId, itemTemplateId: (await findTemplate(name)).id, dropChance: 1, minQuantity: 6, maxQuantity: 6 } })
  const hunt = async who => {
    await setZone(users[who], grove)
    await heal()
    const { combat, pendingLootSessionId } = await ok('hunt-' + who, who, 'POST /combat/start', { zoneId: grove, mobTemplateId })
    assert.equal(combat.outcome, 'victory')
    return pendingLootSessionId
  }
  await hunt('a')
  const held = await db.item.count({ where: { ownerId: b.id, equipment: { none: {} } } })
  await db.item.createMany({ data: Array.from({ length: 24 - held }, () => ({ ownerId: b.id, templateId: handle })) })
  await ok('outside', 'b', 'GET /inventory/loot/' + await hunt('b'))

  // Hidden caches.
  const { id: caverns } = await db.zone.findFirstOrThrow({ where: { name: 'Crystal Caverns' } })
  await setZone(a, caverns)
  for (const n of [1, 2, 3]) {
    await heal()
    await setTurns(a, 10000)
    await ok('caches-' + n, 'a', 'POST /exploration/start', { zoneId: caverns, turns: 1000 }, draws('0000b0005e0' + n))
  }

  // The workshop, where a scroll makes every piece a better one.
  await setZone(a, a.homeTownId)
  const scroll = async (buffType, bonusValue) => {
    const { id: shopItemId } = await db.shopItem.findFirstOrThrow({ where: { buffType } })
    await db.playerBuff.deleteMany({ where: { playerId: a.id } })
    await db.playerBuff.create({ data: { playerId: a.id, shopItemId, buffType, remainingUses: 100, bonusValue } })
  }
  await scroll('crafting_crit', 1)
  for (const [name, result] of Object.entries({ staves: 'Crystal Staff', rings: 'Mithril Ring', caps: 'Croc Scale Cap' })) {
    const recipe = await findRecipeByResult(result)
    for (const { templateId, quantity } of recipe.materials) await giveItem(a.id, templateId, { quantity: quantity * 5 })
    const { stateUpdates } = await ok(name, 'a', 'POST /crafting/craft', { recipeId: recipe.id, quantity: 5 }, draws('0000b000702b'))
    assert.equal(stateUpdates.inventoryAdded.length, 5)
    differ(stateUpdates.inventoryAdded)
  }

  // The forge adds one bonus at a time, or draws all of them again. Old bonuses stay until then, also those that the slot no longer offers.
  await scroll('forge_luck', 20)
  const upgrade = async (name, template, rarity, bonusStats) => {
    const { id: templateId } = await findTemplate(template)
    const piece = more => giveItem(a.id, templateId, { rarity, currentDurability: 50, maxDurability: 100, ...more })
    const { id: itemId } = await piece({ bonusStats })
    for (let n = 1; rarity !== 'legendary'; n++) {
      const { id: sacrificialItemId } = await piece()
      const { forge } = await ok(name + '-' + n, 'a', 'POST /crafting/forge/upgrade', { itemId, sacrificialItemId })
      rarity = forge.toRarity
    }
    const { id: sacrificialItemId } = await piece()
    await ok(name + '-again', 'a', 'POST /crafting/forge/reroll', { itemId, sacrificialItemId })
  }
  await setTurns(a, 40000)
  await upgrade('blade', 'Mithril Blade', 'common')
  await upgrade('satchel', 'Cloth Satchel', 'common')
  await upgrade('charm', 'Ancient Charm', 'rare', { attack: 5, luck: 2 })
  await upgrade('helm', 'Iron Helm', 'rare', { armor: 2, critDamage: 0.1 })

  // The office gives away the best there is. Nobody can wear the handle, so it gets no bonuses, and the chainmail always gets the same.
  for (const [n, name] of ['Loose Handle', ...GEAR].entries()) {
    const { id: templateId } = await findTemplate(name)
    const quantity = ['Loose Handle', 'Copper Chainmail'].includes(name) ? 1 : 3
    await ok('gift-' + n, 'd', 'POST /admin/items/grant', { templateId, rarity: 'legendary', quantity }, draws('0000b000' + (0x6002 + n).toString(16)))
    const given = await db.item.findMany({ where: { ownerId: users.d.id, templateId, rarity: 'legendary' } })
    assert.equal(given.length, quantity)
    assert(given.every(item => templateId === handle ? !item.bonusStats : item.bonusStats))
    differ(given)
  }
  const gifts = await db.item.findMany({ where: { rarity: 'legendary', bonusStats: { not: null } } })
  const rolled = new Set(gifts.flatMap(item => Object.keys(item.bonusStats)))
  assert.deepEqual(BONUSES.filter(stat => !rolled.has(stat)), [])

  // Vex describes both shields by their new values. He also lists what the bag holds, and this bag holds a single piece.
  for (const [name, baseStats] of Object.entries({
    'Wayfarer Aegis': { accuracy: 8, armor: 3, health: 5 }, 'Spiritbound Aegis': { accuracy: 9, armor: 5, health: 6 },
  })) await db.itemTemplate.updateMany({ where: { name }, data: { baseStats } })
  await setZone(c, c.homeTownId)
  await ok('vex', 'c', 'GET /vex/exchanges')
  await ok('scout', 'a', 'POST /pvp/scout', { targetId: c.id })
}
