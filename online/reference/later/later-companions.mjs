import assert from 'node:assert/strict'
import { itemFixtures, stateFixtures } from '../fixtures.mjs'
import { createRaidGear } from './later-raid-sets.mjs'

// The rows of realm/online/companions.sql. Every case begins with an empty table.
const columns = ['id', 'name', 'role', 'hp', 'accuracy', 'defence', 'magicDefence', 'dodge', 'damageMin', 'damageMax', 'damageType',
  'critChance', 'critDamage', 'stamina', 'staminaRegen', 'mana', 'manaRegen', 'actions']
export const COMPANIONS = [
  ['torvin', 'Torvin Oakhelm', 'tank', 330, 32, 90, 50, 4, 12, 32, 'physical', 0.05, 0, 160, 22, 50, 5, ['taunt', 'power_strike']],
  ['ysolde', 'Ysolde Fairweather', 'healer', 200, 32, 30, 45, 12, 9, 25, 'magic', 0.05, 0, 100, 10, 180, 25, ['heal_ally', 'fire_bolt']],
  ['tamsin', 'Tamsin Reed', 'damage', 145, 34, 34, 15, 14, 10, 27, 'physical', 0.1, 0.1, 140, 16, 50, 5, ['aimed_shot']],
  ['corvin', 'Corvin Emberly', 'damage', 145, 32, 18, 40, 11, 12, 31, 'magic', 0.05, 0, 100, 10, 170, 20,
    ['frost_nova', 'fire_bolt', 'fire_bolt']],
  ['ragna', 'Ragna Coldiron', 'damage', 180, 32, 55, 22, 4, 9, 24, 'physical', 0.05, 0.1, 150, 24, 50, 5,
    ['cleave', 'power_strike', 'rending_slash']],
  ['nim', 'Nim Thistledown', 'damage', 145, 34, 25, 30, 16, 8, 22, 'magic', 0.05, 0, 100, 10, 160, 16, ['enfeeble', 'fire_bolt', 'fire_bolt']],
].map((row, i) => ({ ...Object.fromEntries(columns.map((column, n) => [column, row[n]])),
  description: 'Somebody to hire.', price: 2500 + 10 * i, sortOrder: i + 1 }))

const CREW = ['torvin', 'ysolde', 'tamsin', 'corvin']
const START = 'POST /raids', FIGHT = 'POST /raids/fight', GIVE_UP = 'POST /raids/abandon'
const or = (actionId, thenActionId) =>
  ({ actionId, conditionType: 'resource_below', resource: 'hp', threshold: 0, thenActionId })

