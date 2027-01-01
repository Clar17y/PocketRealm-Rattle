import assert from 'node:assert/strict'
import { itemFixtures } from '../fixtures.mjs'

// The rows of realm/online/raid_shop.sql. The original's starting data leaves these items out.
const SETS = {
  vanguard: { weightClass: 'heavy', pieces: {
    head: ['Helm', { armor: 12, health: 30 }], chest: ['Cuirass', { armor: 18, health: 50 }],
    gloves: ['Gauntlets', { armor: 8, health: 20 }], legs: ['Greaves', { armor: 14, health: 40 }],
    boots: ['Sabatons', { armor: 8, health: 20 }],
  } },
  sharpshooter: { weightClass: 'medium', pieces: {
    head: ['Hood', { accuracy: 8, critChance: 0.03, critDamage: 0.05 }],
    chest: ['Vest', { accuracy: 12, critChance: 0.05, critDamage: 0.08 }],
    gloves: ['Bracers', { accuracy: 5, critChance: 0.02, critDamage: 0.03 }],
    legs: ['Leggings', { accuracy: 10, critChance: 0.04, critDamage: 0.06 }],
    boots: ['Treads', { accuracy: 5, critChance: 0.02, critDamage: 0.03 }],
  } },
  arcanist: { weightClass: 'light', pieces: {
    head: ['Circlet', { magicDefence: 10, magicPower: 6 }], chest: ['Robes', { magicDefence: 16, magicPower: 10 }],
    gloves: ['Wraps', { magicDefence: 6, magicPower: 4 }], legs: ['Trousers', { magicDefence: 12, magicPower: 8 }],
    boots: ['Slippers', { magicDefence: 6, magicPower: 4 }],
  } },
}

// Nobody has less than nothing, so the condition never chooses the second action. Only a refused potion lets it step in.
const or = (actionId, thenActionId) =>
  ({ actionId, conditionType: 'resource_below', resource: 'hp', threshold: 0, thenActionId })
const HEROES = {
  // Two pieces each of two sets. The log takes the names of all actions from the plan of the first member, this one.
  d: { weapon: 'Iron Longsword', strength: 30, dexterity: 0, intelligence: 10,
    worn: { head: 'vanguard', chest: 'vanguard', gloves: 'arcanist', legs: 'arcanist' },
    plan: [or('normal_attack', 'aimed_shot'), or('counter', 'barbed_arrow'), or('normal_attack', 'scatter_shot'),
      or('defend', 'fire_bolt'), or('normal_attack', 'heal_ally'), or('ward', 'minor_heal'), or('normal_attack', 'cleave')] },
  // The tank buys its fourth piece. The boots are broken.
  a: { weapon: 'Iron Longsword', strength: 40, dexterity: 0, intelligence: 0,
    worn: { head: 'vanguard', chest: 'vanguard', legs: 'vanguard', boots: 'vanguard' }, broken: 'boots',
    plan: [{ actionId: 'counter' }, { actionId: 'cleave' }, { actionId: 'counter' }, or('use_hp_potion', 'counter')] },
  b: { weapon: 'Willow Warbow', strength: 0, dexterity: 40, intelligence: 0,
    worn: { head: 'sharpshooter', chest: 'sharpshooter', gloves: 'sharpshooter', legs: 'sharpshooter' },
    plan: [{ actionId: 'aimed_shot' }, { actionId: 'scatter_shot' }, { actionId: 'barbed_arrow' }, or('use_hp_potion', 'normal_attack')] },
  c: { weapon: 'Elderwood Staff', strength: 0, dexterity: 0, intelligence: 40,
    worn: { head: 'arcanist', chest: 'arcanist', gloves: 'arcanist', legs: 'arcanist' },
    plan: [{ actionId: 'fire_bolt' }, { actionId: 'heal_ally' }, { actionId: 'minor_heal' }, or('use_mana_potion', 'minor_heal')] },
}

export async function createRaidGear(db) {
  for (const [setId, { weightClass, pieces }] of Object.entries(SETS))
    for (const [slot, [name, baseStats]] of Object.entries(pieces))
      await db.itemTemplate.create({ data: {
        id: `expedition_${setId}_${slot}`, name: `${setId[0].toUpperCase()}${setId.slice(1)} ${name}`, itemType: 'armor',
        weightClass, setId, slot, tier: 4, baseStats, requiredLevel: 10, maxDurability: 140, sellPrice: 0,
      } })
}

