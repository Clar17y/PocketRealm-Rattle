import assert from 'node:assert/strict'
import { itemFixtures, stateFixtures } from '../fixtures.mjs'
import { COMPANIONS, weaken } from './later-companions.mjs'

const when = (type, threshold, actionId, aim, more) => ({ actionId, condition: { type, threshold, ...more }, aim })
// Nobody has less than nothing, so the condition never chooses the second move. Only a refused potion lets it step in.
const or = (actionId, thenActionId, aim) => ({ actionId, condition: { type: 'resource_below', resource: 'hp', threshold: 0 }, thenActionId, aim })
const WARD = when('magic_announced', 1, 'ward'), COUNTER = when('physical_announced', 1, 'counter')
const HEROES = {
  // The blade answers what is announced and chooses whom to hit with each step.
  a: { weapon: 'Iron Longsword', strength: 40, potions: ['Health Potion'],
    slots: [{ actionId: 'normal_attack', aim: 'strongest' }, { actionId: 'heavy_attack', aim: 'announcing' }, { actionId: 'light_attack' }],
    reactions: [WARD, COUNTER, when('target_hp_below', 40, 'heavy_attack', 'announcing'),
      when('resource_below', 60, 'use_hp_potion', undefined, { resource: 'hp' })] },
  // The bow hits many, and has no potion for its reaction. Then the step does its part, and if that is a potion too, its other move.
  b: { weapon: 'Willow Warbow', dexterity: 40, potions: [],
    slots: [or('use_stamina_potion', 'aimed_shot', 'strongest'), { actionId: 'scatter_shot', aim: 'weakest' }, { actionId: 'barbed_arrow', aim: 'announcing' }],
    reactions: [when('physical_announced', 4, 'counter'), when('enemies_at_least', 3, 'volley'),
      when('target_hp_below', 70, 'aimed_shot', 'strongest'), when('resource_below', 90, 'use_hp_potion', undefined, { resource: 'hp' })] },
  // The staff burns its targets, and drinks against what burns it.
  c: { weapon: 'Elderwood Staff', intelligence: 40, potions: ['Mana Potion', 'Cleansing Potion'],
    slots: [{ actionId: 'fire_bolt', aim: 'strongest' }, { actionId: 'fire_bolt' }, or('use_mana_potion', 'minor_heal')],
    reactions: [when('any_magic_dot', undefined, 'use_cleanse_potion'), WARD, when('physical_announced', 2, 'defend'),
      when('resource_below', 30, 'normal_attack', 'weakest', { resource: 'mana' })] },
  // The log of a raid takes the names of everybody's moves from the plan of its first member, this one.
  d: { weapon: 'Iron Longsword', strength: 40, potions: [],
    slots: [or('normal_attack', 'volley', 'announcing'), or('cleave', 'aimed_shot'), or('normal_attack', 'fire_bolt', 'announcing'),
      or('cleave', 'scatter_shot'), or('normal_attack', 'barbed_arrow', 'announcing'), or('cleave', 'minor_heal')],
    reactions: [COUNTER, WARD, when('enemies_at_least', 2, 'cleave')] },
}

