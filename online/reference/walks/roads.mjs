// One player on the road: trips, ambushes, rooms, rests, quests and badges.
import { levelXp, stateFixtures } from '../fixtures.mjs'
import { walk } from '../walk.mjs'

const past = (w, hours) => new Date(w.now.getTime() - hours * 3600000)
const player = w => w.db.player.findUniqueOrThrow({ where: { id: w.users.a.id } })
const post = (w, name, path, body) => w.call(name, 'a', 'POST /' + path, body)
const get = (w, path) => w.call(path.split('?')[0].replaceAll('/', '-'), 'a', 'GET /' + path)

async function setup(w) {
  const { db, users: { a }, now } = w
  const playerId = a.id
  w.zones = await db.zone.findMany({ orderBy: { id: 'asc' } })
  w.links = await db.zoneConnection.findMany({ orderBy: { toId: 'asc' } })
  const level = w.pick([5, 10, 20, 30])
  await db.player.update({ where: { id: playerId }, data: {
    attributePoints: w.between(4, 25), characterLevel: level, characterXp: levelXp(level + 1) - 1n,
    currentHp: w.pick([1, 40, 100]), tutorialStep: w.pick([-1, 0, 4]),
  } })
  await db.playerSkill.updateMany({ where: { playerId, skillType: 'melee' }, data: {
    xp: levelXp(21) - 1n, dailyXpGained: 500, lastXpResetAt: past(w, w.pick([1, 25])),
  } })
  await db.account.update({ where: { id: a.accountId }, data: {
    isPremium: true, premiumExpiresAt: past(w, w.pick([-24, 0, 1])),
  } })
  // On our server a new badge can overtake the chat line about a new map. So these badges are old.
  await db.playerAchievement.createMany({ data: [
    'combat_kills_100', 'combat_kills_1000', 'family_vermin_5000', 'combat_streak_10',
    'explore_zones_3', 'explore_full_1',
  ].map(achievementId => ({ playerId, achievementId, unlockedAt: now })) })
  const zoneId = a.currentZoneId
  const starter = await db.encounterSite.findFirstOrThrow({ where: { playerId } })
  const totalRooms = w.between(2, 4)
  const mobs = Array.from({ length: totalRooms }, (_, i) => ({
    ...starter.mobs.mobs[0], slot: i, room: i + 1, prefix: w.pick([null, 'weak', 'tough']),
  }))
  await db.encounterSite.create({ data: {
    playerId, zoneId, mobFamilyId: starter.mobFamilyId, name: 'Vermin Warren',
    size: 'medium', totalRooms, mobs: { mobs }, discoveredAt: past(w, 1),
  } })
  const turnsExplored = w.zones.find(z => z.id === zoneId).turnsToExplore - w.between(1, 500)
  await db.playerZoneExploration.upsert({
    where: { playerId_zoneId: { playerId, zoneId } },
    create: { playerId, zoneId, turnsExplored }, update: { turnsExplored },
  })
  // The original gives every quest of a fresh board the same time. So everybody starts with a board.
  await db.playerQuestState.upsert({ where: { playerId }, create: { playerId }, update: {} })
  const targets = { kill_mobs: 3, travel_zones: 2, explore_turns: 350, weekly_explore: 1800 }
  await db.playerQuest.createMany({ data: Object.entries(targets).map(([questKey, targetValue], i) => ({
    playerId, questKey, targetValue, cadence: i === 3 ? 'weekly' : 'daily', rewardAmount: i === 3 ? 15 : 5,
    assignedAt: past(w, i + 1), expiresAt: past(w, i === 3 ? -108 : -12),
  })) })
  if (w.chance(.5)) await db.guild.create({ data: {
    name: 'Wayfarers', tag: 'WAY', leaderId: playerId, taxRate: w.pick([1, 5, 10]),
    members: { create: { playerId, role: 'leader', lastActiveAt: past(w, 168) } },
  } })
  await get(w, 'quests')
  await get(w, 'events')
}

