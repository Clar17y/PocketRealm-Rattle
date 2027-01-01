// Duels in the Arena and hunts in the wild. Every actor has a weapon, a skill and a plan.
import { itemFixtures, stateFixtures } from '../fixtures.mjs'
import { walk } from '../walk.mjs'

const actors = ['a', 'b', 'c', 'd']
const weapons = ['Wooden Sword', 'Oak Shortbow', 'Oak Staff']
const attacks = ['normal_attack', 'light_attack', 'heavy_attack']
const guards = ['defend', 'counter', 'ward']
const talents = ['melee_power_strike', 'ranged_aimed_shot', 'magic_fire_bolt', 'magic_minor_heal',
  'melee_rending_slash', 'ranged_barbed_arrow', 'magic_enfeeble']
const potions = {
  use_hp_potion: 'Health Potion', use_mana_potion: 'Mana Potion', use_stamina_potion: 'Stamina Potion',
  use_resist_potion: 'Resist Potion', use_elixir_of_power: 'Elixir of Power', use_cleanse_potion: 'Cleansing Potion',
}
const byId = { id: 'asc' }
const actor = w => w.pick(actors)
const other = (w, who) => w.pick(actors.filter(key => key !== who))
const reader = (w, who) => w.chance(.1) ? w.pick([null, 'expired']) : who
const player = (w, who) => w.db.player.findUniqueOrThrow({ where: { id: w.users[who].id } })
const update = (w, who, data) => w.db.player.update({ where: { id: w.users[who].id }, data })
const slots = actions => actions.map((actionId, sortOrder) => ({ actionId, sortOrder }))

async function outfit(w, who, opening) {
  const { id } = w.users[who]
  const weapon = await w.findTemplate(w.pick(weapons))
  const item = await w.giveItem(id, weapon.id, {
    currentDurability: w.pick([0, .25, 1, 5, weapon.maxDurability]), maxDurability: weapon.maxDurability,
  })
  await w.call('arm', who, 'POST /equipment/equip', { slot: 'main_hand', itemId: item.id })
  // The skill of the weapon alone, because a reply lists several skills without asking for an order.
  const nodeId = w.pick(w.inTown ? talents.slice(0, 4) : talents.filter(id => id.startsWith(weapon.requiredSkill + '_')))
  await w.call('learn', who, 'POST /skillpoints/allocate', { nodeId })
  const actions = [opening, nodeId.slice(nodeId.indexOf('_') + 1), w.pick(attacks)]
  await w.call('opening', who, 'POST /templates', { name: 'Opening', slots: slots(actions) })
}

async function prepare(w) {
  Object.assign(w, stateFixtures(w.db), itemFixtures(w.db))
  // The order of durability losses in replies and stored logs is unspecified.
  await w.db.playerEquipment.updateMany({
    where: { playerId: { in: actors.map(key => w.users[key].id) }, slot: 'off_hand' }, data: { itemId: null },
  })
}

async function arena(w) {
  await prepare(w)
  w.inTown = true
  w.sequence = 0
  w.pairs = []
  // A spar takes the accounts of a friendship for players, so these accounts have the IDs of their players.
  // A later version looks for the character that is active in the friend's account. So that is the same player.
  await w.db.account.updateMany({ where: { id: { in: actors.map(key => w.users[key].accountId) } }, data: { activePlayerId: null } })
  await w.db.account.createMany({ data: actors.map(key => ({
    id: w.users[key].id, email: key + '@spar.invalid', passwordHash: 'fixture', role: w.users[key].role, activePlayerId: w.users[key].id,
  })) })
  for (const [i, who] of actors.entries()) {
    const { id: playerId, homeTownId } = w.users[who]
    await update(w, who, { accountId: playerId, currentZoneId: homeTownId, currentHp: w.between(42, 100) })
    // Keep this bracket clear of tied bot ratings.
    const rating = 3000 + i * 33 + w.below(23)
    await w.db.pvpRating.upsert({ where: { playerId }, create: { playerId, rating, bestRating: rating },
      update: { rating, bestRating: rating } })
    await outfit(w, who, w.pick([...attacks, ...guards]))
    if (who === 'd') continue
    const relation = await w.db.friendship.create({ data: {
      senderId: playerId, receiverId: w.users.d.id, status: 'accepted', acceptedAt: w.now,
    } })
    w.pairs.push({ id: relation.id, who })
  }
}

