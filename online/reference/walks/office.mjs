// The administrator's desk, and what the players see of it.
import { stateFixtures } from '../fixtures.mjs'
import { walk } from '../walk.mjs'

const odd = w => w.pick([-1, 0, 1.5, '2', null, undefined, 10000001])
const number = (w, ...values) => w.chance(0.24) ? odd(w) : w.pick(values)
const actor = w => w.chance(0.83) ? 'd' : w.pick(['a', 'c', null])
const post = (w, path, body) => w.call(path.replaceAll('/', '-'), actor(w), 'POST /admin/' + path, body)
const read = (w, path, who = 'd') => w.call(path.replaceAll('/', '-'), who, 'GET /' + path)
const byId = { orderBy: { id: 'asc' } }
const skill = w => w.pick(['mining', 'magic', 'melee', 'ranged', 'crafting'])
const level = w => number(w, 1, 10, 100, w.between(2, 80))
const zone = w => w.chance(0.5) ? w.users.d.currentZoneId : w.pick(w.zones).id
const id = (w, good) => w.chance(0.8) ? good : w.pick([w.missing, '', w.users.b.id])

async function setup(w) {
  const { db, users: { d } } = w
  w.zones = await db.zone.findMany(byId)
  w.nodes = await db.resourceNode.findMany(byId)
  // The original lets the administrator call monsters that nobody can fight as a boss. Not here.
  w.mobs = await db.mobTemplate.findMany({ ...byId, where: { bossBaseHp: { not: null } } })
  w.families = await db.mobFamily.findMany(byId)
  w.items = await db.itemTemplate.findMany(byId)
  const state = stateFixtures(db)
  await state.setTurns(d, w.pick([0, 1, 9999, 10000]))
  await state.setGold(d, w.between(0, 5000))
}

const queries = {
  // Our server keeps each report for ten minutes, also beyond the end of a suite, and `admin` asks for a day.
  'analytics/balance': w => '?period=' + w.pick(['1h', '7d', '1h', '7d', '6h']),
  'analytics/latency': w => '?period=' + w.pick(['1h', '6h', '7d', 'bad']) + w.pick(['', '&action=combat.start', '&action=']),
  'analytics/latency/actions': w => '?period=' + w.pick(['1h', '24h', '7d', '']),
  'items/templates': w => w.pick(['', '?search=iron', '?type=weapon', '?type=0', '?search=pot&type=consumable']),
  'mob-families': w => w.chance(0.7) ? '?zoneId=' + id(w, zone(w)) : '',
  'resource-nodes': w => w.chance(0.7) ? '?zoneId=' + id(w, zone(w)) : '',
}

async function grantItem(w) {
  const template = w.pick(w.items)
  const result = await post(w, 'items/grant', {
    templateId: id(w, template.id), quantity: number(w, 1, 2, template.stackable ? 1000 : 3),
    rarity: w.pick([undefined, 'common', 'rare', 'legendary', 'silver']),
  })
  const item = result?.items?.[0]
  if (item && template.slot && w.chance(0.7))
    await w.call('wear', 'd', 'POST /equipment/equip', { itemId: item.id, slot: template.slot })
  if (w.chance(0.5)) await read(w, 'inventory')
}

async function premium(w) {
  const who = w.pick(Object.keys(w.users))
  await post(w, 'premium/grant', { playerId: id(w, w.users[who].id), days: number(w, 1, 14, 3650),
    reason: w.pick([undefined, '  prize  ', ' ', 'return']) })
  await read(w, 'premium/status', who)
}

async function cancel(w) {
  const events = await w.db.worldEvent.findMany({ ...byId, where: w.chance(0.75) ? { status: 'active' } : {} })
  const eventId = w.pick(events)?.id ?? w.missing
  await post(w, 'events/' + eventId + '/cancel')
  if (w.chance(0.5)) await read(w, 'events/' + eventId, 'a')
}

const spawnNode = w => post(w, 'resource-nodes/spawn', {
  resourceNodeId: id(w, w.pick(w.nodes).id), capacity: number(w, undefined, 1, 10000, w.between(2, 100)),
})

const attributes = w => post(w, 'player/attributes', {
  attributePoints: number(w, 0, 10, 125),
  attributes: w.pick([{}, undefined, { strength: 5, vitality: w.between(0, 55) }, { luck: 0 }, { speed: 1 }]),
})

const desk = [
  ...[...Object.keys(queries), 'zones', 'mobs', 'events/templates', 'events/active', 'scheduler-status']
    .map(path => [2, w => w.call(path.replaceAll('/', '-'), actor(w), 'GET /admin/' + path + (queries[path]?.(w) ?? ''))]),
  ...['turns/grant', 'tokens/grant', 'player/xp', 'guild/treasury']
    .map(path => [3, w => post(w, path, { amount: number(w, 1, 100000, w.between(2, 5000)) })]),
  ...['zones/discover-all', 'expedition/reset-cooldowns', 'expedition/fill'].map(path => [2, w => post(w, path)]),
  [3, premium],
  [4, grantItem],
  [3, w => post(w, 'player/level', { level: level(w) })],
  [3, attributes],
  [3, w => post(w, 'set-skill-level', { skillType: skill(w), level: level(w) })],
  [3, w => post(w, 'set-skill-levels', { skillTypes: w.pick([[], [skill(w)], [skill(w), skill(w), skill(w)]]), level: level(w) })],
  [4, w => post(w, 'zones/teleport', { zoneId: id(w, zone(w)) })],
  [3, spawnNode],
  [3, w => post(w, 'encounter/spawn', { mobFamilyId: id(w, w.pick(w.families).id),
    zoneId: zone(w), size: w.pick(['small', 'medium', 'large', 'tiny']) })],
  [4, w => post(w, 'events/spawn', { templateIndex: number(w, 0, 2, 6, 999, w.between(0, 12)),
    zoneId: zone(w), durationHours: w.pick([0.1, 0.01, 1.5, 168, undefined]) })],
  [3, w => post(w, 'boss/spawn', { mobTemplateId: id(w, w.pick(w.mobs).id), zoneId: zone(w) })],
  [4, cancel],
  [10, w => read(w, w.pick(['player', 'player/attributes', 'player/skills', 'zones', 'gathering/nodes', 'player/equipment']))],
  [6, w => read(w, w.pick(['events', 'boss/active', 'expedition/active', 'guild']), w.pick(['a', 'd']))],
]

export const office = seed => walk({ seed, steps: 300, setup, moves: desk })