/** One player fights the four raids with hired companions: one round by round, two room by room, and one alone. */
export default async function ({ db, users, call, refuse }) {
  const { findTemplate, giveItem } = itemFixtures(db)
  const { setGold, setLevel, setRecovering, setTurns } = stateFixtures(db)
  const { a, b } = users
  const read = (id = raid.id) => db.companionRaid.findUniqueOrThrow({ where: { id } })
  let raid

  await refuse(404, 'NOT_IN_RAID', 'fight-without', 'a', FIGHT, { mode: 'round', id: 'somewhere', attempt: 1, currentRoom: 0, roundNumber: 0 })
  await refuse(409, 'CONCURRENT_MODIFICATION', 'give-up-without', 'a', GIVE_UP, { id: 'somewhere' })
  await db.companion.createMany({ data: COMPANIONS })

  // An archer in four pieces of a set, with drinks for both pools.
  await createRaidGear(db)
  const gear = { main_hand: (await findTemplate('Willow Warbow')).id }
  for (const slot of ['head', 'chest', 'gloves', 'legs']) gear[slot] = `expedition_sharpshooter_${slot}`
  for (const [slot, templateId] of Object.entries(gear)) {
    const { id: itemId } = await giveItem(a.id, templateId, { currentDurability: 140, maxDurability: 140 })
    await db.playerEquipment.update({ where: { playerId_slot: { playerId: a.id, slot } }, data: { itemId } })
  }
  for (const [name, quantity] of [['Health Potion', 3], ['Minor Stamina Potion', 1]])
    await giveItem(a.id, (await findTemplate(name)).id, { quantity })
  await db.player.update({ where: { id: a.id }, data: { gold: 60000,
    attributes: { vitality: 60, strength: 0, dexterity: 40, intelligence: 10, luck: 0, evasion: 0 } } })
  await db.combatTemplate.create({ data: { playerId: a.id, name: 'Raid', isActive: true, slots: { create:
    [{ actionId: 'aimed_shot' }, or('use_hp_potion', 'scatter_shot'), { actionId: 'barbed_arrow' }, or('use_stamina_potion', 'minor_heal')]
      .map((slot, sortOrder) => ({ ...slot, sortOrder })) } } })

  const first = await call('overview', 'a', 'GET /raids')
  assert.deepEqual(first.companions.map(({ id }) => id), COMPANIONS.map(({ id }) => id))
  assert.equal(first.raid, null)
  const themes = first.themes.map(({ id }) => id)
  assert.equal(themes.length, 4)

  const enter = (theme, companionIds) => ({ themeId: themes[theme], companionIds })
  // The TypeScript server adds this row when somebody needs their strength for the first time, even if it then refuses.
  await db.skillPointAllocation.create({ data: { playerId: b.id } })
  await refuse(404, 'NOT_FOUND', 'unknown-raid', 'a', START, { themeId: 'dragon_lair', companionIds: [] })
  await refuse(400, 'INVALID_COMPANION', 'unknown-companion', 'a', START, enter(0, ['torvin', 'somebody']))
  await setLevel(b, 9)
  await refuse(400, 'LEVEL_TOO_LOW', 'too-young', 'b', START, enter(0, []))
  await setLevel(b, 10)
  await setRecovering(b, true)
  await refuse(400, 'IS_RECOVERING', 'knocked-out', 'b', START, enter(0, []))
  await setRecovering(b, false)
  await setGold(b, 2499)
  await refuse(400, 'INSUFFICIENT_GOLD', 'too-poor', 'b', START, enter(0, ['torvin']))
  await setTurns(b, 299)
  await refuse(400, 'INSUFFICIENT_TURNS', 'too-tired', 'b', START, enter(0, []))

  const start = async (name, theme, companionIds) => {
    ({ raid } = await call(name, 'a', START, enter(theme, companionIds), { expected: '201' }))
    return raid
  }
  const orders = (mode, more) => {
    const { id, attempt, currentRoom, roundNumber } = raid
    return { mode, id, attempt, currentRoom, roundNumber, ...more }
  }
  const fight = async (name, mode, more) => {
    const reply = await call(name, 'a', FIGHT, orders(mode, more), { expected: '200' })
    raid = reply.raid
    return reply
  }

  // Companions are named in another order than they stand in the party. The original's monsters are too strong for them,
  // so those of the last two rooms begin with a third of their health. The first room goes round by round.
  await start('start', 0, [...CREW].reverse())
  assert.deepEqual(raid.party.map(({ playerId }) => playerId), [a.id, ...CREW])
  await weaken(db, raid.id, 3, 3)
  await refuse(409, 'ALREADY_IN_RAID', 'start-again', 'a', START, enter(1, []))
  const seen = orders('round', { targetMobId: raid.mobs.at(-1).id, healTargetId: 'corvin' })
  raid = (await call('round-1', 'a', FIGHT, seen, { expected: '200' })).raid
  await refuse(409, 'CONCURRENT_MODIFICATION', 'round-1-again', 'a', FIGHT, seen)
  await refuse(409, 'CONCURRENT_MODIFICATION', 'another-room', 'a', FIGHT, { ...orders('room'), currentRoom: 1 })
  await refuse(409, 'CONCURRENT_MODIFICATION', 'another-attempt', 'a', FIGHT, { ...orders('room'), attempt: 2 })
  await refuse(409, 'CONCURRENT_MODIFICATION', 'another-raid', 'a', FIGHT, { ...orders('room'), id: 'somewhere' })
  await fight('round-2', 'round', { targetMobId: 'nobody', healTargetId: 'nobody' })
  await call('in-the-fight', 'a', 'GET /raids')

  // Gear counts from the next round on, and so does what somebody changes in the table of the companions.
  await call('take-off', 'a', 'POST /equipment/unequip', { slot: 'head' }, { expected: '200' })
  await db.companion.update({ where: { id: 'tamsin' }, data: { hp: 120, stamina: 60, mana: 20, actions: ['aimed_shot', 'normal_attack'] } })
  for (let round = 3; raid.currentRoom === 0; round++) await fight('round-' + round, 'round')
  // A quarter of what a guild gets for a room. That is a quarter more if one request fights all of it.
  const pay = (room, more = 0) => Math.round(Math.floor({ trash: 5, elite: 8 }[raid.roomTypes[room]] * (1 + more)) / 4)
  assert.equal(raid.tokensEarned, pay(0))
  await call('put-on', 'a', 'POST /equipment/equip', { itemId: (await worn(db, a.id)).id, slot: 'head' }, { expected: '200' })

  // The second room in one go but for its first round, and the third in one go.
  await fight('room-2-round-1', 'round')
  assert.equal((await fight('room-2', 'room')).tokensAwarded, pay(1))
  assert.equal((await fight('room-3', 'room')).tokensAwarded, pay(2, 0.25))

  // In the fourth room somebody has fallen and nobody has strength left, so the party loses it once.
  const party = (await read()).party.map(member => ({ ...member, currentHp: 1, currentStamina: 0, currentMana: 0 }))
  Object.assign(party[2], { currentHp: 0, isKnockedOut: true })
  await db.companionRaid.update({ where: { id: raid.id }, data: { party } })
  assert.equal((await fight('room-4-lost', 'room')).outcome, 'lost')
  assert.deepEqual([raid.attempt, raid.currentRoom, raid.roundNumber], [2, 3, 0])
  await fight('room-4', 'room')
  const last = await fight('room-5', 'room')
  assert.deepEqual([last.outcome, raid.status], ['cleared', 'completed'])
  await refuse(404, 'NOT_IN_RAID', 'fight-after-the-end', 'a', FIGHT, orders('round'))
  await refuse(400, 'RAID_CLOSED', 'too-early', 'a', START, enter(0, CREW))
  await call('after-the-first', 'a', 'GET /raids')

  // The second and the third raid go room by room, with every companion in one of them. The third is given up after a room.
  await start('second', 1, ['torvin', 'ysolde', 'ragna', 'nim'])
  for (let n = 1; raid.status === 'in_progress'; n++) await fight('second-' + n, 'room')
  assert.ok(raid.currentRoom > 0, 'the second raid ended in its first room')
  await start('third', 2, CREW)
  for (let n = 1; raid.currentRoom === 0; n++) await fight('third-' + n, 'room')
  await call('give-up', 'a', GIVE_UP, { id: raid.id }, { expected: '200' })

  // Nobody helps in the fourth one. Whoever clears no room can come back at once.
  await start('alone', 3, [])
  const { rooms, mobs } = await read()
  for (const mob of [...rooms[0].mobs, ...mobs]) mob.hp = mob.maxHp = 100000
  await db.companionRaid.update({ where: { id: raid.id }, data: { rooms, mobs } })
  for (let n = 1; n <= 3; n++) assert.equal((await fight('alone-' + n, 'room')).outcome, 'lost')
  assert.equal(raid.status, 'failed')
  const over = raid.id
  await start('alone-again', 3, [])
  await refuse(409, 'CONCURRENT_MODIFICATION', 'give-up-the-old-one', 'a', GIVE_UP, { id: over })
  await call('give-up-again', 'a', GIVE_UP, { id: raid.id }, { expected: '200' })

  await call('at-the-end', 'a', 'GET /raids')
  await call('bestiary', 'a', 'GET /bestiary/expeditions')
}

/** From this room on the monsters have only a part of their health. */
export async function weaken(db, id, room, part) {
  const { rooms } = await db.companionRaid.findUniqueOrThrow({ where: { id } })
  for (const mob of rooms.slice(room).flatMap(({ mobs }) => mobs)) mob.hp = mob.maxHp = Math.ceil(mob.maxHp / part)
  await db.companionRaid.update({ where: { id }, data: { rooms } })
}

/** The hood that the archer has taken off. */
function worn(db, ownerId) {
  return db.item.findFirstOrThrow({ where: { ownerId, templateId: 'expedition_sharpshooter_head' } })
}
