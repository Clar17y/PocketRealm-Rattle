import assert from 'node:assert/strict'
import { createCopperNode, draws, findShopItem, itemFixtures, stateFixtures } from '../fixtures.mjs'

// With these numbers every attribute does something. In the original a point of Vitality is worth 5 health, no boss ever misses,
// and only six attributes exist.
const NUMBERS = {
  'HP_CONSTANTS.HP_PER_VITALITY': 3,
  'HP_CONSTANTS.HP_PER_LEVEL': 1,
  'HP_CONSTANTS.REST_HEAL_SHARE': 0.024,
  'CHARACTER_CONSTANTS.CRIT_CHANCE_PER_LUCK': 0.015,
  'CHARACTER_CONSTANTS.PROFESSION_LUCK_PER_LUCK': 1,
  'COMBAT_CONSTANTS.GLANCING_BLOW_DAMAGE': 0.5,
  'WORLD_EVENT_CONSTANTS.BOSS_ATTACKS_CAN_MISS': 1,
  'WORLD_EVENT_CONSTANTS.BOSS_DAMAGE_MULTIPLIER': 1.5,
  'CHARACTER_CONSTANTS.STAMINA_AND_MANA_PER_SPIRIT': 5,
  'CHARACTER_CONSTANTS.REGEN_PER_SPIRIT': 0.3,
  'CHARACTER_CONSTANTS.DOUBLE_HIT_CHANCE_PER_SPEED': 0.0125,
  'CHARACTER_CONSTANTS.INITIATIVE_PER_SPEED': 0.5,
  'CHARACTER_CONSTANTS.FIND_BONUS_PER_PERCEPTION': 0.03,
  'CHARACTER_CONSTANTS.MAX_FIND_BONUS': 0.5,
}
const NOBODY = { vitality: 0, strength: 0, dexterity: 0, intelligence: 0, luck: 0, evasion: 0, spirit: 0, speed: 0, perception: 0 }
// The log of a raid takes the names of all actions from those that its first member knows. So everybody knows the same.
const LEARNED = { melee_cleave: 1, ranged_aimed_shot: 1, ranged_barbed_arrow: 1, magic_fire_bolt: 1, magic_minor_heal: 1 }
const HEROES = {
  // An archer with quick hands, good luck and sharp eyes.
  a: { weapon: 'Willow Warbow', plan: ['aimed_shot', 'normal_attack', 'barbed_arrow'],
    points: { vitality: 30, dexterity: 40, luck: 20, speed: 40, perception: 20 } },
  // Hardly any blow hits this one, and the blunt sword makes long fights.
  b: { weapon: 'Wooden Sword', plan: ['defend', 'normal_attack'], points: { vitality: 40, strength: 10, evasion: 80, speed: 12 } },
  // A mage with deep wells.
  c: { weapon: 'Elderwood Staff', plan: ['fire_bolt', 'minor_heal', 'ward'],
    points: { vitality: 30, intelligence: 40, luck: 10, spirit: 50, perception: 9 } },
  d: { weapon: 'Iron Longsword', plan: ['cleave', 'counter', 'normal_attack'],
    points: { vitality: 60, strength: 40, evasion: 30, spirit: 10, speed: 15 } },
}