async function veteran(w) {
  await setup(w)
  const { a } = w.users
  const vitality = w.between(6, 16)
  await w.db.player.update({ where: { id: a.id }, data: {
    attributes: { strength: 18, vitality, dexterity: 3, intelligence: 0, luck: 5, evasion: 6 },
    currentHp: 100 + 5 * vitality, tutorialStep: -1,
  } })
  await stateFixtures(w.db).setTurns(a, 60000)
  await post(w, 'learn', 'skillpoints/allocate', { nodeId: 'melee_power_strike' })
  if (w.chance(.5)) await post(w, 'reset', 'skillpoints/respec')
  await post(w, 'set-out', 'exploration/start', { zoneId: a.currentZoneId, turns: w.pick([100, 101, 2499, 2500]) })
}

async function returning(w) {
  const { a } = w.users
  // A knockout long ago, because its badge could overtake a chat line, too.
  await w.db.playerAchievement.create({ data: {
    playerId: a.id, achievementId: 'secret_first_death', unlockedAt: past(w, 24),
  } })
  if (w.chance(.5)) await veteran(w)
  else await setup(w)
  await post(w, 'short-trip', 'exploration/start', { zoneId: a.currentZoneId, turns: 100 })
  for (const path of ['achievements', 'bestiary/bosses', 'player/skills'])
    await w.call('expired-' + path.replaceAll('/', '-'), 'expired', 'GET /' + path)
}

async function travel(w) {
  const { currentZoneId } = await player(w)
  const visited = await w.db.playerZoneDiscovery.findMany({ where: { playerId: w.users.a.id } })
  const near = w.links.filter(l => l.fromId === currentZoneId && visited.some(v => v.zoneId === l.toId))
  const zoneId = near.length && w.chance(.75) ? w.pick(near).toId : w.pick(w.zones).id
  await post(w, 'travel', 'zones/travel', { zoneId })
}

const stash = (w, ownerId) => w.db.item.updateMany({
  where: { ownerId, inStash: false, equipment: { none: {} } }, data: { inStash: true },
})

async function explore(w) {
  const p = await player(w)
  const zoneId = w.chance(.94) ? p.currentZoneId : w.pick(w.zones).id
  const turns = w.chance(.55) ? w.between(100, 2500)
    : w.pick([-1, 0, 99, 100, 101, 250, 500, 1000, 2499, 2500, 2501, 100.5])
  if (w.chance(.25)) await get(w, 'exploration/estimate?turns=' + turns + '&zoneId=' + zoneId)
  if (p.isRecovering && w.chance(.85)) await post(w, 'recover', 'hp/recover')
  const body = { zoneId, turns }
  if (w.chance(.25)) body.tier = w.pick([1, 2, 3, 4])
  if (w.chance(.22)) {
    const families = await w.db.zoneMobFamily.findMany({ where: { zoneId }, orderBy: { mobFamilyId: 'asc' } })
    body.trackingFamilyId = w.pick(families)?.mobFamilyId ?? w.missing
  } else if (w.chance(.25)) {
    const nodes = await w.db.resourceNode.findMany({ where: { zoneId }, orderBy: { id: 'asc' } })
    body.prospectingResourceNodeId = w.pick(nodes)?.id ?? w.missing
  }
  const result = await post(w, 'explore', 'exploration/start', body)
  if (result?.error?.code === 'OVER_ENCUMBERED' || w.chance(.15)) await stash(w, p.id)
}

