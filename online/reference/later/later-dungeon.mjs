import assert from 'node:assert/strict'
import { draws, itemFixtures, levelXp, stateFixtures } from '../fixtures.mjs'

const IRON = { main_hand: 'Iron Longsword', head: 'Iron Helm', chest: 'Iron Breastplate', gloves: 'Iron Gauntlets', legs: 'Iron Greaves',
  boots: 'Iron Boots' }
export const below = (resource, threshold, thenActionId, actionId) => ({ actionId, conditionType: 'resource_below', resource, threshold, thenActionId })
export const when = (conditionType, threshold, actionId) => ({ actionId, conditionType, threshold })
const WARD = when('magic_announced', 1, 'ward'), COUNTER = when('physical_announced', 1, 'counter')
const HEROES = {
  // The plan alone gets far. Its blows strike every monster.
  a: { level: 14, gear: IRON, points: { vitality: 50, strength: 60, dexterity: 25, luck: 15 }, skills: ['melee'],
    learned: ['melee_cleave', 'melee_whirlwind'],
    moves: [below('hp', 45, 'use_hp_potion', 'cleave'), { actionId: 'whirlwind' }, below('stamina', 30, 'defend', 'cleave')],
    reactions: [when('magic_announced', 20, 'ward'), when('physical_announced', 20, 'counter'), when('enemies_at_least', 3, 'whirlwind')] },
  // Chooses the moves and the targets. The plan knows nothing of the shots, and answers what is announced.
  b: { level: 20, gear: { ...IRON, main_hand: 'Willow Warbow' }, points: { vitality: 50, dexterity: 70 }, skills: ['ranged', 'magic'],
    learned: ['ranged_aimed_shot', 'ranged_barbed_arrow'],
    moves: [{ actionId: 'normal_attack' }, { actionId: 'light_attack' }], reactions: [WARD, COUNTER] },
}

// Prisma writes only sixteen digits of a decimal into a column of JSON. After a round by hand the TypeScript server goes on with
// 109.2 stamina where ours still has 109.19999999999999. So every number that a fight by hand keeps has to fit: the dice, the
// stamina, the mana and the chances to hit. Those above a half always do, and who fights in iron evades nobody.
const fits = number => Number(number.toPrecision(16)) === number
/** The same generator as in `determinism.cjs`. */
function short(seed, numbers) {
  for (let i = 0, x = seed; i < numbers; i++) if (!fits((x = Math.imul(x, 1664525) + 1013904223 >>> 0) / 2 ** 32)) return false
  return true
}

export const inOrder = parts => parts.map((part, sortOrder) => ({ ...part, sortOrder }))

/** What the visits have in common: their heroes, and requests with dice of their own. Another `asked` gives other dice. A round by hand
 * needs fewer `numbers` than this. */
export function visitors({ db, users, call, refuse }, asked, numbers = 20) {
  const { setLevel } = stateFixtures(db)
  const { findTemplate, giveItem } = itemFixtures(db)
  const plan = (playerId, slots, reactions = []) => db.combatTemplate.create({ data: { playerId, name: 'Dungeon', isActive: true,
    slots: { create: inOrder(slots) }, reactions: { create: inOrder(reactions) } } })
  const dice = () => {
    let seed
    do seed = Math.imul(++asked, 0x9e3779b1) >>> 0; while (!short(seed, numbers))
    return draws(seed.toString(16).padStart(12, '0'))
  }
  const route = step => step ? 'POST /dungeon/' + step : 'GET /dungeon'
  const ok = async (name, who, step, body) => {
    const answer = await call(name, who, route(step), body, { expected: '200', ...dice() })
    // Of a monster that a missed blow jumps to, only the later version tells the ID. So here none jumps.
    for (const { log } of answer.rounds ?? [])
      assert(log.phases.playerAttacks.every(blow => !blow.splashCascade?.length), name + ': a blow jumps')
    return answer
  }
  const no = (status, code, name, who, step, body) => refuse(status, code, name, who, route(step), body, dice())
  const arrive = async (who, { level, gear, points, skills, learned, moves, reactions }) => {
    const user = users[who], playerId = user.id
    await setLevel(user, level)
    await db.player.update({ where: { id: playerId }, data: {
      attributes: { vitality: 0, strength: 0, dexterity: 0, intelligence: 0, luck: 0, evasion: 0, ...points } } })
    for (const [slot, name] of Object.entries(gear)) {
      const { id: itemId } = await giveItem(playerId, (await findTemplate(name)).id, { currentDurability: 90, maxDurability: 100 })
      await db.playerEquipment.update({ where: { playerId_slot: { playerId, slot } }, data: { itemId } })
    }
    await db.skillPointAllocation.create({ data: { playerId, allocations: Object.fromEntries(learned.map(id => [id, 1])) } })
    // One of these skills alone gives back exactly 11 stamina in a round, and together with magic 12 stamina and 7.25 mana.
    await db.playerSkill.deleteMany({ where: { playerId, skillType: { notIn: skills } } })
    await db.playerSkill.updateMany({ where: { playerId }, data: { level: 15, xp: levelXp(15) } })
    user.plan = (await plan(playerId, moves, reactions)).id
    await giveItem(playerId, (await findTemplate('Minor Health Potion')).id, { quantity: 5 })
  }
  return { ok, no, plan, arrive }
}