async function duel(w, scout) {
  let who = actor(w)
  let target = other(w, who)
  if (!scout && w.last && w.chance(.45))
    [who, target] = w.chance(.8) ? [...w.last].reverse() : w.last
  const user = w.users[who]
  const opponent = w.users[target].id
  if (w.chance(.34)) await w.db.pvpCooldown.updateMany({
    where: { attackerId: user.id, defenderId: opponent }, data: { expiresAt: new Date(w.now - 1000) },
  })
  if (w.chance(.19)) await update(w, who, {
    currentHp: w.pick([1, 17, 99]), currentZoneId: w.chance(.3) ? user.currentZoneId : user.homeTownId,
  })
  // With so little life the attacker mostly loses. The original can fail to answer a victory over a player.
  if (!scout) await update(w, who, { currentHp: w.between(1, 6) })
  const targetId = w.chance(.12) ? w.pick([user.id, w.missing, 'none', null]) : opponent
  const action = scout ? 'scout' : 'challenge'
  await w.call(action, who, 'POST /pvp/' + action, { targetId })
  // A winning attack can commit even when the reply is an error.
  const log = scout ? w.db.pvpScoutLog : w.db.pvpMatch
  const createdAt = new Date(w.now.getTime() - 600000 + ++w.sequence * 1000)
  const saved = await log.updateMany({ where: { createdAt: w.now }, data: { createdAt } })
  if (!scout && saved.count) w.last = [who, target]
}

async function notices(w, scout) {
  const who = w.last && !scout && w.chance(.5) ? w.last[1] : actor(w)
  const url = '/pvp/notifications' + (scout ? '/scouts' : '')
  const action = w.pick(['list', 'count', 'read'])
  if (action !== 'read')
    return w.call(action, reader(w, who), 'GET ' + url + (action === 'count' ? '/count' : ''))
  const id = w.users[who].id
  const rows = scout ? await w.db.pvpScoutLog.findMany({ where: { targetId: id }, orderBy: byId })
    : await w.db.pvpMatch.findMany({ where: { defenderId: id }, orderBy: byId })
  const selected = w.pick(rows)?.id ?? w.missing
  const ids = w.pick([undefined, [], [selected], [selected, w.missing, selected], [-1]])
  await w.call('read', who, 'POST ' + url + '/read', { [scout ? 'ids' : 'matchIds']: ids })
}

async function history(w) {
  const who = actor(w)
  if (w.chance(.48))
    return w.call('history', who, 'GET /pvp/history?page=' + w.pick([1, 1, 2, 0]) + '&pageSize=' + w.between(1, 9))
  const id = w.users[who].id
  const match = w.pick(await w.db.pvpMatch.findMany({ orderBy: byId,
    where: w.chance(.7) ? { OR: [{ attackerId: id }, { defenderId: id }] } : {} }))
  await w.call('detail', who, 'GET /pvp/history/' + (w.chance(.15) ? 'bad' : match?.id ?? w.missing))
}

async function spar(w) {
  const { who, id } = w.pick(w.pairs)
  const short = w.chance(.14)
  if (short) await w.setTurns(w.users[who], 0)
  await w.call('spar', who, 'POST /friends/' + (w.chance(.18) ? w.missing : id) + '/spar')
  if (short) await w.setTurns(w.users[who], 10000)
}

async function rest(w) {
  const who = actor(w)
  const p = await player(w, who)
  if (p.isRecovering || w.chance(.17)) return w.call('recover', who, 'POST /hp/recover')
  await w.call('rest', who, 'POST /hp/rest', { turns: w.pick([0, 5, 25, 90]) })
  if (w.inTown && p.currentZoneId !== p.homeTownId) await w.setZone(p, p.homeTownId)
}

const arenaMoves = [
  [16, w => duel(w, false)], [10, w => duel(w, true)], [10, spar], [11, history],
  [15, w => notices(w, true)], [15, w => notices(w, false)],
  [6, w => w.call('rating', reader(w, actor(w)), 'GET /pvp/rating')],
  [6, w => w.call('ladder', reader(w, actor(w)), 'GET /pvp/ladder')],
  [7, rest], [4, w => w.call('reset', actor(w), 'POST /skillpoints/respec')],
]

