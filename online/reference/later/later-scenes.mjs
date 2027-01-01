import assert from 'node:assert/strict'
import { createCopperNode, draws, stateFixtures } from '../fixtures.mjs'

const option = (key, outcomes, more) => ({ key, label: key, ...more, outcomes: [outcomes].flat().map((outcome, n) =>
  ({ chance: 100, text: `${key} ${n}`, ...outcome })) })
const TOLL = [
  option('gold', { gold: 200 }, { cost: { gold: 60 } }),
  option('turns', { turns: 70 }, { cost: { turns: 30 }, later: true }),
  option('hurt', { health: -0.35 }), option('dying', { health: -1 }), option('healed', { health: 1 }),
  option('hoard', { cache: true }), option('camp', { camp: 'Spiders' }), option('nobody', { camp: 'Wolves' }),
  option('coin', [{ chance: 15, gold: 1 }, { chance: 20, turns: 2 }, { chance: 30, health: -0.01 }, { chance: 35, cache: true }]),
  option('able', { gold: 1 }, { needs: { skill: 'mining', level: 20 } }), option('strong', { gold: 1 }, { needs: { skill: 'mining', level: 21 } }),
  option('rich', { gold: 1 }, { cost: { gold: 1000000 } }), option('slow', { gold: 1 }, { cost: { gold: 10, turns: 300000 } }),
  option('fog', { effect: { title: 'Fog', type: 'spawn_rate_up', value: 1, hours: 24 } }),
]