/** Four heroes in raid sets conquer the five rooms of a raid. */
export default async function ({ db, users, call }) {
  const { findTemplate, giveItem } = itemFixtures(db)
  const { a, d } = users
  const ok = (name, who, route, body) => call(name, who, route, body, { expected: '200' })
  await createRaidGear(db)
  const place = (playerId, slot) => ({ playerId_slot: { playerId, slot } })
  for (const [who, { weapon, worn, broken, plan, ...points }] of Object.entries(HEROES)) {
    const { id: playerId } = users[who]
    const gear = { main_hand: (await findTemplate(weapon)).id }
    for (const [slot, setId] of Object.entries(worn)) gear[slot] = `expedition_${setId}_${slot}`
    for (const [slot, templateId] of Object.entries(gear)) {
      const { id: itemId } = await giveItem(playerId, templateId, { currentDurability: slot === broken ? 0 : 140, maxDurability: 140 })
      await db.playerEquipment.update({ where: place(playerId, slot), data: { itemId } })
    }
    await db.player.update({ where: { id: playerId }, data: { attributes: { vitality: 60, luck: 0, evasion: 0, ...points } } })
    await db.combatTemplate.create({ data: { playerId, name: 'Raid', isActive: true,
      slots: { create: plan.map((slot, sortOrder) => ({ ...slot, sortOrder })) } } })
  }

  await db.player.update({ where: { id: a.id }, data: { currentZoneId: a.homeTownId, expeditionTokens: 60 } })
  const shop = await ok('shop', 'a', 'GET /expedition/shop')
  assert.equal(shop.items.length, 15)
  const { item } = await ok('buy', 'a', 'POST /expedition/shop/purchase', { itemId: 'vanguard_gloves' })
  await ok('put-on', 'a', 'POST /equipment/equip', { itemId: item.id, slot: 'gloves' })

  await db.guild.create({ data: { name: 'Hill Watch', tag: 'HILL', leaderId: a.id, treasuryTurns: 200000, members: {
    create: Object.keys(HEROES).map(who => ({ playerId: users[who].id, role: who === 'a' ? 'leader' : 'member' })),
  } } })
  const { expedition: { id } } = await call('launch', 'a', 'POST /expedition/launch', { tier: 1 }, { expected: '201' })
  const raid = 'POST /expedition/' + id
  const change = (who, data) =>
    db.guildExpeditionMember.update({ where: { expeditionId_playerId: { expeditionId: id, playerId: users[who].id } }, data })
  for (const who of Object.keys(HEROES)) await ok('join-' + who, who, raid + '/signup')
  await ok('start', 'a', raid + '/force-start')
  // Four heroes are too few for the last three rooms. So their monsters begin with a third of the usual health.
  const { roomDefinitions } = await db.guildExpedition.findUniqueOrThrow({ where: { id } })
  for (const mob of roomDefinitions.slice(2).flatMap(room => room.mobs)) mob.hp = mob.maxHp = Math.ceil(mob.maxHp / 3)
  await db.guildExpedition.update({ where: { id }, data: { roomDefinitions } })

  // The first room in timed rounds. The tank takes its helm off after the first one, and the room keeps the four pieces.
  const logs = []
  const { itemId: helm } = await db.playerEquipment.findUniqueOrThrow({ where: place(a.id, 'head') })
  for (let round = 1; ; round++) {
    const { status, currentRoom } = await ok('round-' + round, 'a', raid + '/force-round')
    assert.equal(status, 'in_progress')
    const { roundSummaries } = await db.guildExpedition.findUniqueOrThrow({ where: { id } })
    logs.push(roundSummaries.at(-1))
    if (currentRoom) break
    if (round > 1) continue
    await ok('take-off', 'a', 'POST /equipment/unequip', { slot: 'head' })
    // Now a heal finds somebody to heal, and its splash somebody else.
    for (const [who, currentHp] of [['d', 150], ['a', 300], ['b', 100], ['c', 250]]) await change(who, { currentHp })
  }
  assert(logs.length > 4, 'the first room ended before every action of a plan')

  // The second room without the helm, the others with it. Two pieces still give their bonus, and a counter taunts nobody.
  const room = async number => {
    const { outcome, roundLogs } = await ok('room-' + number, 'a', raid + '/auto-resolve')
    assert.equal(outcome, 'cleared', 'room ' + number)
    logs.push(...roundLogs)
  }
  await room(2)
  await ok('members', 'a', 'GET /expedition/' + id)
  await ok('put-on-again', 'a', 'POST /equipment/equip', { itemId: helm, slot: 'head' })
  // A cleared room wakes everybody up, so only the fixture can knock somebody out who then pays for the return.
  await change('d', { isKnockedOut: true, currentHp: 0 })
  await ok('return', 'd', raid + '/recover')
  for (const number of [3, 4, 5]) await room(number)
  await ok('history', 'a', 'GET /expedition/history')

  const seen = name => logs.flatMap(log => [...log.phases.playerAttacks, ...log.phases.healing])
    .some(line => line.actionLabel?.endsWith(` (${name})`))
  assert(seen('double hit') && seen('splash'), 'a bonus never showed')
}