export const duels = seed => walk({ seed, steps: 300, setup: arena, moves: arenaMoves })

const hunter = w => w.pick(['a', 'b', 'c'])
const skill = w => w.pick(['melee', 'ranged', 'magic', undefined])

async function hunt(w) {
  await prepare(w)
  w.pending = []
  w.trained = new Set()
  w.created = w.now.getTime() - 600000
  await w.setTurns(w.users.b, 60000)
  w.mobs = await w.db.mobTemplate.findMany({
    where: { isBoss: false, isExpeditionMob: false, seasonId: null }, orderBy: byId,
  })
  w.mouse = w.mobs.find(m => m.name === 'Field Mouse')
  w.tome = await w.db.shopItem.findUniqueOrThrow({ where: { key: 'bestiary_tome' } })
  w.filler = await w.findTemplate('Copper Dagger')
  await w.db.dropTable.create({ data: { mobTemplateId: w.mouse.id, itemTemplateId: w.filler.id, dropChance: 1 } })
  for (const who of ['a', 'b', 'c']) {
    const { id: playerId } = w.users[who]
    const opening = w.pick(Object.keys(potions))
    const potion = await w.findTemplate(potions[opening])
    await w.giveItem(playerId, potion.id, { quantity: w.between(1, 4) })
    await update(w, who, {
      currentHp: w.between(15, 90), currentStamina: w.between(5, 90), currentMana: w.between(0, 50),
      attributes: { evasion: w.pick([0, 19, 31]), vitality: 0, luck: 0,
        strength: w.below(8), dexterity: w.below(8), intelligence: w.below(8) },
    })
    await w.db.playerQuestState.upsert({ where: { playerId }, update: { questTokens: 500 },
      create: { playerId, questTokens: 500, lastDailyReset: w.now, lastWeeklyReset: w.now } })
    await outfit(w, who, opening)
    await fight(w, who, w.mouse)
  }
  const summary = await w.db.activityLog.create({ data: {
    playerId: w.users.a.id, activityType: 'combat', turnsSpent: 50,
    result: { source: 'encounter_site', zoneId: w.mouse.zoneId, encounterSiteId: w.missing },
  } })
  w.summary = summary.id
  await w.db.activityLog.create({ data: {
    playerId: w.users.a.id, activityType: 'combat', turnsSpent: 50,
    result: { source: 'encounter_site_fight', summaryLogId: summary.id, mobTemplateId: w.mouse.id,
      mobName: w.mouse.name, room: 1, outcome: 'victory' },
  } })
  await overflow(w)
}

async function fight(w, who, mob, random = false) {
  const result = await w.call('fight', who, 'POST /combat/start', {
    zoneId: mob.zoneId, mobTemplateId: random ? undefined : mob.id, attackSkill: skill(w),
  })
  if (result?.pendingLootSessionId) w.pending.push({ who, sessionId: result.pendingLootSessionId })
}

async function encounter(w) {
  const who = hunter(w)
  const p = await player(w, who)
  if (p.isRecovering && w.chance(.8)) return w.call('recover', who, 'POST /hp/recover')
  const wound = w.pick(await w.db.persistedMob.findMany({ where: { playerId: p.id }, orderBy: byId }))
  const returning = wound && w.chance(.55)
  const mob = returning ? w.mobs.find(m => m.id === wound.mobTemplateId)
    : w.pick(w.chance(.35) ? w.mobs.filter(m => m.level <= 8) : w.mobs)
  if (returning && w.chance(.25)) await w.db.persistedMob.update({
    where: { id: wound.id }, data: { damagedAt: new Date(w.now - 7200000) },
  })
  if (w.chance(.1)) return w.call('miss', who, 'POST /combat/start', {
    zoneId: p.currentZoneId, mobTemplateId: w.pick([mob.id, w.missing]), attackSkill: w.pick(['ward', null, skill(w)]),
  })
  if (!p.activeEncounterSiteId && p.currentZoneId !== mob.zoneId) await w.setZone(p, mob.zoneId)
  await fight(w, who, mob, !returning && w.chance(.24))
}