/** Monsters that announce their strong attacks, and templates that react to them and choose whom to hit. */
export default async function ({ db, users, call, refuse, now }) {
  const { a, b, c, d } = users
  const { findTemplate, giveItem } = itemFixtures(db)
  const { setGold, setTurns } = stateFixtures(db)
  const ok = (name, who, route, body, more) => call(name, who, route, body, { expected: '200', ...more })
  const rest = (who, more) => db.player.update({ where: { id: users[who].id }, data: { currentHp: 400, lastHpRegenAt: now, ...more } })

  for (const [who, { weapon, potions, slots: _, reactions: __, ...points }] of Object.entries(HEROES)) {
    const { id: playerId } = users[who]
    const { id: itemId } = await giveItem(playerId, (await findTemplate(weapon)).id, { currentDurability: 120, maxDurability: 120 })
    await db.playerEquipment.update({ where: { playerId_slot: { playerId, slot: 'main_hand' } }, data: { itemId } })
    for (const name of potions) await giveItem(playerId, (await findTemplate(name)).id, { quantity: 9 })
    // One piece wears off in a fight, because the original lists several in the order of the database.
    await db.playerEquipment.update({ where: { playerId_slot: { playerId, slot: 'off_hand' } }, data: { itemId: null } })
    await rest(who, { attributes: { vitality: 60, strength: 0, dexterity: 0, intelligence: 0, luck: 0, evasion: 0, ...points } })
  }

  // What a template can hold.
  const create = 'POST /templates'
  const step = { sortOrder: 0, actionId: 'normal_attack' }
  const no = (code, name, more) => refuse(400, code, name, 'a', create, { name: 'No', slots: [step], ...more })
  await ok('no-plan-yet', 'a', 'GET /templates/active')
  await no('VALIDATION_ERROR', 'without-a-threshold', { reactions: [{ actionId: 'counter', condition: { type: 'physical_announced' } }] })
  await no('UNKNOWN_ACTION', 'no-such-move', { reactions: [when('enemies_at_least', 1, 'meteor_swarm')] })
  await no('ACTION_UNAVAILABLE', 'not-learned', { reactions: [when('enemies_at_least', 1, 'power_strike')] })
  const order = slots => slots.map((slot, sortOrder) => ({ sortOrder, ...slot }))
  const { id: plan } = await call('a-plan', 'a', create,
    { name: 'Watchful', slots: order(HEROES.a.slots), reactions: HEROES.a.reactions }, { expected: '201' })
  const change = (name, body) => ok(name, 'a', 'PATCH /templates/' + plan, body)
  await change('another-name', { name: 'Watchful Blade' })
  await change('other-steps', { slots: [{ ...step, aim: 'weakest' }, or('use_hp_potion', 'light_attack', 'announcing')].map((s, sortOrder) => ({ ...s, sortOrder })) })
  await change('no-reactions', { reactions: [] })
  await change('as-before', { slots: order(HEROES.a.slots), reactions: HEROES.a.reactions })
  await ok('active-plan', 'a', 'GET /templates/active')
  await call('another-plan', 'a', create, { name: 'Simple', slots: [step] }, { expected: '201' })
  const { templates } = await ok('all-plans', 'a', 'GET /templates')
  await ok('one-less', 'a', 'DELETE /templates/' + templates.find(t => t.name === 'Simple').id)
  // The others have moves that their characters would have to learn first.
  for (const who of ['b', 'c', 'd']) {
    const { slots, reactions } = HEROES[who]
    const row = ({ actionId, condition, thenActionId }) => ({ actionId, thenActionId, conditionType: condition?.type,
      resource: condition?.resource, threshold: condition?.threshold })
    await db.combatTemplate.create({ data: { playerId: users[who].id, name: 'Plan', isActive: true,
      slots: { create: slots.map((slot, sortOrder) => ({ ...row(slot), sortOrder, ...slot.aim && { aim: { create: { aim: slot.aim } } } })) },
      reactions: { create: reactions.map((slot, sortOrder) => ({ ...row(slot), sortOrder, aim: slot.aim })) } } })
  }

  // Three rooms of a camp: ordinary monsters with blows and with magic, an elite, a mini-boss.
  const grove = await db.zone.findFirstOrThrow({ where: { name: 'Ancient Grove' } })
  const mob = async name => (await db.mobTemplate.findFirstOrThrow({ where: { name, zoneId: grove.id } })).id
  const [sprite, golem, wisp, dryad, spirit, knight] = await Promise.all(
    ['Forest Sprite', 'Moss Golem', 'Wisp', 'Dryad', 'Ancient Spirit', 'Fae Knight'].map(mob))
  const { id: mobFamilyId } = await db.mobFamily.findFirstOrThrow({ where: { name: 'Spirits' } })
  const ROOMS = [[golem, 'trash'], [sprite, 'trash'], [wisp, 'trash', 'tough'], [dryad, 'elite'], [golem, 'trash'], [spirit, 'mini_boss']]
  const camp = async who => {
    await db.playerZoneDiscovery.createMany({ data: [{ playerId: users[who].id, zoneId: grove.id }], skipDuplicates: true })
    await rest(who, { currentZoneId: grove.id })
    const { id } = await db.encounterSite.create({ data: { playerId: users[who].id, zoneId: grove.id, mobFamilyId, name: 'Spirit Circle',
      size: 'large', discoveredAt: now, currentRoom: 1, totalRooms: 3, mobs: { mobs: ROOMS.map(([mobTemplateId, role, prefix = null], slot) =>
        ({ slot, mobTemplateId, role, prefix, status: 'alive', room: [1, 1, 1, 2, 2, 3][slot] })) } } })
    return 'POST /combat/sites/' + id
  }
  const logs = []
  const begin = (who, path, name) => ok(`${who}-${name}`, who, path + '/start-room')
  const round = async (who, path, name, n, choice) => {
    const reply = await ok(`${who}-${name}-round-${n}`, who, path + '/round', choice)
    logs.push(reply.roundLog)
    return reply
  }
  // Until the room is over. What the player does depends on the number of the round and on the monsters that still stand.
  const finish = async (who, path, name, n, choose = () => ({})) => {
    let reply = { outcome: 'ongoing' }
    for (; reply.outcome === 'ongoing'; n++) reply = await round(who, path, name, n, choose(n, reply.mobStates?.length))
    await rest(who)
    return reply.outcome
  }
  const atOnce = async (who, path, name) => {
    const reply = await ok(`${who}-${name}`, who, path + '/auto-resolve')
    logs.push(...reply.rounds.map(round => round.log))
    await rest(who)
  }

  // Who only watches the template keeps the bonus for the room. Older websites ask for its move by a name.
  // The same template saved again is no other one.
  const blade = await camp('a')
  await begin('a', blade, 'room-1')
  await round('a', blade, 'room-1', 1, { action: 'template' })
  await change('saved-again', { slots: order(HEROES.a.slots), reactions: HEROES.a.reactions })
  await begin('a', blade, 'room-1-goes-on')
  await finish('a', blade, 'room-1', 2)
  // Moves of the player's own: a potion that no step drinks, another one too early after it, and blows that go on when their target has fallen.
  await giveItem(a.id, (await findTemplate('Mana Potion')).id, { quantity: 2 })
  await begin('a', blade, 'room-2')
  await refuse(400, 'UNKNOWN_ACTION', 'not-learned-by-hand', 'a', blade + '/round', { action: 'power_strike' })
  const own = [{ targetMobSlot: 4 }, { action: 'use_mana_potion' }, { action: 'use_hp_potion' }, { action: 'ward' }, { action: 'heavy_attack', targetMobSlot: 3 }]
  await finish('a', blade, 'room-2', 1, n => own[n - 1] ?? own.at(-1))
  // Another template in the middle of a fight is a decision too, also if all else is left to it.
  await begin('a', blade, 'room-3')
  await round('a', blade, 'room-3', 1, {})
  const { id: other } = await call('other-plan', 'a', create, { name: 'Careful', slots: order([{ actionId: 'light_attack' }, { actionId: 'defend' }]) },
    { expected: '201' })
  await ok('other-plan-counts', 'a', `POST /templates/${other}/activate`)
  await begin('a', blade, 'room-3-goes-on')
  await atOnce('a', blade, 'room-3-rest')
  await ok('first-plan-again', 'a', `POST /templates/${plan}/activate`)

  // The rest of a fight without a decision of the player keeps the bonus, too.
  const guard = await camp('d')
  await begin('d', guard, 'room-1')
  await round('d', guard, 'room-1', 1, {})
  await atOnce('d', guard, 'room-1-rest')
  // Who is too tired for a move defends.
  await begin('d', guard, 'room-2')
  await finish('d', guard, 'room-2', 1, n => n < 7 ? { action: 'cleave' } : {})
  // Everything at once after the start, before any round.
  await begin('d', guard, 'room-3')
  await atOnce('d', guard, 'room-3-all')

  // A defeat after one of them has fallen. That one stays down, and the next fight is against the others.
  const bow = await camp('b')
  await rest('b', { currentHp: 30 })
  await begin('b', bow, 'lost-room')
  assert.equal(await finish('b', bow, 'lost-room', 1, (_, standing = 3) => ({ action: standing < 3 ? 'defend' : 'scatter_shot' })), 'defeated')
  await refuse(400, 'NO_COMBAT_SESSION', 'no-fight', 'b', bow + '/round', {})
  await rest('b', { currentZoneId: grove.id, isRecovering: false, recoveryCost: null })
  // All at once.
  for (const [who, path] of [['b', bow], ['c', await camp('c')]])
    for (const room of [1, 2, 3]) await atOnce(who, path, `room-${room}`)

  // One monster: its spells, its blows, and what the player does about both.
  const fights = []
  for (const [who, name, mobTemplateId] of [['a', 'sprite', sprite], ['a', 'golem', golem], ['b', 'dryad', dryad], ['c', 'knight', knight], ['d', 'spirit', spirit]]) {
    const { combat } = await ok(`${who}-meets-${name}`, who, 'POST /combat/start', { zoneId: grove.id, mobTemplateId })
    fights.push(...combat.log)
    await rest(who)
  }
  for (const who of ['a', 'c']) {
    await setTurns(users[who], 10000)
    await ok(who + '-explores', who, 'POST /exploration/start', { zoneId: grove.id, turns: 2000 })
    await rest(who, { isRecovering: false, recoveryCost: null })
  }
  for (const who of ['a', 'b', 'c', 'd']) await rest(who, { currentZoneId: a.homeTownId })
  await db.playerBestiary.createMany({ data: [{ playerId: a.id, mobTemplateId: dryad }, { playerId: b.id, mobTemplateId: spirit }], skipDuplicates: true })
  await ok('a-trains', 'a', 'POST /training/fight', { mobTemplateId: dryad })
  await ok('b-trains', 'b', 'POST /training/fight', { mobTemplateId: spirit })

  // Against people nobody announces anything, but the rest of a template counts.
  const { id: friendship } = await db.friendship.create({ data: { senderId: a.accountId, receiverId: b.accountId, status: 'accepted', acceptedAt: now } })
  await ok('spar', 'a', `POST /friends/${friendship}/spar`)
  await ok('challenge', 'c', 'POST /pvp/challenge', { targetId: d.id })
  for (const who of ['c', 'd']) await rest(who, { isRecovering: false, recoveryCost: null })

  // A raid alone, where the log can say what to expect. Then one with three, where everybody reads the same log.
  const raid = async (name, tag, members) => {
    const ids = members.map(who => users[who].id)
    await db.guild.create({ data: { name, tag, leaderId: ids[0], treasuryTurns: 200000,
      members: { create: ids.map((playerId, n) => ({ playerId, role: n ? 'member' : 'leader' })) } } })
    const { expedition: { id } } = await call(tag + '-launch', members[0], 'POST /expedition/launch', { tier: 1 }, { expected: '201' })
    const path = 'POST /expedition/' + id
    for (const who of members) await ok(`${tag}-join-${who}`, who, path + '/signup')
    await ok(tag + '-start', members[0], path + '/force-start')
    const { roomDefinitions } = await db.guildExpedition.findUniqueOrThrow({ where: { id } })
    for (const mob of roomDefinitions.flatMap(room => room.mobs)) mob.hp = mob.maxHp = Math.ceil(mob.maxHp * members.length / 4)
    await db.guildExpedition.update({ where: { id }, data: { roomDefinitions } })
    return id
  }
  // Only the elites and the last monsters announce anything. So after the first room the fixture leads the party to them.
  // In the third room only the first member of the larger party has more than one health point, and is soon alone.
  for (const [name, tag, members] of [['Lone Star', 'LONE', ['a']], ['Hill Watch', 'HILL', ['d', 'b', 'c']]]) {
    const id = await raid(name, tag, members)
    const path = 'POST /expedition/' + id
    for (let round = 1, cleared = 0; !cleared; round++)
      ({ currentRoom: cleared } = await ok(`${tag}-round-${round}`, members[0], path + '/force-round'))
    for (const [currentRoom, currentHp] of members.length > 1 ? [[2, 1], [4, 400]] : [[2, 400]]) {
      const { roomDefinitions, roomStartSnapshot } = await db.guildExpedition.findUniqueOrThrow({ where: { id } })
      await db.guildExpedition.update({ where: { id },
        data: { currentRoom, roomStartSnapshot: { ...roomStartSnapshot, mobs: roomDefinitions[currentRoom].mobs } } })
      await db.guildExpeditionMember.updateMany({ where: { expeditionId: id, playerId: { not: users[members[0]].id } },
        data: { currentHp, isKnockedOut: false } })
      await ok(`${tag}-room-${currentRoom + 1}`, members[0], path + '/auto-resolve')
    }
    await ok(tag + '-raid', members[0], 'GET /expedition/' + id)
    await db.guildExpedition.updateMany({ where: { status: 'in_progress' }, data: { status: 'abandoned' } })
  }

  // A raid with hired companions. Only the player's template reacts and aims, and an enemy chosen by hand goes before it.
  // The same room once more, in which the companions soon fall.
  await db.companion.createMany({ data: COMPANIONS })
  await setGold(a, 60000)
  await setTurns(a, 5000)
  await rest('a')
  const { themes } = await ok('raids', 'a', 'GET /raids')
  let { raid: trip } = await call('hires', 'a', 'POST /raids', { themeId: themes[1].id, companionIds: ['torvin', 'ysolde', 'ragna'] }, { expected: '201' })
  const lead = async (name, change) => {
    const { rooms, party } = await db.companionRaid.findUniqueOrThrow({ where: { id: trip.id } })
    await db.companionRaid.update({ where: { id: trip.id }, data: { currentRoom: 2, mobs: rooms[2].mobs,
      party: party.map(member => member.playerId === a.id ? member : { ...member, ...change }) } })
    trip = (await ok(name, 'a', 'GET /raids')).raid
  }
  const fight = async (name, mode, more) => {
    const { id, attempt, currentRoom, roundNumber } = trip
    trip = (await ok(name, 'a', 'POST /raids/fight', { mode, id, attempt, currentRoom, roundNumber, ...more })).raid
  }
  await lead('hired-elites')
  for (const round of [1, 2, 3]) await fight('hired-round-' + round, 'round', round === 2 ? { targetMobId: trip.mobs.at(-1).id } : {})
  await fight('hired-rest', 'room')
  await weaken(db, trip.id, 2, 3)
  await lead('hired-elites-again', { currentHp: 1 })
  await fight('hired-alone', 'room')
  await ok('hired-give-up', 'a', 'POST /raids/abandon', { id: trip.id })

  // A world boss says with each round what comes next.
  const boss = await db.mobTemplate.findFirstOrThrow({ where: { bossBaseHp: { not: null } }, orderBy: { level: 'asc' } })
  for (const who of ['a', 'b', 'c']) await rest(who, { currentZoneId: grove.id, isRecovering: false, recoveryCost: null })
  const { encounter } = await ok('boss', 'd', 'POST /admin/boss/spawn', { mobTemplateId: boss.id, zoneId: grove.id })
  for (const round of [1, 2, 3, 4]) {
    for (const who of ['a', 'b', 'c']) await ok(`boss-${who}-${round}`, who, `POST /boss/${encounter.id}/signup`)
    await db.bossEncounter.update({ where: { id: encounter.id }, data: { nextRoundAt: new Date(now.getTime() - 60_000) } })
    await ok('boss-round-' + round, 'a', 'GET /boss/' + encounter.id)
  }
  await ok('boss-log', 'b', `GET /boss/${encounter.id}/round/2`)

  const acts = logs.flatMap(log => [...log.phases.playerAttacks, ...log.phases.mobActions])
  assert(acts.some(act => act.actionId === 'staggered'), 'no monster lost a move in a camp')
  assert(fights.some(act => act.action === 'announce'), 'no single enemy announced anything')
}