async function room(w) {
  const p = await player(w)
  const sites = await w.db.encounterSite.findMany({
    where: { playerId: p.id }, orderBy: [{ name: 'asc' }, { id: 'asc' }],
  })
  const local = sites.filter(s => s.zoneId === p.currentZoneId)
  if (!local.length && w.chance(.7)) {
    if (p.isRecovering) return post(w, 'recover', 'hp/recover')
    if (w.zones.find(z => z.id === p.currentZoneId)?.zoneType === 'town') return travel(w)
    return explore(w)
  }
  const site = w.pick(local.length && w.chance(.88) ? local : sites)
  const id = w.chance(.15) ? w.pick([w.missing, 'lost', w.lastSite]) :
    p.activeEncounterSiteId ?? site?.id ?? w.lastSite
  const path = 'combat/sites/' + (id ?? w.missing) + '/'
  w.lastSite = id
  const action = w.pick(['start-room', 'auto-resolve', 'auto-resolve', 'start-room', 'round', 'abandon'])
  if (action === 'round') return post(w, action, path + action, { targetMobSlot: w.pick([0, 1, 0.5]) })
  const result = await post(w, action, path + action)
  if (action !== 'start-room' || result?.error) return
  if (w.chance(.25)) await post(w, 'resume', path + 'start-room')
  const limit = w.between(0, 9)
  for (let i = 0; i < limit; i++) {
    const reply = await post(w, 'round', path + 'round',
      w.chance(.5) ? {} : { action: 'template', targetMobSlot: w.pick([-1, 0, 1, 5]) })
    if (reply?.outcome !== 'ongoing') break
  }
}

async function rest(w) {
  const hp = w.chance(.5)
  const turns = w.pick([0, 1, 2, 10, 30, 104, 500, 1.5])
  const type = w.pick(['stamina', 'mana'])
  const query = hp ? 'hp/rest/estimate?' : 'resources/estimate?type=' + type + '&'
  if (w.chance(.7)) await get(w, query + 'turns=' + turns)
  await post(w, 'rest', hp ? 'hp/rest' : 'resources/rest', hp ? { turns } : { type, turns })
}

async function bank(w) {
  const { a } = w.users
  const { setTurns } = stateFixtures(w.db)
  await setTurns(a, w.pick([0, 49, 104, 2499, 10000, 60000]), {
    lastRegenAt: past(w, w.pick([0, .01, 1, 24])), regenProgress: w.pick([0, 50, 99]),
  })
  await get(w, 'turns')
}

async function quest(w) {
  const playerId = w.users.a.id
  const quests = await w.db.playerQuest.findMany({ where: { playerId }, orderBy: { questKey: 'asc' } })
  const action = w.pick(['claim', 'claim', 'reroll'])
  const pool = quests.filter(q => q.status === (action === 'claim' ? 'completed' : 'active'))
  const q = w.pick(pool.length && w.chance(.8) ? pool : quests)
  const id = w.chance(.85) ? q?.id ?? w.missing : w.pick([w.missing, 'old'])
  await post(w, action, 'quests/' + id + '/' + action)
}

async function bonus(w) {
  const playerId = w.users.a.id
  if (w.chance(.35)) {
    const daily = await w.db.playerQuest.findMany({
      where: { playerId, cadence: 'daily', status: { in: ['active', 'completed'] } }, orderBy: { questKey: 'asc' },
    })
    for (const q of daily) {
      if (q.status === 'active')
        await w.db.playerQuest.update({ where: { id: q.id }, data: {
          status: 'completed', currentValue: q.targetValue, completedAt: w.now,
        } })
      await post(w, 'claim-daily', 'quests/' + q.id + '/claim')
    }
  }
  await post(w, 'bonus', 'quests/bonus')
}

async function achievement(w) {
  const earned = await w.db.playerAchievement.findMany({
    where: { playerId: w.users.a.id }, orderBy: { achievementId: 'asc' },
  })
  const id = w.chance(.75) ? w.pick(earned).achievementId : w.pick(['combat_kills_5000', 'unknown'])
  if (w.chance(.4))
    await w.call('title', 'a', 'PUT /achievements/title', { achievementId: w.chance(.25) ? null : id })
  else await post(w, 'reward', 'achievements/' + id + '/claim')
}

async function event(w) {
  const events = await w.db.worldEvent.findMany({ orderBy: { title: 'asc' } })
  const id = w.chance(.7) ? w.pick(events)?.id : w.pick([w.missing, 'old'])
  await w.call('event', 'a', 'GET /events/' + (id ?? w.missing))
}

