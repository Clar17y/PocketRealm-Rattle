import assert from 'node:assert/strict'
import { createCopperNode, draws, stateFixtures } from '../fixtures.mjs'

// No two of these numbers are equal, so a price or a chance in the wrong place shows.
const NUMBERS = {
  'EXPLORATION_CONSTANTS.AMBUSH_CHANCE_PER_TURN': 0.009,
  'EXPLORATION_CONSTANTS.ENCOUNTER_SITE_CHANCE_PER_TURN': 0.007,
  'EXPLORATION_CONSTANTS.RESOURCE_NODE_CHANCE': 0.004,
  'EXPLORATION_CONSTANTS.HIDDEN_CACHE_CHANCE': 0.003,
  'COMBAT_CONSTANTS.ENCOUNTER_TURN_COST': 70,
  'GATHERING_CONSTANTS.BASE_TURN_COST': 43,
  'WORLD_EVENT_CONSTANTS.BOSS_SIGNUP_TURN_COST': 350,
  'EXPEDITION_CONSTANTS.SIGNUP_TURN_COST': 620,
  'SPAR_CONSTANTS.TURN_COST': 210,
  'PVP_CONSTANTS.SCOUT_TURN_COST': 120,
  'PVP_CONSTANTS.CHALLENGE_TURN_COST': 590,
  'PVP_CONSTANTS.REVENGE_TURN_COST': 310,
  'PVP_CONSTANTS.K_FACTOR': 75,
}