/** Scenes that ask for a decision: when they come, what every kind of outcome brings, and effects that only one player feels. */
export default async function ({ db, users, call, refuse, now }) {
  const { a, b } = users
  const { setTurns, setZone, setRecovering } = stateFixtures(db)
  const woods = a.currentZoneId
  const ok = (name, who, route, body, more) => call(name, who, route, body, { expected: '200', ...more })
  const rest = who => db.player.update({ where: { id: users[who].id }, data: { currentHp: 300, lastHpRegenAt: now } })

  // The server keeps what it reads for ten seconds, and here the clock stands still. So the numbers come first.
  await db.gameNumber.createMany({ data: ['', 'TRAVEL_'].map(kind =>
    ({ key: `EXPLORATION_CONSTANTS.${kind}SCENE_CHANCE_PER_TURN`, value: 0.01, lowest: 0, highest: 0.01, whole: false, note: 'Trial' })) })
  for (const who of ['a', 'b']) {
    await db.player.update({ where: { id: users[who].id }, data: {
      attributes: { vitality: 60, strength: 0, dexterity: 0, intelligence: 0, luck: 7, evasion: 0 } } })
    await rest(who)
  }

  const scene = (key, options, more) => db.roadScene.create({ data: {
    key, title: `The ${key}`, text: `You meet the ${key}.`, options: [...options, option('go', {}), option('stay', {})], ...more } })
  const explore = async (name, who, seed, turns = 1000) => {
    await setTurns(users[who], 10000)
    const { roadScene } = await ok(name, who, 'POST /exploration/start', { zoneId: woods, turns }, draws(seed))
    await rest(who)
    return roadScene?.key
  }
  const current = (name, who = 'a') => ok(name, who, 'GET /road-scenes/current')
  const choose = (name, sceneKey, choice, seed = '00005ce7e000', who = 'a') =>
    ok(name, who, 'POST /road-scenes/choose', { sceneKey, option: choice }, draws(seed))
  const no = (status, code, name, sceneKey, choice) => refuse(status, code, name, 'a', 'POST /road-scenes/choose', { sceneKey, option: choice })
  // The same scene waits once more.
  const again = (sceneKey, who = 'a') => db.playerRoadScene.update({
    where: { playerId_sceneKey: { playerId: users[who].id, sceneKey } }, data: { choice: null, chosenAt: null } })

  // Nobody knows the option of the riddle, so it never comes.
  await scene('riddle', [{ ...option('answer', { gold: 1 }), unknown: true }])
  assert.equal(await explore('no-scene', 'a', '00005ce7e001'), undefined)
  await current('nothing-waits')
  await scene('toll', TOLL, { place: 'explore' })
  assert.equal(await explore('toll', 'a', '00005ce7e002'), 'toll')
  await current('toll-waits')
  await current('not-for-others', 'b')
  await scene('well', [], { zones: ['Forest Edge', 'Deep Forest'] })
  await scene('swamp', [], { zones: ['Haunted Marsh'] })
  await scene('bridge', [], { place: 'travel' })
  await scene('thanks', [], { afterScene: 'toll', afterOption: 'turns' })
  assert.equal(await explore('toll-still-waits', 'a', '00005ce7e003'), 'toll')

  await no(409, 'SCENE_IS_OVER', 'another-scene', 'well', 'go')
  await no(409, 'SCENE_IS_OVER', 'no-such-scene', 'moon', 'go')
  await no(400, 'INVALID_OPTION', 'no-such-option', 'toll', 'fly')
  await no(400, 'INSUFFICIENT_LEVEL', 'too-weak', 'toll', 'strong')
  await no(400, 'INSUFFICIENT_GOLD', 'too-poor', 'toll', 'rich')
  await no(400, 'INSUFFICIENT_TURNS', 'too-slow', 'toll', 'slow')
  await setRecovering(a, true)
  await no(400, 'IS_RECOVERING', 'knocked-out', 'toll', 'go')
  await setRecovering(a, false)

  // Every kind of outcome.
  for (const choice of ['gold', 'hurt', 'dying', 'healed', 'hoard', 'camp', 'nobody', 'able']) {
    await rest('a')
    await choose(choice, 'toll', choice)
    await again('toll')
  }
  await rest('a')
  const coins = new Set()
  for (const n of [1, 2, 3, 4, 5, 6, 7, 8]) {
    const { text } = await choose('coin-' + n, 'toll', 'coin', `0000${n}ce7e010`)
    coins.add(text)
    await again('toll')
  }
  assert.equal(coins.size, 4)
  // A member of a guild pays its tax on top.
  await db.guild.create({ data: { name: 'Hill Watch', tag: 'HILL', leaderId: a.id, taxRate: 10, members: { create: { playerId: a.id, role: 'leader' } } } })
  await choose('turns', 'toll', 'turns')
  await no(409, 'SCENE_IS_OVER', 'only-once', 'toll', 'go')
  // What follows from a decision comes first, and only once for it. Then it is the turn of the others, each equally often.
  assert.equal(await explore('follows', 'a', '00005ce7e004'), 'thanks')
  await choose('thanks-go', 'thanks', 'go')
  assert.equal(await explore('the-other-one', 'a', '00005ce7e005'), 'well')
  await choose('well-go', 'well', 'go')
  const met = new Set()
  for (const n of [1, 2]) {
    const key = await explore('again-' + n, 'a', `0000${n}ce7e020`)
    met.add(key)
    await choose(`again-${n}-go`, key, 'go')
  }
  assert.deepEqual([...met].sort(), ['toll', 'well'])

  // Loot that does not fit waits, as after a fight. The first of the day's chests counts for a task.
  await db.playerQuest.create({ data: { playerId: a.id, questKey: 'open_chests', cadence: 'daily', targetValue: 2, rewardAmount: 5,
    assignedAt: now, expiresAt: new Date(now.getTime() + 86400_000) } })
  const sword = await db.itemTemplate.findFirstOrThrow({ where: { stackable: false, itemType: 'weapon' } })
  await db.item.deleteMany({ where: { ownerId: a.id, equipment: { none: {} } } })
  await db.item.createMany({ data: Array.from({ length: 24 }, () => ({ ownerId: a.id, templateId: sword.id })) })
  await again('toll')
  assert((await choose('no-room', 'toll', 'hoard')).pendingLootSessionId)
  await db.item.deleteMany({ where: { ownerId: a.id, templateId: sword.id } })

  // Nobody meets a scene after a defeat, or in the middle of the tutorial.
  await db.player.update({ where: { id: b.id }, data: { currentHp: 1, lastHpRegenAt: now } })
  assert.equal(await explore('defeat', 'b', '00005ce7e006'), undefined)
  await setRecovering(b, false)
  await rest('b')
  await db.player.update({ where: { id: b.id }, data: { tutorialStep: 5, currentZoneId: woods } })
  assert.equal(await explore('tutorial', 'b', '00005ce7e007', 300), undefined)
  await db.player.update({ where: { id: b.id }, data: { tutorialStep: 12 } })

  // Effects: a's zone has more monsters now, tougher rats and poorer ore. For b it is as before.
  const effect = (title, type, value, hours, more) => option(title.toLowerCase(), { effect: { title, type, value, hours, ...more } })
  await scene('spell', [effect('Rats', 'hp_up', 0.75, 6, { family: 'Vermin' }), effect('Dust', 'yield_down', 0.4, 0.5, { resource: 'Copper Ore' })])
  await db.playerRoadScene.create({ data: { playerId: a.id, sceneKey: 'spell', zoneId: woods, metAt: now } })
  await again('toll')
  await choose('fog', 'toll', 'fog')
  await choose('rats', 'spell', 'rats')
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId: woods, name: 'Field Mouse' } })
  const { mobFamilyId } = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: mouse.id } })
  for (const [who, user] of [['a', a], ['b', b]]) {
    await setTurns(user, 10000)
    await ok('events-' + who, who, 'GET /events')
    await ok('zone-events-' + who, who, 'GET /events/zone/' + woods)
    await ok('estimate-' + who, who, `GET /exploration/estimate?turns=1000&zoneId=${woods}`)
    await rest(who)
    await ok('fight-' + who, who, 'POST /combat/start', { zoneId: woods, mobTemplateId: mouse.id }, draws('00005ce7e008'))
    const site = await db.encounterSite.create({ data: {
      playerId: user.id, zoneId: woods, mobFamilyId, name: 'Mouse Burrow', size: 'small', discoveredAt: now, currentRoom: 1, totalRooms: 1,
      mobs: { mobs: [1, 2].map(slot => ({ slot, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 })) },
    } })
    await rest(who)
    await ok('room-' + who, who, `POST /combat/sites/${site.id}/auto-resolve`, undefined, draws('00005ce7e009'))
    await rest(who)
  }
  await explore('explore-in-the-fog', 'a', '00005ce7e00a')
  await explore('explore-without-fog', 'b', '00005ce7e00a')
  // Another effect of the same scene takes the place of the first one.
  await again('spell')
  await choose('dust', 'spell', 'dust')
  for (const [who, user] of [['a', a], ['b', b]]) {
    const { id: playerNodeId } = await createCopperNode(db, woods, user.id, 100)
    await ok('mine-' + who, who, 'POST /gathering/mine', { playerNodeId, turns: 500 }, draws('00005ce7e00b'))
  }
  await db.playerZoneEffect.updateMany({ where: { source: 'spell' }, data: { expiresAt: now } })
  await ok('the-dust-settles', 'a', 'GET /events/zone/' + woods)

  // Journeys: into the wild, back for free, to a town and out of it.
  const deep = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  await db.playerZoneDiscovery.create({ data: { playerId: b.id, zoneId: deep.id } })
  await db.playerRoadScene.deleteMany({ where: { playerId: b.id } })
  const travel = async (name, zoneId, seed) => {
    await setTurns(b, 10000)
    const { roadScene } = await ok(name, 'b', 'POST /zones/travel', { zoneId }, draws(seed))
    await rest('b')
    return roadScene && [roadScene.key, roadScene.zone.name]
  }
  // A scene happens in the wild zone where the journey ends, or else where it began.
  const meets = async (name, zoneId, seed, place) => {
    const met = await travel(name, zoneId, seed)
    assert.equal(met?.[1], place, name)
    return met[0]
  }
  const waits = async (name, key) => assert.equal((await current(name, 'b')).scene?.key, key, name)
  await choose('into-the-wild-go', await meets('into-the-wild', deep.id, '00005ce7e00c', 'Deep Forest'), 'go', undefined, 'b')
  assert.equal(await travel('back-for-free', woods, '00005ce7e00d'), undefined)
  // It waits until the player has left the place where the journey ended. The next journey can bring another one.
  await db.player.update({ where: { id: b.id }, data: { lastTravelledFromZoneId: null } })
  await waits('waits-in-town', await meets('to-town', b.homeTownId, '00005ce7e00e', 'Forest Edge'))
  await db.player.update({ where: { id: b.id }, data: { lastTravelledFromZoneId: null } })
  await waits('only-the-next', await meets('out-of-town', woods, '00005ce7e00f', 'Forest Edge'))
  const left = await meets('away-from-it', deep.id, '00005ce7e011', 'Deep Forest')
  // The way back does not bring it back.
  assert.equal(await travel('back-again', woods, '00005ce7e012'), undefined)
  await waits('it-is-over', undefined)
  await refuse(409, 'SCENE_IS_OVER', 'too-late', 'b', 'POST /road-scenes/choose', { sceneKey: left, option: 'go' })
}