async function overflow(w) {
  const ownerId = w.users.d.id
  const used = await w.db.item.count({ where: { ownerId, inStash: false, equipment: { none: {} } } })
  if (used < 24) await w.db.item.createMany({ data: Array.from({ length: 24 - used }, () => ({
    ownerId, templateId: w.filler.id,
  })) })
  await fight(w, 'd', w.mouse)
}

async function loot(w) {
  const entry = w.pick(w.pending)
  if (!entry) return overflow(w)
  const who = w.chance(.17) ? other(w, entry.who) : entry.who
  const sessionId = w.chance(.1) ? 'bad' : entry.sessionId
  if (w.chance(.44)) return w.call('pending', who, 'GET /inventory/loot/' + sessionId)
  if (w.chance(.5)) {
    const spare = await w.db.item.findFirst({
      where: { ownerId: w.users[who].id, templateId: w.filler.id, equipment: { none: {} } }, orderBy: byId,
    })
    if (spare) await w.call('discard', who, 'DELETE /inventory/' + (w.chance(.16) ? w.missing : spare.id))
  }
  const selectedIndices = w.pick([[0], [1, 0], [], [0, 0, 99], [-1], [1.5]])
  const claim = await w.call('keep', who, 'POST /inventory/loot/claim', { sessionId, selectedIndices })
  if (!claim?.error && w.chance(.6)) await w.call('again', who, 'POST /inventory/loot/claim', { sessionId, selectedIndices })
}

async function templates(w) {
  const who = hunter(w)
  const playerId = w.users[who].id
  const entries = await w.db.combatTemplate.findMany({ where: { playerId }, orderBy: byId })
  const chosen = w.pick(entries)
  const id = w.chance(.17) ? w.missing : chosen?.id ?? w.missing
  const path = '/templates/' + id
  const op = w.pick(['list', 'active', 'new', 'new', 'edit', 'delete', 'activate'])
  if (op === 'list' || op === 'active')
    return w.call(op, reader(w, who), 'GET /templates' + (op === 'active' ? '/active' : ''))
  if (op === 'delete') return w.call(op, who, 'DELETE ' + path)
  if (op === 'activate') return w.call(op, who, 'POST ' + path + '/activate')
  const rotation = slots([w.pick(guards), w.pick(attacks), w.pick(attacks)])
  const type = w.pick(['resource_below', 'resource_above', 'any_debuff', 'any_magic_dot', 'has_buff', 'no_debuff'])
  rotation[0].condition = type.startsWith('resource')
    ? { type, resource: w.pick(['hp', 'mana', 'stamina']), threshold: w.pick([0, 50, 100]) }
    : type.startsWith('any') ? { type } : { type, effectName: w.pick(['berserk', 'Resist Potion', 'poison']) }
  rotation[0].thenActionId = w.pick([...Object.keys(potions), ...attacks])
  if (w.chance(.23)) rotation[1].actionId = w.pick(['power_strike', 'unknown', 'fire_bolt', ''])
  if (w.chance(.25)) rotation.reverse()
  const body = { name: 'Rotation ' + w.below(12), slots: rotation }
  if (op === 'edit') return w.call(op, who, 'PATCH ' + path, body)
  const created = await w.call(op, who, 'POST /templates', body)
  if (created?.id) await w.db.combatTemplate.update({
    where: { id: created.id }, data: { createdAt: new Date(++w.created), updatedAt: w.now },
  })
  if (created?.id && w.chance(.6)) await w.call('switch', who, 'POST /templates/' + created.id + '/activate')
}

async function talentsMove(w) {
  const who = hunter(w)
  if (w.chance(.3)) return w.call('skills', reader(w, who), 'GET /skillpoints')
  if (w.chance(.3)) return w.call('reset', who, 'POST /skillpoints/respec')
  const nodeId = w.pick([...talents, 'melee_cleave', 'melee_devastating_blow', 'survival_improved_defend', 'none'])
  await w.call('learn', who, 'POST /skillpoints/allocate', { nodeId })
}