/** One goes down with a plan until nothing helps any more, one fights by hand, and one is too weak for the first floor. */
export default async function (stage) {
  const { db, users, call, now } = stage, { a, b, c } = users
  const { setTurns, setRecovering } = stateFixtures(db)
  const { findTemplate } = itemFixtures(db)
  const { ok, no, plan, arrive } = visitors(stage, 125)
  // Between two fights the case can change a run. During one every server keeps the fight in a form of its own.
  const give = (who, data) => db.dungeonRun.update({ where: { playerId: users[who].id }, data })

  // The server keeps what it reads for ten seconds, and here the clock stands still. So the price of a monster comes first.
  await db.gameNumber.create({ data: {
    key: 'COMBAT_CONSTANTS.ENCOUNTER_TURN_COST', value: 45, lowest: 0, highest: 5000, whole: true, note: 'Trial' } })
  for (const [who, hero] of Object.entries(HEROES)) await arrive(who, hero)
  const tomorrow = new Date(now.getTime() + 86400_000)
  // A task that counts kills, a guild whose members learn faster, and an event that only the world above feels.
  await db.playerQuest.create({ data: { playerId: a.id, questKey: 'kill_mobs', cadence: 'daily', targetValue: 10, rewardAmount: 5,
    assignedAt: now, expiresAt: tomorrow } })
  await db.guild.create({ data: { name: 'Hill Watch', tag: 'HILL', leaderId: b.id, level: 10,
    members: { create: { playerId: b.id, role: 'leader' } },
    upgrades: { create: { upgradeType: 'xp_boost', tier: 2, expiresAt: tomorrow, activatedBy: b.id } } } })
  for (const effectType of ['hp_up', 'xp_up'])
    await db.worldEvent.create({ data: { type: 'buff', title: effectType, description: 'Trial', effectType, effectValue: 1 } })

  // Before the entrance.
  await ok('outside', 'a')
  for (const [step, body] of [['fight'], ['start'], ['round', {}], ['bonus', { bonusId: 'mending' }], ['leave']])
    await no(404, 'NO_DUNGEON_RUN', step + '-outside', 'a', step, body)
  await setRecovering(a, true)
  await no(400, 'IS_RECOVERING', 'knocked-out', 'a', 'enter')
  await setRecovering(a, false)

  // With the plan alone.
  const { run: { nextFloor: first } } = await ok('enter', 'a', 'enter')
  await no(409, 'DUNGEON_RUN_EXISTS', 'enter-twice', 'a', 'enter')
  await no(409, 'DUNGEON_CHANGED', 'bonus-too-early', 'a', 'bonus', { bonusId: 'mending' })
  await no(409, 'DUNGEON_CHANGED', 'round-too-early', 'a', 'round', { action: 'defend' })
  await setTurns(a, first.turnCost - 1)
  await no(400, 'INSUFFICIENT_TURNS', 'fight-too-expensive', 'a', 'fight')
  await no(400, 'INSUFFICIENT_TURNS', 'start-too-expensive', 'a', 'start')
  await setTurns(a, 10000)
  const taken = new Set()
  for (let floor = 1; ; floor++) {
    const { outcome, run } = await ok('floor-' + floor, 'a', 'fight')
    if (outcome === 'defeated') break
    if (floor === 1) {
      await ok('a-choice', 'a')
      await no(409, 'DUNGEON_CHANGED', 'fight-before-the-choice', 'a', 'fight')
      const other = ['mending', 'second_wind', 'stone_skin', 'light_step'].find(id => !run.bonusOffer.includes(id))
      await no(400, 'BONUS_NOT_OFFERED', 'bonus-of-another-floor', 'a', 'bonus', { bonusId: other })
      await no(400, 'VALIDATION_ERROR', 'no-such-bonus', 'a', 'bonus', { bonusId: 'wings' })
    }
    const bonusId = run.bonusOffer.find(id => !taken.has(id)) ?? run.bonusOffer[0]
    taken.add(bonusId)
    await ok('bonus-' + floor, 'a', 'bonus', { bonusId })
  }
  assert.equal(taken.size, 12, 'Not every bonus was taken')

  // By hand. The first floor has the same monsters as for the other player, now with the strength for this one.
  const names = ({ mobs }) => mobs.map(mob => mob.name)
  const { run: { nextFloor: same } } = await ok('b-enters', 'b', 'enter')
  assert.deepEqual(names(same), names(first))
  assert.notEqual(same.mobs[0].hp, first.mobs[0].hp)
  // What a later answer shows of a fight is what the earlier ones said, to the last digit.
  const fought = []
  const fight = async (name, step, body) => {
    const answer = await ok(name, 'b', step, body)
    fought.push(...answer.rounds ?? [])
    if (answer.run?.fight) assert.deepEqual(answer.run.fight.rounds, fought, name)
    else fought.length = 0
    return answer
  }
  // The same plan saved again is no other one. Another one in the middle of a fight counts like a move by hand.
  const save = (name, ...reactions) => call(name, 'b', 'PATCH /templates/' + b.plan, { slots: inOrder(HEROES.b.moves),
    reactions: reactions.map(({ actionId, conditionType: type, threshold }) => ({ actionId, condition: { type, threshold } })) }, { expected: '200' })
  const follow = async (name, byHand) => assert.equal((await fight(name, 'round')).byHand, byHand, name)
  await fight('b-starts', 'start')
  await follow('b-follows-the-plan', false)
  await save('b-saves-the-same-plan', WARD, COUNTER)
  await follow('b-still-follows-it', false)
  await save('b-changes-the-plan', WARD)
  assert((await fight('b-sees-what-it-costs')).run.fight.byHand)
  await follow('b-follows-the-other-plan', true)
  await fight('b-chooses-a-target', 'round', { targetMobSlot: same.mobs.length - 1 })
  await fight('b-chooses-both', 'round', { action: 'barbed_arrow', targetMobSlot: 0 })
  await fight('b-loads-the-page-again')
  await no(400, 'UNKNOWN_ACTION', 'move-of-others', 'b', 'round', { action: 'meteor_strike' })
  await no(409, 'DUNGEON_CHANGED', 'start-twice', 'b', 'start')
  await no(409, 'DUNGEON_CHANGED', 'bonus-in-a-fight', 'b', 'bonus', { bonusId: 'mending' })
  await fight('b-drinks', 'round', { action: 'use_hp_potion' })
  let report = await fight('b-lets-the-plan-finish', 'fight')
  assert(report.outcome === 'cleared' && report.byHand)
  // With this one a round would give back a fraction of stamina.
  await ok('b-bonus', 'b', 'bonus', { bonusId: report.run.bonusOffer.find(id => id !== 'battle_rhythm') })
  await fight('b-starts-again', 'start')
  await save('b-changes-the-plan-in-time', COUNTER)
  await follow('b-follows-the-new-plan', false)
  for (let round = 1; round === 1 || report.outcome === 'ongoing'; round++)
    report = await fight('b-round-' + round, 'round', { action: ['aimed_shot', 'barbed_arrow', 'defend', 'heavy_attack'][round % 4] })

  // Only the end of a run pays. What finds no room in the bag waits.
  const sword = await findTemplate('Iron Longsword')
  const found = report.run.loot.map(({ itemTemplateId, quantity }) => ({ itemTemplateId, quantity }))
  await give('b', { loot: [...found, { itemTemplateId: sword.id, quantity: 2 }] })
  await db.item.createMany({ data: Array.from({ length: 22 }, () => ({ ownerId: b.id, templateId: sword.id })) })
  assert((await ok('b-leaves', 'b', 'leave')).payout.pendingLootSessionId)
  await ok('b-enters-again', 'b', 'enter')
  await ok('b-leaves-at-once', 'b', 'leave')

  // Too weak, and only on guard. A player who runs away or falls loses half of the loot, and with a bonus a quarter.
  await plan(c.id, [{ actionId: 'defend' }])
  const [hide, tusk] = await Promise.all(['Warg Hide', 'Wolf Fang'].map(findTemplate))
  const loot = [{ itemTemplateId: hide.id, quantity: 7 }, { itemTemplateId: tusk.id, quantity: 1 }]
  await ok('c-enters', 'c', 'enter')
  await give('c', { loot, bonuses: ['safe_bag'] })
  await ok('c-starts', 'c', 'start')
  await ok('c-looks', 'c')
  await ok('c-hits', 'c', 'round', { action: 'heavy_attack' })
  assert.deepEqual((await ok('c-runs-away', 'c', 'leave')).payout.loot.map(item => item.quantity), [5, 1])
  await ok('c-enters-again', 'c', 'enter')
  await give('c', { loot })
  const fall = await ok('c-falls', 'c', 'fight')
  assert.deepEqual([fall.outcome, fall.payout?.loot.map(item => item.quantity)], ['defeated', [4, 1]])

  // The ranking with the computer players, and the history of fights. The clock stands still, so each fight gets a time of its own.
  await ok('ranking-with-a-place', 'a')
  await ok('ranking-without-one', 'c')
  for (const { id, result } of await db.activityLog.findMany({ where: { playerId: a.id } }))
    await db.activityLog.update({ where: { id }, data: { createdAt: new Date(now.getTime() - 1000 * (60 - result.room)) } })
  const { logs } = await call('history', 'a', 'GET /combat/logs?source=dungeon_floor&pageSize=5', undefined, { expected: '200' })
  await call('history-of-a-floor', 'a', 'GET /combat/logs/' + logs[0].logId, undefined, { expected: '200' })
}