/** Everything that costs turns at other prices, and explorations with other chances. */
export default async function ({ db, users, call, refuse, now }) {
  const { a, b, d } = users
  const { setTurns, setZone } = stateFixtures(db)
  const zoneId = a.currentZoneId
  const ok = (name, who, route, body, more) => call(name, who, route, body, { expected: '200', ...more })
  // One turn too few is refused. With five more turns those five are left.
  const pay = async (name, who, price, route, body) => {
    await setTurns(users[who], price - 1, { lastRegenAt: now })
    await refuse(400, 'INSUFFICIENT_TURNS', name + '-too-few', who, route, body)
    await setTurns(users[who], price + 5)
    const answer = await ok(name, who, route, body)
    const { currentTurns } = await db.turnBank.findUniqueOrThrow({ where: { playerId: users[who].id } })
    assert.equal(currentTurns, 5, name)
    await setTurns(users[who], 10000)
    return answer
  }

  // The server keeps what it reads for ten seconds, and here the clock stands still. So the numbers come first.
  await db.gameNumber.createMany({ data: Object.entries(NUMBERS).map(([key, value]) =>
    ({ key, value, lowest: 0, highest: 10000, whole: value >= 1, note: 'Trial' })) })
  // This version's spar looks for the player's id in the columns of the accounts, and a later one for the player who is active in
  // the friend's account. So both get an account that fits both.
  for (const user of [a, b]) {
    await db.account.update({ where: { id: user.accountId }, data: { activePlayerId: null } })
    await db.account.create({ data: { id: user.id, email: user.username + '@example.invalid', passwordHash: 'synthetic', emailVerified: true,
      activePlayerId: user.id } })
    await db.player.update({ where: { id: user.id }, data: { accountId: user.id } })
  }
  await db.player.updateMany({ where: { id: { in: [a.id, b.id, d.id] } }, data: {
    attributes: { vitality: 60, strength: 0, dexterity: 0, intelligence: 0, luck: 0, evasion: 0 }, currentHp: 404, lastHpRegenAt: now,
  } })

  // A fight, a room at once and one by hand.
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  await pay('fight', 'a', 70, 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  const { mobFamilyId } = await db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: mouse.id } })
  const site = async who => {
    const { id } = await db.encounterSite.create({ data: {
      playerId: users[who].id, zoneId, mobFamilyId, name: 'Mouse Burrow', size: 'small', discoveredAt: now, currentRoom: 1, totalRooms: 1,
      mobs: { mobs: [1, 2].map(slot => ({ slot, mobTemplateId: mouse.id, role: 'trash', prefix: null, status: 'alive', room: 1 })) },
    } })
    return 'POST /combat/sites/' + id
  }
  const [burrow, den] = [await site('a'), await site('b')]
  await ok('sites', 'a', 'GET /combat/sites')
  await pay('room', 'a', 140, burrow + '/auto-resolve')
  await ok('by-hand', 'b', den + '/start-room')
  for (let n = 1; ; n++) {
    const { outcome } = await ok('by-hand-' + n, 'b', den + '/round', { action: 'template', targetMobSlot: 1 })
    if (outcome !== 'ongoing') break
  }

  // Gathering, the second time while an event lowers the yield.
  const { id: playerNodeId } = await createCopperNode(db, zoneId, a.id, 100)
  const mine = (name, turns) => ok(name, 'a', 'POST /gathering/mine', { playerNodeId, turns })
  await refuse(400, 'INVALID_TURNS', 'mine-below-the-price', 'a', 'POST /gathering/mine', { playerNodeId, turns: 42 })
  await mine('mine', 130)
  const event = data => db.worldEvent.create({ data: { zoneId, title: 'Trial', description: 'Trial', startedAt: now, ...data } })
  await event({ type: 'resource', effectType: 'yield_down', effectValue: 0.3 })
  await mine('mine-in-an-event', 130)

  // Friends and opponents.
  const { id: friends } = await db.friendship.create({ data: { senderId: a.id, receiverId: b.id, status: 'accepted', acceptedAt: now } })
  await pay('spar', 'a', 210, `POST /friends/${friends}/spar`)
  for (const user of [a, b]) await setZone(user, a.homeTownId)
  await pay('scout', 'a', 120, 'POST /pvp/scout', { targetId: b.id })
  // This version answers an attacker who beats a player with an error, so both attackers come wounded.
  const wound = who => db.player.update({ where: { id: users[who].id }, data: { currentHp: 1, lastHpRegenAt: now } })
  await wound('a')
  await pay('challenge', 'a', 590, 'POST /pvp/challenge', { targetId: b.id })
  await wound('b')
  await pay('revenge', 'b', 310, 'POST /pvp/challenge', { targetId: a.id })
  for (const [who, user] of [['a', a], ['b', b]]) {
    await setZone(user, zoneId)
    await ok('rating-' + who, who, 'GET /pvp/rating')
  }

  // A boss. Only one of the two fighters can pay for the next round.
  await db.player.updateMany({ where: { id: { in: [a.id, b.id] } }, data: { currentHp: 404, lastHpRegenAt: now } })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const { encounter: { id } } = await ok('spawn', 'd', 'POST /admin/boss/spawn', { mobTemplateId: wolf.id, zoneId })
  for (const who of ['a', 'b']) await pay('boss-' + who, who, 350, `POST /boss/${id}/signup`, { autoSignUp: true })
  await setTurns(b, 349)
  await db.bossEncounter.update({ where: { id }, data: { nextRoundAt: new Date(now.getTime() - 60000) } })
  await ok('boss-round', 'a', 'GET /boss/' + id)
  const next = await db.bossParticipant.findMany({ where: { encounterId: id, roundNumber: 2 } })
  assert.deepEqual(next.map(place => [place.playerId, place.turnsCommitted]), [[a.id, 350]])
  await setTurns(b, 10000)

  // A raid.
  await setTurns(a, 60000)
  await call('guild', 'a', 'POST /guild', { name: 'Hill Watch', tag: 'HILL' }, { expected: '201' })
  await db.guild.updateMany({ data: { treasuryTurns: 200000 } })
  const { expedition } = await call('launch', 'a', 'POST /expedition/launch', { tier: 1 }, { expected: '201' })
  await pay('raid', 'a', 620, `POST /expedition/${expedition.id}/signup`)
  await db.guildExpedition.delete({ where: { id: expedition.id } })

  // Explorations: as usual, on the trail of a family, in search of a resource, and by a Champion while an event brings more monsters.
  const { resourceNodeId } = await db.playerResourceNode.findUniqueOrThrow({ where: { id: playerNodeId } })
  const found = new Set()
  const explore = async (name, seed, choice) => {
    await ok(name + '-estimate', 'a', `GET /exploration/estimate?turns=1000&zoneId=${zoneId}`)
    const { events } = await ok(name, 'a', 'POST /exploration/start', { zoneId, turns: 1000, ...choice }, draws(seed))
    for (const { type } of events) found.add(type)
    await db.player.update({ where: { id: a.id }, data: { currentHp: 404, lastHpRegenAt: now } })
  }
  await explore('explore', '0000c0575001')
  await explore('track', '0000c0575102', { trackingFamilyId: mobFamilyId })
  await explore('prospect', '0000c0575203', { prospectingResourceNodeId: resourceNodeId })
  await db.account.update({ where: { id: a.id }, data: { isPremium: true, premiumExpiresAt: new Date(now.getTime() + 30 * 86400_000) } })
  await event({ type: 'mob', effectType: 'spawn_rate_up', effectValue: 0.5 })
  await explore('champion', '0000c0575304')
  for (const type of ['ambush_victory', 'encounter_site', 'resource_node', 'hidden_cache']) assert(found.has(type), type)
}
