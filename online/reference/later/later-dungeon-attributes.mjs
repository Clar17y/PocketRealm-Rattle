import assert from 'node:assert/strict'
import { itemFixtures } from '../fixtures.mjs'
import { below, visitors, when } from './later-dungeon.mjs'

// The numbers of the live game since 1 January 2027, as far as they count in the dungeon.
const NUMBERS = {
  'HP_CONSTANTS.HP_PER_VITALITY': 3,
  'HP_CONSTANTS.HP_PER_LEVEL': 1,
  'CHARACTER_CONSTANTS.CRIT_CHANCE_PER_LUCK': 0.015,
  'CHARACTER_CONSTANTS.STAMINA_AND_MANA_PER_SPIRIT': 5,
  'CHARACTER_CONSTANTS.REGEN_PER_SPIRIT': 0.3,
  'CHARACTER_CONSTANTS.DOUBLE_HIT_CHANCE_PER_SPEED': 0.0125,
  'CHARACTER_CONSTANTS.INITIATIVE_PER_SPEED': 0.5,
  'CHARACTER_CONSTANTS.FIND_BONUS_PER_PERCEPTION': 0.03,
  'CHARACTER_CONSTANTS.MAX_FIND_BONUS': 0.6,
}
const HEROES = {
  // A mage with deep wells and sharp eyes, which find nothing more down here. The plan alone, and its spell strikes every monster.
  a: { level: 20, gear: { main_hand: 'Elderwood Staff', chest: 'Silk Robe' }, skills: ['magic'],
    points: { vitality: 50, intelligence: 50, luck: 15, spirit: 30, perception: 15 },
    learned: ['magic_fire_bolt', 'magic_frost_nova', 'magic_minor_heal'],
    moves: [below('hp', 60, 'minor_heal', 'frost_nova'), { actionId: 'frost_nova' }, below('mana', 30, 'use_mana_potion', 'frost_nova')],
    reactions: [when('magic_announced', 20, 'ward'), when('physical_announced', 20, 'counter')] },
  // An archer with quick hands and good luck. By hand, so every number of a fight has to fit into sixteen digits.
  b: { level: 20, gear: { main_hand: 'Willow Warbow', chest: 'Warg Hide Coat' }, skills: ['ranged'],
    points: { vitality: 40, dexterity: 50, luck: 20, spirit: 10, speed: 40 },
    learned: ['ranged_aimed_shot', 'ranged_barbed_arrow', 'ranged_volley'],
    moves: [{ actionId: 'volley' }, { actionId: 'defend' }], reactions: [when('physical_announced', 1, 'counter')] },
}

/** The dungeon by the numbers of the live game: with more stamina and mana, critical hits and second ones. */
export default async function (stage) {
  const { db, users } = stage
  const { findTemplate, giveItem } = itemFixtures(db)
  const { ok, arrive } = visitors(stage, 0, 40)
  await db.gameNumber.createMany({ data: Object.entries(NUMBERS).map(([key, value]) =>
    ({ key, value, lowest: 0, highest: 10000, whole: Number.isInteger(value), note: 'Trial' })) })
  for (const [who, hero] of Object.entries(HEROES)) await arrive(who, hero)
  await giveItem(users.a.id, (await findTemplate('Minor Mana Potion')).id, { quantity: 9 })
  await giveItem(users.b.id, (await findTemplate('Minor Stamina Potion')).id, { quantity: 3 })
  // What the logs have shown so far.
  const seen = new Set()
  const note = ({ rounds = [] }) => {
    for (const { log } of rounds)
      for (const [sign, pattern] of Object.entries({ critical: /"crit":true/, twice: /double ?hit/i }))
        if (pattern.test(JSON.stringify(log.phases.playerAttacks))) seen.add(sign)
  }

  // A plan that lives on mana.
  const { run: full } = await ok('enter', 'a', 'enter')
  assert.deepEqual([full.maxStamina, full.maxMana], [full.stamina, full.mana])
  for (let floor = 1; floor <= 8; floor++) {
    const report = await ok('floor-' + floor, 'a', 'fight')
    note(report)
    assert.equal(report.outcome, 'cleared', 'floor ' + floor)
    await ok('bonus-' + floor, 'a', 'bonus', { bonusId: report.run.bonusOffer[floor % 3] })
  }
  assert(seen.has('critical') && !seen.has('twice'))
  await ok('leave', 'a', 'leave')

  // By hand, with more stamina than anybody without Spirit has. Every third round follows the plan.
  const fought = []
  const fight = async (name, step, body) => {
    const answer = await ok(name, 'b', step, body)
    note(answer)
    fought.push(...answer.rounds ?? [])
    if (answer.run?.fight) assert.deepEqual(answer.run.fight.rounds, fought, name)
    else fought.length = 0
    return answer
  }
  await ok('b-enters', 'b', 'enter')
  for (const floor of [1, 13, 14]) {
    // The first floor is too easy for a long fight.
    if (floor === 13) await db.dungeonRun.update({ where: { playerId: users.b.id }, data: { floor: 12 } })
    await fight(`b-starts-${floor}`, 'start')
    let report, left = 2
    for (let round = 1; !report || report.outcome === 'ongoing'; round++) {
      const action = round % 5 === 0 ? 'use_stamina_potion' : left > 1 ? 'volley' : round % 2 ? 'aimed_shot' : 'barbed_arrow'
      report = await fight(`b-${floor}-${round}`, 'round', round % 3 ? { action } : {})
      left = report.rounds.at(-1).log.phases.outcome.mobsAlive
    }
    if (report.outcome === 'defeated') break
    await ok(`b-bonus-${floor}`, 'b', 'bonus', { bonusId: report.run.bonusOffer.find(id => id !== 'battle_rhythm') })
  }
  assert(seen.has('twice'))
  await ok('b-leaves', 'b', 'leave')
  await ok('ranking', 'b')
}
