import assert from 'node:assert/strict'
import { createCopperNode, draws, itemFixtures, stateFixtures } from '../fixtures.mjs'

// What two and three pieces of each set give. All are different, so that no two can be taken for each other.
const NUMBERS = { MIGHT: [12, 30], STONE: [21, 45], WIND: [7, 16], FORTUNE: [5, 13] }
// Every hero wears another set.
const HEROES = {
  a: { weapon: 'Willow Warbow', plan: ['aimed_shot', 'normal_attack'], points: { vitality: 30, dexterity: 40 },
    jewels: ["Warlord's Signet", 'Coven Amulet', 'Storm Crystal Charm'] },
  b: { weapon: 'Wooden Sword', plan: ['defend', 'normal_attack'], points: { vitality: 40, strength: 30 },
    jewels: ['Golem Band', 'Primordial Shard Necklace', 'Crystal Core Charm'] },
  c: { weapon: 'Elderwood Staff', plan: ['fire_bolt', 'minor_heal'], points: { vitality: 30, intelligence: 40, luck: 10 },
    jewels: ['Pixie Dust Ring', 'Clover Pendant', 'Goblin Trinket Charm'] },
  d: { weapon: 'Iron Longsword', plan: ['cleave', 'normal_attack'], points: { vitality: 40, strength: 40, evasion: 30 },
    jewels: ["Naga Queen's Ring", 'Windsong Necklace', "Windcaller's Charm"] },
}
const SLOTS = ['ring', 'neck', 'charm']
// So little is left of the archer's charm that it breaks in the fight with the beast. Then two pieces give the small bonus.
const NEARLY_BROKEN = { 'Storm Crystal Charm': 0.29 }
const LEARNED = { melee_cleave: 1, ranged_aimed_shot: 1, magic_fire_bolt: 1, magic_minor_heal: 1 }