const reads = [
  'player', 'player/attributes', 'player/skills', 'player/buffs', 'player/equipment', 'skillpoints',
  'zones', 'game/bootstrap', 'turns', 'hp', 'resources', 'events', 'quests', 'achievements',
  'achievements/title', 'achievements/unclaimed-count', 'bestiary', 'bestiary/bosses', 'bestiary/expeditions',
]

async function read(w, path) {
  const who = w.chance(.12) ? 'expired' : 'a'
  if (path === 'game/bootstrap') {
    // The clock stands still, so new items tie in the order of the bag.
    const items = await w.db.item.findMany({ where: { ownerId: w.users.a.id, inStash: false } })
    if (new Set(items.map(i => i.createdAt.getTime())).size < items.length) path = 'player'
  }
  return w.call(path.replaceAll('/', '-'), who, 'GET /' + path)
}

const moves = [
  ...reads.map(path => [2, w => read(w, path)]),
  [14, explore],
  [9, travel],
  [14, room],
  [4, w => get(w, 'combat/sites?sort=' + w.pick(['recent', 'danger', 'old']) + '&pageSize=' + w.between(1, 12))],
  [2, async w => post(w, 'leave', 'combat/sites/abandon',
    w.chance(.25) ? {} : { zoneId: w.chance(.8) ? (await player(w)).currentZoneId : 'old' })],
  [4, event],
  [3, async w => w.call('local-events', 'a', 'GET /events/zone/' +
    (w.chance(.8) ? (await player(w)).currentZoneId : 'old'))],
  [4, bank],
  [7, rest],
  [3, w => post(w, 'recover', 'hp/recover')],
  [7, quest],
  [3, bonus],
  [6, achievement],
  [3, w => get(w, 'chat/activity/npc-reaction?npcKey=' +
    w.pick(['millbrook-tavern', 'millbrook-quest-board', 'town-guard', 'unknown', '']))],
  [4, w => post(w, 'allocate', 'skillpoints/allocate', {
    nodeId: w.pick(['melee_power_strike', 'melee_rending_slash', 'melee_cleave', 'melee_devastating_blow', w.missing]),
  })],
  [2, w => post(w, 'respec', 'skillpoints/respec')],
  [3, w => post(w, 'attributes', 'player/attributes', {
    attribute: w.pick(['strength', 'luck', 'vitality', 'dexterity', 'intelligence', 'evasion']),
    points: w.pick([0, 1, 2, 4, 10, .5]),
  })],
  [2, w => post(w, 'weapon', 'player/starter-weapon', { weaponType: w.pick(['melee', 'magic', 'ranged', 'axe']) })],
  [2, async w => w.call('tutorial', 'a', 'PATCH /player/tutorial', {
    step: w.chance(.65) ? (await player(w)).tutorialStep + 1 : w.pick([-1, 0, 13, 14]),
  })],
  [2, async w => w.call('settings', 'a', 'PATCH /player/settings', w.chance(.5)
    ? { homeTownId: (await player(w)).currentZoneId }
    : { defaultExploreTurns: w.pick([55, 100, 250, 2500]), quickRestHealPercent: w.pick([50, 75, 100]) })],
]

const journeys = [
  ...moves,
  [4, w => post(w, 'leave-site', 'combat/sites/' + w.pick([w.lastSite ?? w.missing, 'old']) + '/abandon')],
  [5, room],
  [4, async w => {
    const p = await player(w)
    if (p.isRecovering) await post(w, 'recover', 'hp/recover')
    else if (p.currentHp < 60) await post(w, 'heal', 'hp/rest', { turns: w.between(1, 60) })
    else if (w.zones.find(z => z.id === p.currentZoneId)?.zoneType === 'town') return travel(w)
    await explore(w)
  }],
]

export const roads = seed => walk({ seed, steps: 300, setup: returning, moves: journeys })
