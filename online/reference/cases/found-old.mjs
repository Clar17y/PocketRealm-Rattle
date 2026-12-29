import assert from 'node:assert/strict'
import { expeditionMember, itemFixtures, tierOneRooms } from '../fixtures.mjs'

const OLD_TALENTS = { general_first_aid: 5, melee_power_strike: 5, melee_rending_slash: 3, melee_venomous_strike: 2 }

// A world keeps what it was seeded with. On 21 June 2026 the seed raised the three stamina potions, and no
// migration changed those that a running world already had. The day after, the family leaders became mini-bosses.
export default async function ({ db, users, call, now }) {
  const { a, b, c, d } = users
  const { currentZoneId: zoneId } = a
  const { findTemplate } = itemFixtures(db)
  const potions = []
  for (const [name, value] of [['Minor Stamina Potion', 30], ['Stamina Potion', 60], ['Greater Stamina Potion', 100]]) {
    const { id } = await findTemplate(name)
    await db.itemTemplate.update({ where: { id }, data: { consumableEffect: { type: 'restore_stamina', value } } })
    potions.push({ id, name, value })
  }
  await db.mobFamilyMember.updateMany({ where: { role: 'mini_boss' }, data: { role: 'boss' } })
  const pack = (who, templates, quantity = 1) => db.item.createMany({ data:
    templates.map(({ id: templateId }) => ({ ownerId: users[who].id, templateId, quantity })) })
  const left = async who => (await db.item.findMany({ where: { ownerId: users[who].id, templateId: { in: potions.map(p => p.id) } } }))
    .reduce((sum, item) => sum + item.quantity, 0)
  const tire = who => db.player.update({ where: { id: users[who].id }, data: { currentStamina: 10 } })
  const plan = (who, name, actions) => db.combatTemplate.create({ data: {
    playerId: users[who].id, name, isActive: true, slots: { create: actions.map((actionId, sortOrder) => ({ actionId, sortOrder })) },
  } })

  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  const fight = async (name, who) => (await call(name, who, 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })).combat
  // A plan that drinks only for health leaves the bottle in the bag.
  await plan('b', 'Careful', ['use_hp_potion', 'light_attack'])
  await pack('b', potions)
  assert.deepEqual((await fight('carried', 'b')).potionsConsumed, [])

  const thirsty = ['use_stamina_potion', 'light_attack']
  await plan('a', 'Thirsty', thirsty)
  for (const potion of potions) {
    await pack('a', [potion])
    await tire('a')
    const drunk = (await fight('drink-' + potion.value, 'a')).potionsConsumed
    assert.deepEqual([drunk.length, drunk[0]?.name, drunk[0]?.healAmount], [1, potion.name, potion.value])
  }
  // The strongest comes first. The others follow when its sickness has passed.
  await pack('a', potions)
  await tire('a')
  assert.deepEqual((await fight('strongest', 'a')).potionsConsumed.map(p => p.name), potions.map(p => p.name).reverse())
  // Two of these four walks meet monsters, one finds a nest.
  await pack('a', potions)
  await call('bag', 'a', 'GET /inventory')
  for (let n = 1; n <= 4; n++) {
    await tire('a')
    await call('explore-' + n, 'a', 'POST /exploration/start', { zoneId, turns: 200 })
  }
  assert.ok(await left('a') < 3)

  await plan('c', 'Thirsty', thirsty)
  await pack('c', potions.slice(0, 2))
  await tire('c')
  const site = await db.encounterSite.findFirstOrThrow({ where: { playerId: c.id } })
  const room = 'POST /combat/sites/' + site.id
  await call('start-room', 'c', room + '/start-room')
  for (let n = 1; n <= 15; n++) {
    const reply = await call('round-' + n, 'c', room + '/round', { action: 'template', targetMobSlot: 0 })
    if (reply?.outcome !== 'ongoing') break
  }
  assert.ok(await left('c') < 2)

  // Both servers take each bottle for its stored amount, in timed rounds and in a room played at once.
  await plan('d', 'Thirsty', thirsty)
  for (const who of ['b', 'd']) await pack(who, potions, 2)
  await db.combatTemplate.updateMany({ where: { playerId: b.id }, data: { isActive: false } })
  await plan('b', 'Thirsty', thirsty)
  const { id: guildId } = await db.guild.create({ data: {
    name: 'Old Hill', tag: 'OLD', leaderId: b.id, members: { create: [{ playerId: b.id, role: 'leader' }, { playerId: d.id }] },
  } })
  const members = [b, d].map(({ id }) => ({ ...expeditionMember(id), currentStamina: 10 }))
  const create = async () => db.guildExpedition.create({ data: {
    guildId, launchedBy: b.id, status: 'in_progress', nextRoundAt: now, ...await tierOneRooms(db), members: { create: members },
  } })
  const { id } = await create()
  let before = [await left('b'), await left('d')]
  for (let n = 1; n <= 3; n++) await call('expedition-round-' + n, 'b', 'POST /expedition/' + id + '/force-round')
  assert.ok(await left('b') < before[0] && await left('d') < before[1])
  await call('expedition', 'b', 'GET /expedition/' + id)
  await db.guildExpedition.update({ where: { id }, data: { status: 'failed' } })
  const whole = await create()
  before = [await left('b'), await left('d')]
  await call('expedition-room', 'b', 'POST /expedition/' + whole.id + '/auto-resolve')
  assert.ok(await left('b') < before[0] || await left('d') < before[1])

  // Whoever has equal medals is ordered by name, where small and capital letters differ last.
  const names = ['Zed', 'amy2', 'amy_2', 'Amy2']
  for (const [i, { id }] of [a, b, c, d].entries()) {
    await db.player.update({ where: { id }, data: { username: names[i] } })
    await db.playerCrown.create({ data: { playerId: id, category: 'mining', rank: 1, weekStart: new Date('2026-06-08') } })
  }
  await call('crowns', 'a', 'GET /leaderboard/crowns')
  await call('crowns-around', 'b', 'GET /leaderboard/crowns?around_me=true&limit=2')
  // The summary has no time before the first ranking is made.
  await call('levels', 'a', 'GET /leaderboard/character_level')
  await call('summary', null, 'GET /leaderboard/public-summary')

  // Learned under a name and at prices from before March 2026.
  await db.skillPointAllocation.upsert({ where: { playerId: d.id },
    create: { playerId: d.id, allocations: OLD_TALENTS }, update: { allocations: OLD_TALENTS } })
  await call('talents', 'd', 'GET /skillpoints')
  await call('learned', 'd', 'POST /skillpoints/allocate', { nodeId: 'melee_rending_slash' })
  await call('learn', 'd', 'POST /skillpoints/allocate', { nodeId: 'melee_iron_skin' })
}