async function equipment(w) {
  const who = hunter(w)
  const ownerId = w.users[who].id
  const slot = w.pick(['main_hand', 'off_hand'])
  const op = w.pick(['wear', 'wear', 'remove', 'repair', 'all', 'inspect', 'sell'])
  // The worn pieces come as the table has them. The slots of `d` never change.
  if (op === 'inspect') return w.call(op, reader(w, 'd'), 'GET /player/equipment')
  if (op === 'all') return w.call(op, reader(w, who), 'POST /inventory/repair-equipped')
  if (op === 'remove') return w.call(op, who, 'POST /equipment/unequip', { slot: w.chance(.16) ? 'bad' : slot })
  if (op === 'wear') {
    const gear = await w.findTemplate(w.pick([...weapons, 'Iron Longsword', 'Mithril Blade']))
    const item = await w.giveItem(ownerId, gear.id, { currentDurability: w.pick([0, .01, .01, .5, 3]), maxDurability: gear.maxDurability })
    await w.call(op, who, 'POST /equipment/equip', { itemId: item.id, slot: w.chance(.8) ? 'main_hand' : slot })
    if (w.chance(.65)) await encounterForGear(w, who)
    return
  }
  const items = await w.db.item.findMany({ where: { ownerId }, orderBy: byId })
  const itemId = w.chance(.12) ? w.missing : w.pick(items)?.id
  if (op === 'sell' && w.chance(.8)) await w.setZone(w.users[who], w.users[who].homeTownId)
  await w.call(op, who, 'POST /inventory/' + op, { itemId })
}

async function encounterForGear(w, who) {
  const p = await player(w, who)
  const mob = w.pick(w.mobs.filter(m => m.zoneId === p.currentZoneId))
  if (!mob || p.activeEncounterSiteId) return
  await fight(w, who, mob)
  if (w.chance(.5)) await w.call('mend', who, 'POST /inventory/repair-equipped')
}

async function study(w) {
  const who = hunter(w)
  const mob = w.pick(w.mobs)
  if (w.chance(.37)) return w.call('tome', who, 'POST /shop/purchase/' + w.tome.id, {
    targetMobTemplateId: w.pick([mob.id, mob.id, w.mouse.id, undefined, w.missing]),
  })
  const path = w.pick(['', '', '/bosses', '/expeditions'])
  await w.call('book', reader(w, who), 'GET /bestiary' + path)
}

async function train(w) {
  const who = hunter(w)
  const p = await player(w, who)
  if (w.chance(.28)) return w.call('cooldown', reader(w, who), 'GET /training/cooldown')
  const travel = !p.activeEncounterSiteId && w.chance(.85)
  if (travel) await w.setZone(p, p.homeTownId)
  // Our training needs life. Without any the original fights and loses.
  if (!p.currentHp && !w.trained.has(who) && (travel || p.currentZoneId === p.homeTownId))
    return w.call('recover', who, 'POST /hp/recover')
  // Enough life to survive the first strike.
  const known = p.currentHp < 40 ? [] : await w.db.playerBestiary.findMany({
    where: { playerId: p.id }, orderBy: { mobTemplateId: 'asc' },
  })
  const mobTemplateId = w.chance(.16) ? w.missing : w.pick(known)?.mobTemplateId ?? w.mouse.id
  const result = await w.call('practice', who, 'POST /training/fight', { mobTemplateId, prefix: w.pick([null, null, null, 'tough']) })
  if (result?.combat) w.trained.add(who)
}

async function recent(w, who, query = '') {
  // The clock stands still, and the original asks for no order between equal times.
  const tied = await w.db.activityLog.findMany({
    where: { playerId: w.users[who].id, activityType: 'combat', createdAt: w.now }, orderBy: byId, select: { id: true },
  })
  for (const { id } of tied) await w.db.activityLog.update({ where: { id }, data: { createdAt: new Date(++w.created) } })
  await w.call('list', who, 'GET /combat/logs' + query)
}