/** Four jewellery sets at work: health, an opponent's power, fights, duels, a trip, mining, the workshop, the forge, a world boss and a raid. */
export default async function ({ db, users, call, now }) {
  const { a, b, c } = users
  const { setTurns, setZone } = stateFixtures(db)
  const { findTemplate, findRecipeByResult, giveItem } = itemFixtures(db)
  const woods = a.currentZoneId
  const ok = (name, who, route, body, more) => call(name, who, route, body, { expected: '200', ...more })

  // The server keeps what it reads for a while, and here the clock stands still. So numbers, gear and plans come first.
  const numbers = Object.entries(NUMBERS).flatMap(([set, [small, big]]) => [[set + '_SMALL_BONUS', small], [set + '_BIG_BONUS', big]])
  await db.gameNumber.createMany({ data: [['CHARACTER_CONSTANTS.CRIT_CHANCE_PER_LUCK', 0.015], ...numbers.map(([name, value]) =>
    ['JEWELLERY_SET_CONSTANTS.' + name, value])].map(([key, value]) => ({ key, value, lowest: 0, highest: 100, whole: Number.isInteger(value), note: 'Trial' })) })
  for (const [name, slot, baseStats] of [['Golem Band', 'ring', { health: 12 }], ['Windsong Necklace', 'neck', { dodge: 3, health: 4 }],
    ['Clover Pendant', 'neck', { luck: 5, health: 8 }]])
    await db.itemTemplate.create({ data: { name, itemType: 'armor', slot, tier: 4, requiredLevel: 20, baseStats, maxDurability: 120 } })
  const bag = {}
  for (const [who, { weapon, plan, points, jewels }] of Object.entries(HEROES)) {
    const { id: playerId } = users[who]
    await db.playerEquipment.updateMany({ where: { playerId }, data: { itemId: null } })
    const { id: itemId } = await giveItem(playerId, (await findTemplate(weapon)).id, { rarity: 'common', currentDurability: 200, maxDurability: 200 })
    await db.playerEquipment.update({ where: { playerId_slot: { playerId, slot: 'main_hand' } }, data: { itemId } })
    await db.player.update({ where: { id: playerId }, data: { attributes: { vitality: 0, strength: 0, dexterity: 0, intelligence: 0, luck: 0, evasion: 0, ...points } } })
    await db.skillPointAllocation.create({ data: { playerId, allocations: LEARNED } })
    await db.combatTemplate.create({ data: { playerId, name: 'Plan', isActive: true,
      slots: { create: plan.map((actionId, sortOrder) => ({ actionId, sortOrder })) } } })
    bag[who] = []
    for (const name of jewels)
      bag[who].push((await giveItem(playerId, (await findTemplate(name)).id,
        { rarity: 'common', currentDurability: NEARLY_BROKEN[name] ?? 100, maxDurability: 100 })).id)
  }

  // Everybody puts a set on, piece by piece.
  for (const who of Object.keys(HEROES)) {
    await db.player.update({ where: { id: users[who].id }, data: { currentHp: 100, lastHpRegenAt: now } })
    for (const [n, slot] of SLOTS.entries()) {
      await ok(`wear-${who}-${slot}`, who, 'POST /equipment/equip', { itemId: bag[who][n], slot })
      await ok(`health-${who}-${slot}`, who, 'GET /hp')
    }
  }
  const fresh = who => db.player.update({ where: { id: users[who].id }, data: { currentHp: 200, isRecovering: false, recoveryCost: null,
    lastHpRegenAt: now, currentStamina: 120, lastStaminaRegenAt: now, currentMana: 80, lastManaRegenAt: now } })
  const all = async zone => {
    for (const who of Object.keys(HEROES)) {
      await setZone(users[who], zone)
      await setTurns(users[who], 10000)
      await fresh(who)
    }
  }

  // Everybody looks at the next one and fights in town.
  await all(a.homeTownId)
  const next = { a: 'b', b: 'c', c: 'd', d: 'a' }
  const { id: alpha, zoneId: plains } = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Pack Alpha', isExpeditionMob: false } })
  await db.playerBestiary.createMany({ data: Object.keys(HEROES).map(who => ({ playerId: users[who].id, mobTemplateId: alpha })), skipDuplicates: true })
  for (const [who, other] of Object.entries(next)) {
    await ok('scout-' + who, who, 'POST /pvp/scout', { targetId: users[other].id })
    await ok('training-' + who, who, 'POST /training/fight', { mobTemplateId: alpha })
  }
  for (const [who, other] of Object.entries({ a: 'b', c: 'a' })) {
    for (const hero of [who, other]) await fresh(hero)
    await ok('challenge-' + who, who, 'POST /pvp/challenge', { targetId: users[other].id })
  }

  // A beast and a trip.
  await all(plains)
  for (const who of Object.keys(HEROES)) await ok('beast-' + who, who, 'POST /combat/start', { zoneId: plains, mobTemplateId: alpha })
  await all(woods)
  await ok('explore', 'a', 'POST /exploration/start', { zoneId: woods, turns: 1000 }, draws('0000a77b0001'))

  // Fortune helps at the rock, in the workshop and at the forge. With these dice the first of two swords is better only because of the set.
  // And an opponent sees that the archer's charm is broken.
  const { id: playerNodeId } = await createCopperNode(db, woods, c.id, 500)
  await ok('mine', 'c', 'POST /gathering/mine', { playerNodeId, turns: 600 })
  await all(a.homeTownId)
  await ok('scout-d-again', 'd', 'POST /pvp/scout', { targetId: a.id })
  const recipe = await findRecipeByResult('Wooden Sword')
  for (const { templateId, quantity } of recipe.materials) await giveItem(c.id, templateId, { quantity: quantity * 2 })
  await ok('swords', 'c', 'POST /crafting/craft', { recipeId: recipe.id, quantity: 2 }, draws('0000046a9313'))
  const { id: templateId } = await findTemplate('Iron Helm')
  const [helm, spare] = [await giveItem(c.id, templateId, { rarity: 'common' }), await giveItem(c.id, templateId, { rarity: 'common' })]
  await ok('forge', 'c', 'POST /crafting/forge/upgrade', { itemId: helm.id, sacrificialItemId: spare.id })

  // Two rounds of a world boss.
  await all(woods)
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isExpeditionMob: false } })
  const { encounter: { id } } = await ok('boss', 'd', 'POST /admin/boss/spawn', { mobTemplateId: wolf.id, zoneId: woods })
  for (let round = 1; round <= 2; round++) {
    for (const who of Object.keys(HEROES)) {
      await fresh(who)
      await ok(`boss-${round}-${who}`, who, `POST /boss/${id}/signup`, {})
    }
    await db.bossEncounter.update({ where: { id }, data: { nextRoundAt: new Date(now.getTime() - 60000) } })
    await ok('boss-' + round, 'a', 'GET /boss/' + id)
  }

  // A raid.
  await db.guild.create({ data: { name: 'Hill Watch', tag: 'HILL', leaderId: a.id, treasuryTurns: 200000, members: {
    create: Object.keys(HEROES).map(who => ({ playerId: users[who].id, role: who === 'a' ? 'leader' : 'member' })) } } })
  const { expedition } = await call('launch', 'a', 'POST /expedition/launch', { tier: 1 }, { expected: '201' })
  const raid = 'POST /expedition/' + expedition.id
  await all(woods)
  for (const who of Object.keys(HEROES)) await ok('join-' + who, who, raid + '/signup')
  await ok('raid', 'a', raid + '/force-start')
  for (let round = 1; ; round++) {
    const { status, currentRoom } = await ok('raid-' + round, 'a', raid + '/force-round')
    assert.equal(status, 'in_progress')
    if (currentRoom) break
  }
  await ok('raid-at-once', 'a', raid + '/auto-resolve')
}