/** Nine attributes at work: health and rest, fights, rooms, duels, a raid and two world bosses, trips, mining and the workshop. */
export default async function ({ db, users, call, now }) {
  const { a, b, c } = users
  const { setTurns, setZone } = stateFixtures(db)
  const { findTemplate, findRecipeByResult, giveItem } = itemFixtures(db)
  const woods = a.currentZoneId
  const ok = (name, who, route, body, more) => call(name, who, route, body, { expected: '200', ...more })
  // What the logs have shown so far: second hits, critical hits, and blows that only glance.
  const seen = new Set()
  const note = (place, log) => {
    const text = JSON.stringify(log)
    for (const [sign, pattern] of Object.entries({ twice: /double ?hit/i, critical: /"(isC|c)ritical":true/, glanced: /"glanced":true/ }))
      if (pattern.test(text)) seen.add(place + ' ' + sign)
  }

  // The server keeps what it reads for a while, and here the clock stands still. So numbers, gear and plans come first.
  await db.gameNumber.createMany({ data: Object.entries(NUMBERS).map(([key, value]) =>
    ({ key, value, lowest: 0, highest: 10000, whole: Number.isInteger(value), note: 'Trial' })) })
  for (const [who, { weapon, plan }] of Object.entries(HEROES)) {
    const { id: playerId } = users[who]
    // Fights list the gear that they wear off in no certain order. So everybody has a single piece, which also brings some Luck.
    const { id: itemId } = await giveItem(playerId, (await findTemplate(weapon)).id,
      { rarity: 'uncommon', bonusStats: { luck: 3 }, currentDurability: 200, maxDurability: 200 })
    await db.playerEquipment.updateMany({ where: { playerId }, data: { itemId: null } })
    await db.playerEquipment.update({ where: { playerId_slot: { playerId, slot: 'main_hand' } }, data: { itemId } })
    await db.skillPointAllocation.create({ data: { playerId, allocations: LEARNED } })
    await db.combatTemplate.create({ data: { playerId, name: 'Plan', isActive: true,
      slots: { create: plan.map((actionId, sortOrder) => ({ actionId, sortOrder })) } } })
  }

  // One point for each attribute, and all of them back. The office sets them too.
  await db.player.update({ where: { id: a.id }, data: { attributePoints: 9 } })
  for (const attribute of Object.keys(NOBODY)) await ok('point-' + attribute, 'a', 'POST /player/attributes', { attribute, points: 1 })
  await ok('points', 'a', 'GET /player/attributes')
  await db.playerQuestState.create({ data: { playerId: a.id, questTokens: 1000, lastDailyReset: now, lastWeeklyReset: now } })
  const scroll = findShopItem(await ok('shop', 'a', 'GET /shop'), 'attribute_reset_scroll')
  await ok('points-back', 'a', `POST /shop/purchase/${scroll.id}`, {})
  await ok('office', 'd', 'POST /admin/player/attributes', { attributePoints: 2, attributes: { ...HEROES.d.points, perception: 1 } })

  for (const [who, { points }] of Object.entries(HEROES))
    await db.player.update({ where: { id: users[who].id }, data: { attributes: { ...NOBODY, ...points } } })
  const state = (who, currentHp, seconds = 0) => {
    const then = new Date(now.getTime() - seconds * 1000)
    return db.player.update({ where: { id: users[who].id }, data: { currentHp, isRecovering: false, recoveryCost: null, lastHpRegenAt: then,
      currentStamina: 4, lastStaminaRegenAt: then, currentMana: 4, lastManaRegenAt: then } })
  }

  // Health comes back with time and with rest, and so do stamina and mana. The seconds fill nobody up.
  for (const who of Object.keys(HEROES)) {
    await state(who, 20, 60)
    await ok('hero-' + who, who, 'GET /player')
  }
  await ok('start', 'c', 'GET /game/bootstrap')
  await state('a', 20)
  await ok('health', 'a', 'GET /hp')
  await ok('rest-estimate', 'a', 'GET /hp/rest/estimate?turns=7')
  await ok('rest', 'a', 'POST /hp/rest', { turns: 7 })
  await ok('rest-to-the-top', 'a', 'POST /hp/rest', { turns: 500 })
  await state('c', 20)
  await ok('wells', 'c', 'GET /resources')
  for (const type of ['stamina', 'mana']) {
    await ok(type + '-estimate', 'c', `GET /resources/estimate?type=${type}&turns=4`)
    await ok(type + '-rest', 'c', 'POST /resources/rest', { type, turns: 4 })
    await ok(type + '-to-the-top', 'c', 'POST /resources/rest', { type, turns: 500 })
  }

  // Fights: everybody against a beast that bites and a queen who casts spells. One hero falls and gets up again.
  const fresh = who => db.player.update({ where: { id: users[who].id }, data: { currentHp: 200, isRecovering: false, recoveryCost: null,
    lastHpRegenAt: now, currentStamina: 120, lastStaminaRegenAt: now, currentMana: 80, lastManaRegenAt: now } })
  const monster = name => db.mobTemplate.findFirstOrThrow({ where: { name, isExpeditionMob: false } })
  const fight = async (name, who, foe, seed) => {
    const { id: mobTemplateId, zoneId } = await monster(foe)
    await setZone(users[who], zoneId)
    const { combat } = await ok(name, who, 'POST /combat/start', { zoneId, mobTemplateId }, seed ? draws(seed) : {})
    note('fight', combat)
    return combat.outcome
  }
  for (const who of ['a', 'b', 'c']) {
    for (const [name, foe] of Object.entries({ beast: 'Pack Alpha', queen: 'Fae Queen' })) {
      await fresh(who)
      await fight(`${name}-${who}`, who, foe)
    }
  }
  await state('a', 1)
  assert.equal(await fight('fall', 'a', 'Treant Patriarch'), 'defeat')
  await ok('get-up', 'a', 'POST /hp/recover', {})

  // A room at once and one by hand. An elite and a mini-boss have blows that never miss, but these can glance off.
  const { id: alpha, zoneId: plains } = await monster('Pack Alpha')
  const { mobFamilyId } = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: alpha } })
  const site = async (who, role) => {
    await setZone(users[who], plains)
    await fresh(who)
    const { id } = await db.encounterSite.create({ data: {
      playerId: users[who].id, zoneId: plains, mobFamilyId, name: 'Wolf Den', size: 'small', discoveredAt: now, currentRoom: 1, totalRooms: 1,
      mobs: { mobs: ['trash', role].map((role, n) =>
        ({ slot: n + 1, mobTemplateId: alpha, role, prefix: null, status: 'alive', room: 1 })) },
    } })
    return 'POST /combat/sites/' + id
  }
  note('room', await ok('room', 'b', await site('b', 'elite') + '/auto-resolve'))
  const den = await site('d', 'mini_boss')
  await ok('by-hand', 'd', den + '/start-room')
  for (let n = 1; ; n++) {
    const answer = await ok('by-hand-' + n, 'd', den + '/round', { action: 'template', targetMobSlot: 2 })
    note('by hand', answer)
    if (answer.outcome !== 'ongoing') break
  }

  // In town: a training fight, a look at an opponent, the Arena and a friend.
  for (const who of ['a', 'b', 'c']) {
    await setZone(users[who], a.homeTownId)
    await fresh(who)
  }
  note('training', await ok('training', 'b', 'POST /training/fight', { mobTemplateId: alpha }))
  await ok('scout', 'a', 'POST /pvp/scout', { targetId: c.id })
  for (const [name, who, rival] of [['challenge', 'a', b], ['revenge', 'b', a], ['mage', 'c', a]]) {
    for (const hero of ['a', 'b', 'c']) await fresh(hero)
    note('duel', await ok(name, who, 'POST /pvp/challenge', { targetId: rival.id }))
  }
  // This version's spar looks for the player's id in the columns of the accounts, and a later one for the player who is active in
  // the friend's account. So both get an account that fits both.
  for (const user of [a, c]) {
    await db.account.update({ where: { id: user.accountId }, data: { activePlayerId: null } })
    await db.account.create({ data: { id: user.id, email: user.username + '@example.invalid', passwordHash: 'synthetic', emailVerified: true,
      activePlayerId: user.id } })
    await db.player.update({ where: { id: user.id }, data: { accountId: user.id } })
  }
  const { id: friends } = await db.friendship.create({ data: { senderId: a.id, receiverId: c.id, status: 'accepted', acceptedAt: now } })
  await ok('spar', 'a', `POST /friends/${friends}/spar`)

  // Two world bosses with all four kinds of attacks. Some blows miss, and the spells for everybody glance off.
  for (const who of Object.keys(HEROES)) {
    await setZone(users[who], woods)
    await setTurns(users[who], 10000)
  }
  for (const [name, foe, heroes] of [['wolf', 'Alpha Wolf', ['a', 'b']], ['spirit', 'Ancient Spirit', ['b', 'c', 'd']]]) {
    const { encounter: { id } } = await ok(name, 'd', 'POST /admin/boss/spawn', { mobTemplateId: (await monster(foe)).id, zoneId: woods })
    for (let round = 1; round <= 4; round++) {
      for (const who of heroes) {
        await fresh(who)
        await ok(`${name}-${round}-${who}`, who, `POST /boss/${id}/signup`, {})
      }
      await db.bossEncounter.update({ where: { id }, data: { nextRoundAt: new Date(now.getTime() - 60000) } })
      const { participants } = await ok(`${name}-${round}`, 'a', 'GET /boss/' + id)
      // In its fourth round the wolf strikes at everybody.
      if (name === 'wolf' && round === 4 && participants.some(hero => hero.roundNumber === 4 && hero.currentHp === 200)) seen.add('boss missed')
    }
    // One boss at a time in a zone.
    await db.worldEvent.update({ where: { id: (await db.bossEncounter.update({ where: { id }, data: { status: 'expired' } })).eventId },
      data: { status: 'expired' } })
  }

  // Trips: the archer finds the most that Perception can add, the mage some more than usual, and the dodger nothing more.
  const explore = async (name, who, seed) => {
    await fresh(who)
    await setTurns(users[who], 10000)
    await ok(name + '-estimate', who, `GET /exploration/estimate?turns=1000&zoneId=${woods}`)
    await ok(name, who, 'POST /exploration/start', { zoneId: woods, turns: 1000 }, draws(seed))
  }
  for (const who of ['a', 'b', 'c']) await explore('explore-' + who, who, '0000a77b0001')
  const { id: zoneId } = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  await db.playerZoneDiscovery.create({ data: { playerId: a.id, zoneId } })
  await ok('travel', 'a', 'POST /zones/travel', { zoneId }, draws('0000a77b0007'))

  // Luck helps at the rock and in the workshop.
  await fresh('a')
  const { id: playerNodeId } = await createCopperNode(db, woods, a.id, 500)
  await setZone(a, woods)
  await ok('mine', 'a', 'POST /gathering/mine', { playerNodeId, turns: 600 })
  await setZone(a, a.homeTownId)
  const craft = async (name, result, quantity, more) => {
    const recipe = await findRecipeByResult(result)
    for (const { templateId, quantity: each } of recipe.materials) await giveItem(a.id, templateId, { quantity: each * quantity })
    return ok(name, 'a', 'POST /crafting/craft', { recipeId: recipe.id, quantity }, more)
  }
  // Without the points the same dice make a rare sword and three common ones.
  const { stateUpdates } = await craft('swords', 'Wooden Sword', 4, draws('0000c5af0034'))
  assert.deepEqual(stateUpdates.inventoryAdded.map(item => item.rarity).sort(), ['common', 'rare', 'uncommon', 'uncommon'])
  await craft('potions', 'Minor Health Potion', 10)

  // A raid. Helpers fill the party up.
  await db.guild.create({ data: { name: 'Hill Watch', tag: 'HILL', leaderId: a.id, treasuryTurns: 200000, members: {
    create: Object.keys(HEROES).map(who => ({ playerId: users[who].id, role: who === 'a' ? 'leader' : 'member' })) } } })
  const { expedition: { id } } = await call('launch', 'a', 'POST /expedition/launch', { tier: 1 }, { expected: '201' })
  const raid = 'POST /expedition/' + id
  for (const who of Object.keys(HEROES)) {
    await fresh(who)
    await setTurns(users[who], 10000)
    await ok('join-' + who, who, raid + '/signup')
  }
  await ok('helpers', 'd', 'POST /admin/expedition/fill')
  // The members go by their ids, and the helper's is a random one. So the helper goes home again.
  await db.guildExpeditionMember.deleteMany({ where: { expeditionId: id, player: { isBot: true } } })
  await ok('raid', 'a', raid + '/force-start')
  for (let round = 1; ; round++) {
    const { status, currentRoom } = await ok('raid-' + round, 'a', raid + '/force-round')
    assert.equal(status, 'in_progress')
    if (currentRoom) break
  }
  const { roundSummaries } = await db.guildExpedition.findUniqueOrThrow({ where: { id } })
  note('raid', roundSummaries)
  note('raid at once', await ok('raid-at-once', 'a', raid + '/auto-resolve'))

  const shown = ['fight', 'room', 'by hand', 'training', 'duel', 'raid', 'raid at once'].map(place => place + ' twice')
  shown.push('fight critical', 'duel critical', 'room glanced', 'by hand glanced', 'raid glanced', 'boss missed')
  assert.deepEqual(shown.filter(sign => !seen.has(sign)), [])
}