async function logs(w) {
  const who = hunter(w)
  const op = w.pick(['list', 'detail', 'fights'])
  if (op === 'list') {
    const query = w.pick(['', '?outcome=fled', '?search=Mouse', '?source=encounter_site_room', '?sort=xp', '?page=-1'])
    const key = reader(w, who)
    return w.users[key] ? recent(w, key, query) : w.call(op, key, 'GET /combat/logs' + query)
  }
  const log = w.pick(await w.db.activityLog.findMany({
    where: { playerId: w.users[who].id, activityType: 'combat' }, orderBy: byId,
  }))
  const legacy = op === 'fights' && w.chance(.4)
  const id = legacy ? w.summary : w.chance(.18) ? 'bad' : log?.id ?? w.missing
  await w.call(op, legacy ? 'a' : who, 'GET /combat/logs/' + id + (op === 'fights' ? '/fights' : ''))
}

async function track(w) {
  const who = hunter(w)
  const zoneId = w.mouse.zoneId
  // Everybody comes along, because in the original those who left a zone still hear of its rare finds.
  await w.db.player.updateMany({
    where: { id: { in: actors.map(key => w.users[key].id) }, activeEncounterSiteId: null }, data: { currentZoneId: zoneId },
  })
  const families = await w.db.zoneMobFamily.findMany({ where: { zoneId }, orderBy: { mobFamilyId: 'asc' } })
  await w.call('track', who, 'POST /exploration/start', {
    zoneId, trackingFamilyId: w.chance(.2) ? w.missing : w.pick(families).mobFamilyId,
    turns: w.pick([10, 100, 250, 500, 1000]),
  })
}

async function sites(w) {
  const who = hunter(w)
  const p = await player(w, who)
  const zoneId = w.mouse.zoneId
  const op = w.pick(['list', 'abandon', 'all', 'auto-resolve', 'auto-resolve', 'start-room', 'start-room'])
  if (op === 'list') return w.call('sites', who, 'GET /combat/sites?sort=' + w.pick(['danger', 'recent', 'bad']))
  if (op === 'all') return w.call(op, who, 'POST /combat/sites/abandon', w.pick([{}, { zoneId }, { zoneId: 0 }]))
  let site = w.pick(await w.db.encounterSite.findMany({ where: { playerId: p.id }, orderBy: byId }))
  if (!site && !p.activeEncounterSiteId) {
    const { mobFamilyId } = await w.db.mobFamilyMember.findFirstOrThrow({ where: { mobTemplateId: w.mouse.id } })
    const mobs = Array.from({ length: w.between(1, 3) }, (_, slot) => ({
      slot, room: 1, mobTemplateId: w.mouse.id, prefix: w.pick(['tough', null]), role: 'trash', status: 'alive',
    }))
    site = await w.db.encounterSite.create({ data: {
      playerId: p.id, zoneId, mobFamilyId, name: 'Mouse Den', size: 'small', mobs: { mobs }, currentRoom: 1, totalRooms: 1,
    } })
  }
  if (!p.activeEncounterSiteId && site && w.chance(.83)) await w.setZone(p, site.zoneId)
  const id = w.chance(.13) ? 'bad' : p.activeEncounterSiteId ?? site?.id ?? w.missing
  const url = 'POST /combat/sites/' + id + '/'
  if (op === 'abandon') return w.call(op, who, url + op)
  // Rested players without potions, so that a room is short.
  let plan
  if (!p.activeEncounterSiteId && !p.isRecovering) {
    await update(w, who, { currentStamina: 100, currentMana: 80 })
    plan = await w.db.combatTemplate.findFirst({ where: { playerId: p.id, isActive: true }, include: { slots: true } })
  }
  const drinks = plan?.slots.some(s => s.actionId in potions || s.thenActionId in potions)
  if (drinks) await w.db.combatTemplate.update({ where: { id: plan.id }, data: { isActive: false } })
  await w.call(op, who, url + op)
  for (let i = 0; op === 'start-room' && i < 5; i++) {
    const result = await w.call('round', who, url + 'round', { action: 'template', targetMobSlot: w.pick([0, 1, 2, 9]) })
    if (result?.outcome !== 'ongoing') break
  }
  if (drinks) await w.db.combatTemplate.update({ where: { id: plan.id }, data: { isActive: true } })
}

export const hunts = seed => walk({
  seed, steps: 300, setup: hunt,
  moves: [
    [20, encounter], [7, rest], [16, templates], [7, talentsMove], [15, equipment],
    [4, overflow], [8, loot], [8, study], [6, train], [9, logs], [4, track], [11, sites],
  ],
})
