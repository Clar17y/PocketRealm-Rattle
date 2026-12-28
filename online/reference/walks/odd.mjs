// Strange input on every route. `fields` names each field of the original's input rules. From it comes a deck of wrong
// values, bodies, queries, paths and sessions, and every walk plays its own part of that deck in changing states.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { expeditionMember, levelXp, starterMaxHp, tierOneRooms } from '../fixtures.mjs'
import { password, token } from '../session.mjs'
import { load } from '../storage.mjs'
import { dice, walk } from '../walk.mjs'

const int = (min, max) => ({ type: 'int', min, max })
const number = (min, max) => ({ type: 'number', min, max })
const digits = (min, max) => ({ type: 'digits', min, max })
const loose = min => ({ type: 'loose', min })
const id = kind => ({ type: 'id', kind })
const text = (min, max, kind = 'words') => ({ type: 'text', min, max, kind })
const word = (...words) => ({ type: 'word', words })
const flag = { type: 'flag' }
const date = { type: 'date' }
const link = { type: 'link' }
const email = { type: 'email' }
const list = (item, min = 0, max = 60) => ({ type: 'list', item, min, max })
const form = fields => ({ type: 'form', fields })
const record = (keys, item) => ({ type: 'record', keys, item })
const maybe = field => ({ ...field, optional: true })

const page = { page: maybe(digits(1)) }
const pages = { ...page, pageSize: maybe(digits(1, 50)) }
const rarities = ['common', 'uncommon', 'rare', 'epic', 'legendary']
const rarity = maybe(word('none', ...rarities))
const attributes = ['vitality', 'strength', 'dexterity', 'intelligence', 'luck', 'evasion']
const skills = ['melee', 'ranged', 'magic', 'mining', 'foraging', 'woodcutting', 'refining', 'tanning', 'weaving',
  'weaponsmithing', 'armorsmithing', 'leatherworking', 'tailoring', 'alchemy', 'jewelcrafting']
const slots = ['head', 'neck', 'chest', 'gloves', 'belt', 'legs', 'boots', 'main_hand', 'off_hand', 'ring', 'charm', 'backpack']
const statuses = ['new', 'needs_info', 'duplicate', 'accepted', 'rejected', 'security', 'known_issue', 'closed']
const slot = form({
  sortOrder: int(0), actionId: text(1, undefined, 'action'),
  condition: maybe(form({
    type: word('resource_below', 'resource_above', 'has_buff', 'has_debuff', 'no_buff', 'no_debuff', 'any_debuff', 'any_magic_dot'),
    resource: maybe(word('hp', 'stamina', 'mana')), threshold: maybe(int(0, 100)), effectName: maybe(text(1)),
  })),
  thenActionId: maybe(text(1, undefined, 'action')),
})
const of = kind => ({ path: { id: id(kind) } })
const any = kind => ({ path: { id: text(1, undefined, kind) } })
const guild = body => ({ ...any('guild'), ...(body ? { body } : {}) })
const items = { body: { itemIds: list(id('item'), 1, 50) } }
const stack = kind => ({ body: { itemId: id(kind), quantity: maybe(loose(1)) } })
const tickets = { query: { status: maybe(text(1, undefined, 'statuses')), limit: maybe(digits(1, 500)), createdAfter: maybe(date) } }
const forge = { body: { itemId: id('item'), sacrificialItemId: id('item') } }

const fields = {
  'PUT /achievements/title': { body: { achievementId: maybe(text(0, undefined, 'badge')) } },
  'POST /achievements/:id/claim': any('badge'),
  'GET /admin/analytics/balance': { query: { period: maybe(word('1h', '24h', '7d', '30d')) } },
  'GET /admin/analytics/latency': { query: { period: maybe(word('1h', '6h', '24h', '7d', '30d')), action: maybe(text(0, 64)) } },
  'GET /admin/analytics/latency/actions': { query: { period: maybe(word('1h', '6h', '24h', '7d', '30d')) } },
  'POST /admin/boss/spawn': { body: { mobTemplateId: id('bossMob'), zoneId: id('zone') } },
  'POST /admin/encounter/spawn': { body: { mobFamilyId: id('family'), zoneId: id('zone'), size: word('small', 'medium', 'large') } },
  'POST /admin/events/spawn': { body: {
    templateIndex: int(0), zoneId: id('zone'), durationHours: maybe(number(0.1, 168)), target: maybe(text(1)),
  } },
  'POST /admin/events/:id/cancel': any('event'),
  'POST /admin/guild/treasury': { body: { amount: int(1, 10000000) } },
  'POST /admin/items/grant': { body: {
    templateId: text(1, undefined, 'good'), rarity: maybe(word(...rarities)), quantity: maybe(int(1, 1000)),
  } },
  'GET /admin/items/templates': { query: { search: maybe(text(0)), type: maybe(text(0, undefined, 'goodType')) } },
  'GET /admin/mob-families': { query: { zoneId: maybe(text(0, undefined, 'zone')) } },
  'GET /admin/resource-nodes': { query: { zoneId: maybe(text(0, undefined, 'zone')) } },
  'POST /admin/player/attributes': { body: { attributePoints: maybe(int(0)), attributes: maybe(record(attributes, int(0))) } },
  'POST /admin/player/level': { body: { level: int(1, 100) } },
  'POST /admin/player/xp': { body: { amount: int(1) } },
  'POST /admin/premium/grant': { body: { playerId: text(1, undefined, 'player'), days: int(1, 3650), reason: maybe(text(1, 500)) } },
  'POST /admin/resource-nodes/spawn': { body: { resourceNodeId: id('node'), capacity: maybe(int(1, 10000)) } },
  'POST /admin/seasons': { body: {
    name: text(1, 64), startsAt: date, endsAt: date,
    constantOverrides: maybe(record(['TURN_CONSTANTS', 'x'], record(['BANK_CAP', 'x'], number()))), features: maybe(list(text(0))),
  } },
  ...Object.fromEntries(['activate', 'bootstrap', 'end', 'evaluate-rewards', 'merge']
    .map(action => ['POST /admin/seasons/:id/' + action, any('season')])),
  'POST /admin/set-skill-level': { body: { skillType: word(...skills), level: int(1, 100) } },
  'POST /admin/set-skill-levels': { body: { skillTypes: list(word(...skills), 1), level: int(1, 100) } },
  'POST /admin/tokens/grant': { body: { amount: int(1, 100000) } },
  'POST /admin/turns/grant': { body: { amount: int(1, 1000000) } },
  'POST /admin/zones/teleport': { body: { zoneId: id('zone') } },
  'POST /auth/change-email': { body: { email, password: text(0, undefined, 'password') } },
  'POST /auth/change-password': { body: { currentPassword: text(0, undefined, 'password'), newPassword: text(10, 100, 'password') } },
  'POST /auth/forgot-password': { body: { email } },
  'POST /auth/join-season': { body: { username: text(3, 32, 'username') } },
  'POST /auth/login': { body: { email, password: text(0, undefined, 'password') } },
  'POST /auth/logout': { body: { refreshToken: text(1, undefined, 'session') } },
  'POST /auth/refresh': { body: { refreshToken: text(1, undefined, 'session') } },
  'POST /auth/register': { body: { username: text(3, 32, 'username'), email, password: text(10, 100, 'password') } },
  'POST /auth/reset-password': { body: { token: text(1, undefined, 'reset'), password: text(10, 100, 'password') } },
  'POST /auth/switch-player': { body: { playerId: text(1, undefined, 'player') } },
  'POST /auth/verify-email': { body: { token: text(1, undefined, 'verification') } },
  'GET /boss/history': { query: pages },
  'GET /boss/:id': of('boss'),
  'GET /boss/:id/round/:num': { path: { id: id('boss'), num: digits(1) } },
  'POST /boss/:id/signup': { ...of('boss'), body: { autoSignUp: maybe(flag) } },
  'POST /casino/exchange': { body: { turns: int(1) } },
  'POST /casino/roulette/bet': { body: {
    betType: word('straight', 'split', 'red', 'black', 'odd', 'even', 'dozen', 'column', 'corner'),
    betValue: text(0, undefined, 'bet'), amount: int(1),
  } },
  'GET /chat/activity/npc-reaction': { query: { npcKey: text(1, 64, 'npc') } },
  'GET /chat/history': { query: {
    channelType: word('world', 'zone', 'guild', 'casino'), channelId: text(1, 64, 'channel'),
    messageType: maybe(word('player', 'system', 'activity', 'non_activity')),
  } },
  'GET /combat/logs': { query: {
    ...pages, outcome: maybe(word('victory', 'defeat', 'fled')),
    source: maybe(word('zone_combat', 'encounter_site', 'encounter_site_room', 'exploration_ambush', 'travel_ambush')),
    zoneId: maybe(id('zone')), mobTemplateId: maybe(id('mob')), sort: maybe(word('recent', 'xp')), search: maybe(text(1, 64)),
  } },
  'GET /combat/logs/:id': of('log'),
  'GET /combat/logs/:id/fights': of('log'),
  'GET /combat/sites': { query: { zoneId: maybe(id('zone')), mobFamilyId: maybe(id('family')), sort: maybe(word('recent', 'danger')), ...pages } },
  'POST /combat/sites/abandon': { body: { zoneId: maybe(id('zone')) } },
  'POST /combat/sites/:id/abandon': of('site'),
  'POST /combat/sites/:id/auto-resolve': of('site'),
  'POST /combat/sites/:id/round': { ...of('site'), body: { action: maybe(word('template')), targetMobSlot: maybe(int()) } },
  'POST /combat/sites/:id/start-room': of('site'),
  'POST /combat/start': { body: { zoneId: id('here'), mobTemplateId: maybe(id('mobHere')), attackSkill: maybe(word('melee', 'ranged', 'magic')) } },
  'POST /crafting/craft': { body: { recipeId: id('recipe'), quantity: maybe(int(1, 99999)) } },
  'POST /crafting/forge/reroll': forge,
  'POST /crafting/forge/upgrade': forge,
  'POST /crafting/salvage': { body: { itemId: id('item') } },
  'POST /crafting/salvage/batch': items,
  'POST /discord/link': { body: { code: text(1, undefined, 'code') } },
  'POST /equipment/equip': { body: { itemId: id('item'), slot: word(...slots) } },
  'POST /equipment/unequip': { body: { slot: word(...slots) } },
  'GET /events/zone/:zoneId': { path: { zoneId: id('zone') } },
  'GET /events/:id': of('event'),
  'GET /expedition/history': { query: pages },
  'POST /expedition/launch': { body: { tier: int(1, 3) } },
  'POST /expedition/shop/purchase': { body: { itemId: text(0, undefined, 'relic') } },
  'GET /expedition/:id': of('expedition'),
  ...Object.fromEntries(['abandon', 'auto-resolve', 'force-round', 'force-start', 'recover', 'signup']
    .map(action => ['POST /expedition/:id/' + action, of('expedition')])),
  'PATCH /expedition/:id/heal-target': { ...of('expedition'), body: { healTargetPlayerId: id('player') } },
  'PATCH /expedition/:id/target': { ...of('expedition'), body: { targetMobId: text(0) } },
  'GET /exploration/estimate': { query: { turns: digits(100, 2500), zoneId: maybe(id('zone')) } },
  'POST /exploration/start': { body: {
    zoneId: id('here'), turns: int(100, 2500), tier: maybe(int(1)),
    trackingFamilyId: maybe(id('family')), prospectingResourceNodeId: maybe(id('node')),
  } },
  'POST /friends/block': { body: { targetId: id('player') } },
  'DELETE /friends/block/:id': any('block'),
  'POST /friends/mail': { body: { recipientId: id('player'), subject: text(1, 100), body: text(1, 1000) } },
  'GET /friends/mail/inbox': { query: page },
  'GET /friends/mail/sent': { query: page },
  'DELETE /friends/mail/:id': any('mail'),
  'GET /friends/mail/:id': any('mail'),
  'POST /friends/request': { body: { targetId: id('player') } },
  'POST /friends/request/search': { body: { username: text(1, 32, 'username') } },
  'POST /friends/requests/:id/accept': any('friendRequest'),
  'POST /friends/requests/:id/decline': any('friendRequest'),
  'DELETE /friends/:id': any('friend'),
  'GET /friends/:id/profile': any('friend'),
  'POST /friends/:id/spar': any('friend'),
  'POST /gathering/mine': { body: { playerNodeId: id('playerNode'), turns: int(1) } },
  'GET /gathering/nodes': { query: {
    zoneId: maybe(id('zone')), resourceType: maybe(text(1, 32, 'ore')), skillRequired: maybe(word('mining', 'foraging', 'woodcutting')), ...pages,
  } },
  'POST /guild': { body: { name: text(3, 32), tag: text(2, 4, 'tag'), description: maybe(text(0, 200)) } },
  'GET /guild/search': { query: { query: maybe(text(0, 64)), ...page } },
  'DELETE /guild/:id': guild(),
  'GET /guild/:id': guild(),
  'PATCH /guild/:id': guild({
    recruitmentMode: maybe(word('open', 'request_to_join', 'closed')), minLevelRequirement: maybe(int(0, 100)),
    taxRate: maybe(int(0, 20)), description: maybe(text(0, 200)),
  }),
  ...Object.fromEntries(['contracts', 'log', 'projects', 'requests', 'specialization', 'upgrades']
    .map(part => ['GET /guild/:id/' + part, { ...guild(), ...(part === 'log' ? { query: page } : {}) }])),
  ...Object.fromEntries(['demote', 'kick', 'promote', 'transfer']
    .map(action => ['POST /guild/:id/' + action, guild({ targetId: id('player') })])),
  ...Object.fromEntries(['join', 'leave', 'request'].map(action => ['POST /guild/:id/' + action, guild()])),
  ...Object.fromEntries(['accept', 'reject'].map(action => ['POST /guild/:id/requests/:requestId/' + action,
    { path: { id: text(1, undefined, 'guild'), requestId: text(1, undefined, 'guildRequest') } }])),
  'POST /guild/:id/projects/start': guild({ projectKey: text(1, undefined, 'projectKey') }),
  'POST /guild/:id/projects/:projectId/contribute/materials': {
    path: { id: text(1, undefined, 'guild'), projectId: text(1, undefined, 'project') },
    body: { templateId: id('material'), quantity: int(1) },
  },
  'POST /guild/:id/projects/:projectId/contribute/turns': {
    path: { id: text(1, undefined, 'guild'), projectId: text(1, undefined, 'project') },
    body: { amount: int(1), source: maybe(word('player', 'guild')) },
  },
  'POST /guild/:id/specialization/respec': guild({ path: word('warfare', 'industry', 'discovery') }),
  'POST /guild/:id/specialization/select': guild({ path: word('warfare', 'industry', 'discovery') }),
  'POST /guild/:id/upgrades/activate': guild({ upgradeKey: text(1, undefined, 'upgrade'), tier: int(1) }),
  'POST /hp/rest': { body: { turns: int(1) } },
  'GET /hp/rest/estimate': { query: { turns: digits(1) } },
  'POST /inventory/loot/claim': { body: { sessionId: id('loot'), selectedIndices: list(int(0)) } },
  'GET /inventory/loot/:sessionId': { path: { sessionId: id('loot') } },
  'POST /inventory/repair': { body: { itemId: id('item') } },
  'POST /inventory/sell': stack('item'),
  'POST /inventory/sell/bulk': items,
  'POST /inventory/stash/deposit': stack('item'),
  'POST /inventory/stash/deposit/batch': items,
  'POST /inventory/stash/withdraw': stack('stashed'),
  'POST /inventory/stash/withdraw/batch': { body: { itemIds: list(id('stashed'), 1, 50) } },
  'POST /inventory/use': { body: { itemId: id('potion') } },
  'DELETE /inventory/:id': { ...of('item'), query: { quantity: maybe(digits(1)) } },
  'GET /leaderboard/crowns': { query: { around_me: maybe(text(0, undefined, 'yes')), limit: maybe(digits(1, 100)) } },
  'GET /leaderboard/:category': {
    path: { category: text(1, undefined, 'category') },
    query: { around_me: maybe(text(0, undefined, 'yes')), period: maybe(word('weekly', 'alltime')), seasonId: maybe(text(0, undefined, 'season')) },
  },
  'POST /notifications/subscribe': { body: { endpoint: link, keys: form({ p256dh: text(1), auth: text(1) }) } },
  'DELETE /notifications/unsubscribe': { body: { endpoint: link } },
  'POST /player/attributes': { body: { attribute: word(...attributes), points: maybe(int(1)) } },
  'PATCH /player/settings': { body: {
    combatLogSpeedMs: maybe(int(100, 1000)), explorationSpeedMs: maybe(int(100, 1000)), autoSkipKnownCombat: maybe(flag),
    defaultExploreTurns: maybe(int(100, 2500)), quickRestHealPercent: maybe(int(25, 100)), defaultRefiningMax: maybe(flag),
    lowHpWarning: maybe(flag), confirmRarity: rarity, lootRevealRarity: rarity, forgeConfirmRarity: rarity, homeTownId: maybe(id('here')),
    ...Object.fromEntries(['showNpcDialogue', 'showItemFlavourText', 'showBestiaryLore', 'notifyPvpAttack', 'notifyPvpScout', 'notifyBossAppeared',
      'notifyBossKilled', 'notifyTurnBankFull', 'notifyExpeditionStarted', 'notifyExpeditionFinished'].map(name => [name, maybe(flag)])),
  } },
  'POST /player/starter-weapon': { body: { weaponType: word('melee', 'ranged', 'magic') } },
  'PATCH /player/tutorial': { body: { step: int(-1, 13) } },
  'POST /premium/confirm': { body: { sessionId: text(1) } },
  'POST /pvp/challenge': { body: { targetId: id('player') } },
  'GET /pvp/history': { query: pages },
  'GET /pvp/history/:matchId': { path: { matchId: id('match') } },
  'POST /pvp/notifications/read': { body: { matchIds: maybe(list(id('match'))) } },
  'POST /pvp/notifications/scouts/read': { body: { ids: maybe(list(id('scouting'))) } },
  'POST /pvp/scout': { body: { targetId: id('player') } },
  'POST /quests/:id/claim': of('quest'),
  'POST /quests/:id/reroll': of('quest'),
  'GET /resources/estimate': { query: { type: word('stamina', 'mana'), turns: digits(1) } },
  'POST /resources/rest': { body: { type: word('stamina', 'mana'), turns: int(1) } },
  'GET /seasons/:id/hall-of-fame': any('season'),
  'POST /shop/purchase/:itemId': {
    path: { itemId: id('shopItem') },
    body: { targetZoneId: maybe(id('zone')), targetMobTemplateId: maybe(id('mob')), targetContractId: maybe(id('contract')) },
  },
  'POST /skillpoints/allocate': { body: { nodeId: text(1, undefined, 'talent') } },
  'GET /support/tickets': tickets,
  'GET /support/tickets/export': tickets,
  'POST /support/tickets': { body: {
    privacy: word('public_candidate', 'private', 'not_sure'),
    category: word('bug', 'suggestion', 'balance', 'account', 'security', 'abuse', 'other'),
    area: word('combat', 'exploration', 'crafting', 'inventory', 'social', 'guild', 'casino', 'payments', 'auth', 'mobile', 'performance', 'other'),
    title: text(5, 120), description: text(10, 4000),
    ...Object.fromEntries(Object.entries({
      expectedBehavior: 2000, actualBehavior: 2000, reproductionSteps: 3000, screen: 80, appVersion: 80, apiVersion: 80,
      browser: 160, device: 160, requestId: 64, sentryEventId: 64,
    }).map(([name, max]) => [name, maybe(text(0, max))])),
    attachments: maybe(list(form({ name: text(0, 160), url: link, contentType: maybe(text(0, 120)), sizeBytes: maybe(int(0, 10000000)) }), 0, 5)),
  } },
  'PATCH /support/tickets/:publicId': {
    path: { publicId: text(1, undefined, 'ticket') },
    body: {
      status: maybe(word(...statuses)), note: maybe(text(0, 2000)), githubIssueUrl: maybe(link),
      duplicateTicketIds: maybe(list(text(0, 24, 'ticket'), 0, 20)),
      sensitivityFlags: maybe(list(word('personal_data', 'payment', 'account', 'security', 'exploit', 'harassment'), 0, 8)),
    },
  },
  'POST /templates': { body: { name: text(1, 64), slots: list(slot, 1) } },
  'PATCH /templates/:id': { ...any('template'), body: { name: maybe(text(1, 64)), slots: maybe(list(slot, 1)) } },
  'DELETE /templates/:id': any('template'),
  'POST /templates/:id/activate': any('template'),
  'POST /training/fight': { body: { mobTemplateId: id('mob'), prefix: maybe(text(0, undefined, 'prefix')) } },
  'POST /vex/exchanges/:exchangeKey/purchase': { path: { exchangeKey: text(1, undefined, 'exchange') }, body: { targetItemId: maybe(id('item')) } },
  'POST /zones/travel': { body: { zoneId: id('zone') } },
}

const routes = load('routes.json').included.map(name => {
  const route = name.replace(' /api/v1', ' ')
  const spec = fields[route] ?? {}
  assert.deepEqual([...route.matchAll(/:(\w+)/g)].map(m => m[1]), Object.keys(spec.path ?? {}), route)
  return { route, method: route.split(' ')[0], ...spec }
})
for (const route of Object.keys(fields)) assert(routes.some(r => r.route === route), route)

// Sensible values: what the database holds now, or a new row where there is none.
const letters = (w, n) => Array.from({ length: n }, () => w.pick([...'ABCDEFGHJKLMNPQRSTUVWXYZ'])).join('')
const hours = (w, n) => new Date(w.now.getTime() + n * 3600000)
// Lists sort by time and leave ties to the table, so no two rows get the same one.
const earlier = w => new Date(w.now.getTime() - 60000 * (w.minutes = (w.minutes ?? 300) + 1))
// Lists of guilds sort by level only.
const level = w => (w.level = (w.level ?? 4) + 1)
const some = async (w, model, where, take = 40) =>
  w.pick(await w.db[model].findMany({ where, orderBy: { id: 'asc' }, take }))
const place = async (w, me) =>
  (await w.db.player.findUnique({ where: { id: me.id }, select: { currentZoneId: true } }))?.currentZoneId ?? w.zones[1].id
const others = (w, me) => ['a', 'b', 'c', 'd'].map(key => w.users[key]).filter(user => user.id !== me.id)

function give(w, me, name, data = {}) {
  const { id: templateId, maxDurability } = w.goods.find(g => g.name === name)
  return w.db.item.create({ data: {
    ownerId: me.id, templateId, rarity: 'common', quantity: 1, createdAt: earlier(w),
    ...(maxDurability ? { maxDurability, currentDurability: maxDurability } : {}), ...data,
  } })
}

async function band(w, me) {
  const member = await w.db.guildMember.findUnique({ where: { playerId: me.id } })
  return member?.guildId ?? (await some(w, 'guild', {}))?.id
}

async function mailed(w, me, model) {
  const secret = 'sample-link-' + letters(w, 6)
  await w.db[model].deleteMany({ where: { accountId: me.accountId } })
  await w.db[model].create({ data: {
    accountId: me.accountId, tokenHash: createHash('sha256').update(secret).digest('hex'), expiresAt: hours(w, w.pick([1, 1, 1, -1])),
  } })
  return secret
}

async function relation(w, me, status) {
  const mine = status === 'pending' ? { receiverId: me.accountId } : { OR: [{ senderId: me.accountId }, { receiverId: me.accountId }] }
  const found = await some(w, 'friendship', { ...mine, status })
  if (found) return found.id
  const ids = { senderId: w.pick(others(w, me)).accountId, receiverId: me.accountId }
  const data = { status, acceptedAt: status === 'accepted' ? w.now : null }
  return (await w.db.friendship.upsert({ where: { senderId_receiverId: ids }, create: { ...ids, ...data }, update: data })).id
}

// A full bag and a sure prize leave a decision behind.
async function loot(w, me) {
  if (!w.loot || w.chance(.3)) {
    await w.db.item.createMany({ data: Array.from({ length: 24 }, () => ({
      ownerId: me.id, templateId: w.goods.find(g => g.name === 'Copper Chainmail').id, currentDurability: 40, maxDurability: 60, createdAt: earlier(w),
    })) })
    await change(w, me, { currentZoneId: w.zones[1].id, currentHp: 100, isRecovering: false, activeEncounterSiteId: null }, 10000)
    const fight = await w.call('overflow', Object.keys(w.users).find(key => w.users[key] === me), 'POST /combat/start', {
      zoneId: w.zones[1].id, mobTemplateId: w.mouse.id,
    })
    w.loot = fight?.pendingLootSessionId ?? w.loot
  }
  return w.loot ?? w.missing
}

const things = {
  words: w => w.pick(['Lantern', 'Old oak road', 'Nine lives and more', 'field mouse']),
  zone: w => w.pick(w.zones).id,
  here: place,
  mob: w => w.pick(w.mobs).id,
  mobHere: async (w, me) => {
    const zoneId = await place(w, me)
    return w.pick(w.mobs.filter(m => m.zoneId === zoneId))?.id ?? w.missing
  },
  bossMob: w => w.pick(w.mobs.filter(m => ['Alpha Wolf', 'Ancient Spirit'].includes(m.name))).id,
  family: w => w.pick(w.families).id,
  node: w => w.pick(w.nodes).id,
  recipe: w => w.pick(w.recipes).id,
  shopItem: w => w.pick(w.wares).id,
  good: w => w.pick(w.goods).id,
  goodType: w => w.pick(['weapon', 'armor', 'resource', 'consumable']),
  material: w => w.pick(w.goods.filter(g => g.stackable && g.itemType === 'resource')).id,
  item: async (w, me) => (await some(w, 'item', { ownerId: me.id, inStash: false }) ?? await give(w, me, 'Copper Dagger')).id,
  stashed: async (w, me) => (await some(w, 'item', { ownerId: me.id, inStash: true }) ?? await give(w, me, 'Copper Dagger', { inStash: true })).id,
  potion: async (w, me) => (await some(w, 'item', { ownerId: me.id, inStash: false, template: { itemType: 'consumable' } })
    ?? await give(w, me, 'Minor Health Potion', { quantity: 3 })).id,
  player: (w, me) => w.pick(others(w, me)).id,
  playerNode: async (w, me) => (await some(w, 'playerResourceNode', { playerId: me.id })
    ?? await w.db.playerResourceNode.create({ data: { playerId: me.id, resourceNodeId: w.pick(w.nodes).id, remainingCapacity: 300 } })).id,
  site: async (w, me) => (await some(w, 'encounterSite', { playerId: me.id })
    ?? await w.db.encounterSite.create({ data: { ...w.site, playerId: me.id } })).id,
  log: async (w, me) => (await some(w, 'activityLog', { playerId: me.id, activityType: 'combat' }))?.id ?? w.missing,
  event: async w => (await some(w, 'worldEvent', {}))?.id ?? w.missing,
  boss: async w => (await some(w, 'bossEncounter', {}))?.id ?? w.missing,
  expedition: async (w, me) => (await some(w, 'guildExpedition', { guildId: await band(w, me) })
    ?? await some(w, 'guildExpedition', {}))?.id ?? w.missing,
  guild: async (w, me) => await band(w, me) ?? w.missing,
  guildRequest: async (w, me) => (await some(w, 'guildJoinRequest', { guildId: await band(w, me) }))?.id ?? w.missing,
  project: async (w, me) => (await some(w, 'guildProject', { guildId: await band(w, me) }))?.id ?? w.missing,
  contract: async w => (await some(w, 'guildContract', {}))?.id ?? w.missing,
  friend: (w, me) => relation(w, me, 'accepted'),
  friendRequest: (w, me) => relation(w, me, 'pending'),
  block: async (w, me) => (await some(w, 'playerBlock', { blockerId: me.accountId })
    ?? await w.db.playerBlock.create({ data: { blockerId: me.accountId, blockedId: w.pick(others(w, me)).accountId } })).id,
  mail: async (w, me) => (await some(w, 'friendMail', { OR: [{ senderId: me.accountId }, { recipientId: me.accountId }] })
    ?? await w.db.friendMail.create({ data: {
      senderId: w.pick(others(w, me)).accountId, recipientId: me.accountId, subject: 'Hello', body: 'Are you there?',
    } })).id,
  match: async (w, me) => (await some(w, 'pvpMatch', { OR: [{ attackerId: me.id }, { defenderId: me.id }] }))?.id ?? w.missing,
  scouting: async (w, me) => (await some(w, 'pvpScoutLog', { targetId: me.id }))?.id ?? w.missing,
  quest: async (w, me) => (await some(w, 'playerQuest', { playerId: me.id }))?.id ?? w.missing,
  template: async (w, me) => (await some(w, 'combatTemplate', { playerId: me.id }) ?? await w.db.combatTemplate.create({ data: {
    playerId: me.id, name: 'Steady', slots: { create: [{ sortOrder: 0, actionId: 'light_attack' }] },
  } })).id,
  loot,
  ticket: async w => (await some(w, 'supportTicket', {}))?.publicId ?? 'SUP-NONE',
  season: async w => w.chance(.15) ? 'permanent' : (await some(w, 'season', {}))?.id ?? w.missing,
  badge: w => w.pick(['combat_kills_100', 'combat_kills_500', 'explore_zones_3', 'craft_total_1']),
  channel: async (w, me) => w.pick(['world', 'casino', await place(w, me), await band(w, me) ?? 'world']),
  npc: w => w.pick(['millbrook-quest-board', 'town-guard', 'millbrook-general-store']),
  session: async w => {
    if (w.chance(.1)) return token(w.users.b)
    if (!w.sessions.length || w.chance(.3)) {
      const reply = await w.call('login', null, 'POST /auth/login', { email: w.pick([w.users.b, w.users.d]).email, password })
      if (reply?.refreshToken) w.sessions.push(reply.refreshToken)
    }
    return w.pick(w.sessions) ?? 'none'
  },
  verification: (w, me) => mailed(w, me, 'emailVerificationToken'),
  reset: (w, me) => mailed(w, me, 'passwordResetToken'),
  username: w => w.chance(.4) ? w.pick(['AmberOak', 'BirchLeaf', 'CedarFox']) : 'Walker_' + letters(w, 5),
  password: w => w.chance(.8) ? password : 'Another-Sample-6789',
  code: () => 'lantern',
  relic: () => 'vanguard_head',
  upgrade: w => w.pick(['xp_boost', 'gathering_yield', 'crafting_fortune']),
  projectKey: w => w.pick(['war_room', 'guild_forge']),
  exchange: w => w.pick(['wayfarer_aegis', 'spiritbound_aegis', 'fangstone']),
  talent: w => w.pick(['melee_power_strike', 'melee_cleave', 'melee_rending_slash']),
  category: w => w.pick(['pvp_rating', 'character_level', 'gold', 'melee']),
  bet: () => 'red',
  action: w => w.pick(['light_attack', 'normal_attack', 'defend', 'use_hp_potion', 'power_strike']),
  prefix: w => w.pick(['weak', 'tough']),
  statuses: w => w.pick(['new', 'new,closed', ' new , accepted ']),
  yes: () => 'true',
  ore: w => w.pick(['ore', 'copper_ore', 'Copper Ore']),
  tag: w => letters(w, 3),
}

async function sensible(w, me, field) {
  switch (field.type) {
    case 'int': case 'loose': return w.pick([field.min ?? 1, (field.min ?? 0) + 1, Math.min(field.max ?? 10, 10 * (field.min || 1))])
    case 'number': return w.pick([field.min ?? 1, 1.5, 3])
    case 'digits': return String(w.pick([field.min, field.min, field.min + 1]))
    case 'word': return w.pick(field.words)
    case 'flag': return w.chance(.5)
    case 'date': return hours(w, w.pick([24, 48])).toISOString()
    case 'link': return 'https://example.invalid/' + letters(w, 4)
    case 'email': return w.pick([w.users.b, w.users.c, w.users.d]).email
    case 'list': {
      const values = []
      for (let i = Math.max(field.min, w.between(1, 3)); i > 0; i--) values.push(await sensible(w, me, field.item))
      return field.item.type === 'form' || field.item.type === 'int' ? values : [...new Set(values)]
    }
    case 'record': return { [w.pick(field.keys)]: await sensible(w, me, field.item) }
    case 'form': {
      const value = {}
      for (const [key, part] of Object.entries(field.fields))
        if (!part.optional || w.chance(.4)) value[key] = await sensible(w, me, part)
      return value
    }
    default: return things[field.kind](w, me)
  }
}

// Fields that have to agree with each other or with the state. A strange value beside them then gets past the first checks.
const bets = Object.entries({
  straight: ['0', '17', '36'], split: ['1,2', '14,17'], red: ['red'], black: ['black'], odd: ['odd'], even: ['even'],
  dozen: ['1-12', '25-36'], column: ['col1', 'col2'], corner: ['1,2,4,5', '32,33,35,36'],
})
function agreeSlots(w, slots) {
  for (const [i, slot] of (slots ?? []).entries()) {
    slot.sortOrder = i
    if (!slot.condition || !slot.thenActionId) {
      delete slot.condition
      delete slot.thenActionId
    } else if (slot.condition.type.startsWith('resource')) Object.assign(slot.condition, { resource: 'hp', threshold: 50 })
    else slot.condition.effectName = 'poison'
  }
}

// The original remembers for minutes which guild a player is in. Only a request to join or to leave makes it look again.
const nameOf = (w, me) => Object.keys(w.users).find(key => w.users[key].id === me.id)
async function crown(w, guildId, playerId) {
  await w.db.guildMember.updateMany({ where: { guildId, role: 'leader' }, data: { role: 'officer' } })
  await w.db.guild.update({ where: { id: guildId }, data: { leaderId: playerId } })
  await w.db.guildMember.update({ where: { playerId }, data: { role: 'leader' } })
}

// Every guild keeps a leader: the last member can only close it.
async function quit(w, me) {
  const member = await w.db.guildMember.findUnique({ where: { playerId: me.id } })
  if (!member) return
  const { guildId } = member
  const heir = await w.db.guildMember.findFirst({ where: { guildId, playerId: { not: me.id } }, orderBy: { playerId: 'asc' } })
  await crown(w, guildId, (heir ?? member).playerId)
  await w.call('gone', nameOf(w, me), heir ? `POST /guild/${guildId}/leave` : `DELETE /guild/${guildId}`)
}

async function join(w, me, role, guildId) {
  const now = await w.db.guildMember.findUnique({ where: { playerId: me.id } })
  if (now && guildId && now.guildId !== guildId) await quit(w, me)
  const id = guildId ?? now?.guildId ?? (await some(w, 'guild', {}))?.id ?? (await w.db.guild.create({ data: {
    name: 'Lanterns ' + letters(w, 4), tag: letters(w, 4), leaderId: me.id, level: level(w), treasuryTurns: 50000,
  } })).id
  if (now?.guildId !== id) {
    await w.db.guild.update({ where: { id }, data: { recruitmentMode: 'open', minLevelRequirement: 0 } })
    await w.db.player.update({ where: { id: me.id }, data: { characterLevel: 20, characterXp: levelXp(20) } })
    await w.call('joined', nameOf(w, me), `POST /guild/${id}/join`)
  }
  const others = await w.db.guildMember.findMany({ where: { guildId: id, playerId: { not: me.id } }, orderBy: { playerId: 'asc' } })
  if (role === 'leader' || !others.length) await crown(w, id, me.id)
  else {
    if (!others.some(other => other.role === 'leader')) await crown(w, id, others[0].playerId)
    await w.db.guildMember.update({ where: { playerId: me.id }, data: { role } })
  }
  // New members pay no tax for two days.
  const joinedAt = new Date(earlier(w).getTime() - w.pick([0, 72 * 3600000]))
  await w.db.guildMember.update({ where: { playerId: me.id }, data: { joinedAt, lastActiveAt: w.now } })
  return id
}

async function lead(w, me, { path, body }) {
  if (w.chance(.4)) return
  path.id = await join(w, me, 'leader')
  const other = w.pick(others(w, me))
  if (body.targetId) {
    await join(w, other, w.pick(['member', 'officer']), path.id)
    body.targetId = other.id
  }
  if (path.requestId) {
    await quit(w, other)
    path.requestId = (await w.db.guildJoinRequest.upsert({
      where: { guildId_playerId: { guildId: path.id, playerId: other.id } },
      create: { guildId: path.id, playerId: other.id }, update: { status: 'pending' },
    })).id
  }
  if (path.projectId) {
    const ids = { guildId: path.id, projectKey: w.pick(['war_room', 'guild_forge']) }
    path.projectId = (await w.db.guildProject.upsert({ where: { guildId_projectKey: ids }, create: ids, update: { status: 'active' } })).id
  }
  if (body.templateId) await give(w, me, 'Copper Ore', { quantity: 40 })
}

async function befriend(w, me, friend) {
  const ids = { senderId: me.accountId, receiverId: friend.accountId }
  const data = { status: 'accepted', acceptedAt: w.now }
  return (await w.db.friendship.upsert({ where: { senderId_receiverId: ids }, create: { ...ids, ...data }, update: data })).id
}

async function unlock(w, me, achievementId) {
  const ids = { playerId: me.id, achievementId }
  await w.db.playerAchievement.upsert({ where: { playerId_achievementId: ids }, create: { ...ids, unlockedAt: earlier(w) }, update: { rewardClaimed: false } })
}

const here = async (w, me, { path }) => {
  const site = await w.db.encounterSite.findUnique({ where: { id: path.id } })
  if (site && w.chance(.6)) await change(w, me, { currentZoneId: site.zoneId, currentHp: 100, isRecovering: false }, 10000)
}
async function inside(w, me, { path }) {
  if (w.chance(.4) || !await w.db.guildExpedition.findUnique({ where: { id: path.id } })) return
  await w.db.guildExpedition.update({ where: { id: path.id }, data: { status: 'in_progress' } })
  const ids = { expeditionId: path.id, playerId: me.id }
  const isKnockedOut = w.chance(.3)
  await w.db.guildExpeditionMember.upsert({ where: { expeditionId_playerId: ids }, create: { ...ids, ...expeditionMember(me.id), isKnockedOut }, update: { isKnockedOut } })
}
// The log says why somebody without stamina does something else. Our server once left that out.
const rested = async (w, me, parts) => {
  await change(w, me, { currentStamina: 100, currentMana: 50 })
  await here(w, me, parts)
}
const freshAddress = (w, me, { body }) => {
  if (w.chance(.7)) body.email = letters(w, 8).toLowerCase() + '@example.org'
}
const agree = {
  'POST /casino/roulette/bet': (w, me, { body }) => {
    const [betType, values] = w.pick(bets)
    Object.assign(body, { betType, betValue: w.pick(values), amount: w.pick([10, 50, 500]) })
  },
  'POST /equipment/equip': async (w, me, { body }) => {
    const item = await w.db.item.findUnique({ where: { id: body.itemId }, include: { template: true } })
    body.slot = item?.template.slot ?? body.slot
  },
  'POST /exploration/start': (w, me, { body }) => {
    if (body.trackingFamilyId) delete body.prospectingResourceNodeId
    body.turns = w.pick([100, 110, 250])
  },
  'GET /exploration/estimate': (w, me, { query }) => { query.turns = w.pick(['100', '101', '2500']) },
  'PATCH /player/settings': (w, me, { body }) => {
    for (const [key, step] of [['combatLogSpeedMs', 100], ['explorationSpeedMs', 100], ['defaultExploreTurns', 10], ['quickRestHealPercent', 25]])
      if (body[key]) body[key] = Math.max(1, Math.round(body[key] / step)) * step
  },
  // Weapons and rings can roll the same fraction twice. Our server once stored another last digit then.
  'POST /admin/items/grant': (w, me, { body }) => {
    if (body.rarity && !['common', 'uncommon'].includes(body.rarity))
      body.templateId = w.pick(w.goods.filter(g => g.maxDurability && !['main_hand', 'gloves', 'ring', 'charm'].includes(g.slot))).id
  },
  'POST /admin/seasons': (w, me, { body }) => {
    Object.assign(body, { startsAt: hours(w, 24).toISOString(), endsAt: hours(w, 1000).toISOString() })
  },
  'POST /templates': (w, me, { body }) => agreeSlots(w, body.slots),
  'PATCH /templates/:id': (w, me, { body }) => agreeSlots(w, body.slots),
  'POST /auth/register': freshAddress,
  'POST /auth/change-email': freshAddress,
  'POST /auth/switch-player': (w, me, { body }) => { if (w.chance(.4)) body.playerId = me.id },
  'POST /friends/mail': async (w, me, { body }) => {
    if (w.chance(.2)) return
    const friend = w.pick(others(w, me))
    await befriend(w, me, friend)
    body.recipientId = friend.id
  },
  'POST /guild': async (w, me, { body }) => {
    body.name = 'Lantern ' + letters(w, 5)
    if (w.chance(.7)) await quit(w, me)
    if (w.chance(.7)) await change(w, me, { characterLevel: 20, characterXp: levelXp(20) }, 60000)
  },
  'POST /guild/:id/request': async (w, me, { path }) => {
    const guild = await some(w, 'guild', { leaderId: { not: me.id } })
    if (!guild || w.chance(.4)) return
    path.id = guild.id
    await quit(w, me)
    await w.db.guild.updateMany({ where: { id: guild.id }, data: { recruitmentMode: 'request_to_join', minLevelRequirement: 0 } })
  },
  'GET /chat/history': async (w, me, { query }) => {
    const rooms = { world: 'world', casino: 'casino', zone: await place(w, me), guild: await band(w, me) ?? 'none' }
    query.channelType = w.pick(Object.keys(rooms))
    query.channelId = rooms[query.channelType]
  },
  'POST /achievements/:id/claim': async (w, me, { path }) => { if (w.chance(.7)) await unlock(w, me, path.id) },
  'PUT /achievements/title': async (w, me, { body }) => { if (body.achievementId && w.chance(.7)) await unlock(w, me, body.achievementId) },
  'POST /boss/:id/signup': async (w, me, { path }) => {
    const boss = await w.db.bossEncounter.findUnique({ where: { id: path.id }, include: { event: true } })
    if (boss?.event && w.chance(.6)) await change(w, me, { currentZoneId: boss.event.zoneId, currentHp: 100, isRecovering: false })
  },
  'POST /crafting/craft': async (w, me, { body }) => {
    if (w.chance(.4)) return
    const { materials } = w.recipes.find(recipe => recipe.id === body.recipeId)
    await w.db.item.createMany({ data: materials.map(({ templateId, quantity }) =>
      ({ ownerId: me.id, templateId, quantity: 5 * quantity, createdAt: earlier(w) })) })
  },
  'POST /gathering/mine': async (w, me, { body }) => {
    const zoneId = await place(w, me)
    const node = w.pick(w.nodes.filter(node => node.zoneId === zoneId))
    if (node && w.chance(.6)) body.playerNodeId = (await w.db.playerResourceNode.create({ data: {
      playerId: me.id, resourceNodeId: node.id, remainingCapacity: 300,
    } })).id
  },
  ...Object.fromEntries(['upgrade', 'reroll'].map(kind => ['POST /crafting/forge/' + kind, async (w, me, { body }) => {
    if (w.chance(.4)) return
    for (const key of Object.keys(body)) body[key] = (await give(w, me, 'Copper Chainmail', { rarity: 'rare' })).id
  }])),
  ...Object.fromEntries(['abandon', 'round', 'start-room'].map(action => ['POST /combat/sites/:id/' + action, here])),
  ...Object.fromEntries(['PATCH /expedition/:id/target', 'PATCH /expedition/:id/heal-target', 'POST /expedition/:id/recover'].map(route => [route, inside])),
  'POST /combat/sites/:id/auto-resolve': rested,
  ...Object.fromEntries(routes.filter(({ route }) => /guild\/:id/.test(route) && !/\/(join|request|leave)$/.test(route)).map(({ route }) => [route, lead])),
}

const broken = { 'half-escape': '%zz', 'lone-percent': '%', 'bad-utf8': '%C3%28', 'cut-utf8': '%E0%A4%A' }

// These would only repeat a difference that has a name already.
const beyond = /past-int|wraps|safe|huge/
const named = [
  ({ keys, label }) => /ctionId$/.test(keys?.at(-1)) && /prototype|constructor|method/.test(label),
  ({ keys, label }) => /^(sortOrder|tier)$/.test(keys?.at(-1)) && beyond.test(label),
  ({ route, keys, label }) => /^\w+ \/guild\/:id/.test(route) && !route.startsWith('GET') && keys?.[0] === 'id' && /null-char|only-null/.test(label),
  ({ route, label }) => label === 'lost-player' && /^\w+ \/admin/.test(route) && !route.startsWith('GET'),
  ({ keys, label }) => /huge|wraps-long/.test(label) && keys?.[0] === 'page',
  ({ route, keys, label }) => /^GET \/(boss|expedition)\/history/.test(route) && keys?.[0] === 'page' && beyond.test(label),
  ({ keys, label }) => keys?.[0] === 'num' && beyond.test(label),
  ({ keys, label }) => keys?.[0] === 'seasonId' && /null/.test(label) && label !== 'null',
  ({ route, label }) => route === 'GET /pvp/history/:matchId' && label in broken,
  ({ route, label }) => /search|item-templates|^POST \/guild$/.test(route) && /^(percent|underscores|backslash)$/.test(label),
  ({ route, label }) => route === 'POST /admin/player/xp' && (label === 'int-end' || beyond.test(label)),
  ({ route, label, keys }) => route === 'POST /admin/player/attributes' && keys && (/int-end|exponent/.test(label) || beyond.test(label)),
]

// Wrong values. Each entry is [label, good value => wrong value].
const always = value => () => value
const raw = token => always('«' + token + '»')
const long = n => 'Lantern and oak '.repeat(n / 16 + 1).slice(0, n)
const plain = Object.entries({ missing: undefined, null: null, list: [], object: {}, yes: true, no: false, empty: '', blank: ' ' })
  .map(([label, value]) => [label, () => structuredClone(value)])
const ends = ({ min, max }, make = n => n) => [
  ...(min === undefined ? [] : [['least', always(make(min))], ['below-least', always(make(min - 1))]]),
  ...(max === undefined ? [] : [['most', always(make(max))], ['above-most', always(make(max + 1))]]),
]
const numbers = field => [
  ...plain, ...ends(field), ['zero', always(0)], ['minus', always(-1)], ['minus-zero', raw('-0')],
  ['fraction', always((field.min ?? 1) + 0.5)], ['point-zero', raw((field.min || 1) + '.0')], ['exponent', raw('1E+2')], ['vanishing', raw('1e-400')],
  ['as-text', String], ['in-list', good => [good]],
  ['int-end', always(2147483647)], ['past-int', always(2147483648)], ['below-int', always(-2147483649)], ['wraps-int', always(4294967297)],
  ['safe-end', always(Number.MAX_SAFE_INTEGER)], ['unsafe', raw('9007199254740993')], ['wraps-long', raw('18446744073709551617')],
  ['huge', always(1e21)], ['infinite', raw('1e400')], ['minus-infinite', raw('-1e400')],
]
const numerals = field => [
  ...ends(field, String), ['missing', always(undefined)],
  ...Object.entries({
    empty: '', blank: ' ', zero: '0', minus: '-1', fraction: '1.5', 'point-zero': '1.0', exponent: '1e2', hex: '0x2', binary: '0b10', octal: '0o7',
    plus: '+2', padded: ' 2 ', lines: '\t2\r\n', 'wide-space': '\u00a02\u3000', unit: '2px', comma: '1,5', underscore: '1_0', arabic: '٢', 'full-width': '２',
    word: 'Infinity', nan: 'NaN', null: 'null', true: 'true', zeros: '0002', 'no-lead': '.5', 'no-tail': '2.', 'minus-zero': '-0', separator: '1n',
    'int-end': '2147483647', 'past-int': '2147483648', 'wraps-int': '4294967297', unsafe: '9007199254740993', huge: '1e21', infinite: '1e400', 'null-char': '2\u0000',
  }).map(([label, value]) => [label, always(value)]),
]
const texts = field => [
  ...plain, ...ends({ min: field.min || undefined, max: field.max }, long), ['number', always(7)], ['in-list', good => [good]],
  ['null-char', good => good + '\u0000'], ['only-null', always('\u0000')], ['lines', good => good + '\r\nnext'], ['line-end', good => good + '\n'],
  ['padded', good => ' \t' + good + '\u00a0\ufeff'], ['hidden', good => good + '\u200b'], ['separator', good => good + '\u2028'],
  ['large-letters', good => String(good).toUpperCase()], ['small-letters', good => String(good).toLowerCase()],
  ['accents', always('Ünï çødé ß')], ['decomposed', always('e\u0301te\u0301')], ['kanji', always('漢字かな交じり文')], ['right-to-left', always('مرحبا بالعالم')], ['face', always('🦊🌲🔥')],
  ['markup', always('<b>"x" & \'y\'</b>')], ['quote', always("x'; DROP TABLE players; --")], ['percent', always('%')], ['underscores', always('___')], ['backslash', always('a\\b\\')],
  ['prototype', always('__proto__')], ['constructor', always('constructor')], ['method', always('toString')],
  ['long', always(long(5000))], ['very-long', always(long(60000))],
  ...(field.max ? [['faces-fit', always('🦊'.repeat(field.max / 2))], ['faces-over', always('🦊'.repeat(field.max / 2) + 'x')], ['wide-fit', always('漢'.repeat(field.max))],
    ['padded-over', always(' ' + long(field.max))]] : []),
]
const ids = [
  ...plain, ['number', always(7)], ['in-list', good => [good]], ['large-letters', good => String(good).toUpperCase()], ['absent', always('ffffffff-ffff-4fff-8fff-ffffffffffff')],
  ['nil', always('00000000-0000-0000-0000-000000000000')], ['other-version', always('49b2bb4e-0000-0000-0000-00000000ffff')], ['no-hyphens', good => String(good).replaceAll('-', '')],
  ['braces', good => `{${good}}`], ['prefix', good => 'urn:uuid:' + good], ['line-end', good => good + '\n'], ['padded', good => ' ' + good], ['cut', good => String(good).slice(0, -1)],
  ['more', good => good + '0'], ['null-char', good => good + '\u0000'], ['letter', good => String(good).replace(/^./, 'g')], ['word', always('undefined')],
]
const words = field => [
  ...plain, ...field.words.map(value => ['is-' + value, always(value)]), ['number', always(0)], ['in-list', good => [good]], ['large-letters', good => String(good).toUpperCase()],
  ['padded', good => good + ' '], ['unknown', always('nonsense')], ['null-char', good => good + '\u0000'], ['quote', always(`it's "odd" \\ \n`)], ['kanji', always('漢字🦊')], ['prototype', always('__proto__')],
  ['method', always('toString')], ['long', always(long(5000))],
]
const flags = [...plain, ['text', always('true')], ['one', always(1)], ['zero', always(0)]]
const dates = [
  ...plain, ['number', always(1781697600000)],
  ...['2026-07-01', '2026-07-01T12:00:00', '2026-07-01T12:00Z', '2026-07-01T12:00:00.5Z', '2026-07-01T12:00:00.123456789Z', '2026-07-01T12:00:00+02:00', '2026-07-01T12:00:00z',
    '2026-07-01 12:00:00Z', '2026-02-30T12:00:00Z', '2027-02-29T00:00:00Z', '2026-13-01T00:00:00Z', '2026-07-01T24:00:00Z', '2026-07-01T23:59:60Z', '9999-12-31T23:59:59.999Z', '+010000-01-01T00:00:00Z',
    ' 2026-07-01T12:00:00Z', '2026-07-01T12:00:00Z\n', '1980-01-01T00:00:00Z'].map((value, i) => ['form-' + i, always(value)]),
]
const links = [
  ...plain, ['number', always(7)], ['long', always('https://example.invalid/' + long(476).replaceAll(' ', '-'))], ['over', always('https://example.invalid/' + long(477).replaceAll(' ', '-'))],
  ...['http:x', 'http://', 'https:///x', '//example.invalid/x', 'javascript:alert(1)', 'mailto:a@example.invalid', 'data:,x', 'ftp://example.invalid/', 'HTTPS://EXAMPLE.INVALID/X', 'https://exa mple.invalid/',
    'https://example.invalid/a b', ' https://example.invalid/ ', 'https://example.invalid:99999/', 'https://user:word@example.invalid/', 'https://[::1]/', 'https://[::g]/', 'https://münchen.invalid/', 'https://example.invalid/漢字',
    'https://example.invalid/%zz', 'https://a..b/', 'https://256.256.256.256/', 'https://example.invalid/\u0000', 'about:blank', 'x:', 'C:\\x', 'example.invalid'].map((value, i) => ['form-' + i, always(value)]),
]
const emails = [
  ...plain, ['number', always(7)], ['large-letters', good => String(good).toUpperCase()], ['padded', good => ' ' + good], ['line-end', good => good + '\n'], ['null-char', good => good + '\u0000'],
  ['long', always('a'.repeat(243) + '@example.org')], ['over', always('a'.repeat(244) + '@example.org')], ['very-long', always('a'.repeat(5000) + '@example.org')],
  ...['a@b', 'a@b.c', 'a@b.co', 'a b@example.org', 'a..b@example.org', '.a@example.org', 'a.@example.org', 'a@-b.org', 'a@b-.org', 'a@b..org', 'a+b@example.org', "o'k@example.org", 'a_@example.org', '-a@example.org', 'a-@example.org',
    'ü@example.org', 'a@ü.org', '"a b"@example.org', 'a@[127.0.0.1]', 'a@127.0.0.1', 'a@b.1de', 'a@b@c.org', '@example.org', 'a@', 'a@example.org.', 'a@exa_mple.org'].map((value, i) => ['form-' + i, always(value)]),
]
const lists = field => [
  ...plain.filter(([label]) => label !== 'list'), ['text', always('x')], ['none', always([])], ['twice', good => [...good, ...good]], ['with-null', good => [...good, null]], ['with-list', good => [[], ...good]],
  ['mixed', good => ['x', ...good, 7]], ['numbered', good => ({ 0: good[0], length: 1 })],
  ['most', good => Array.from({ length: field.max }, (_, i) => good[i % good.length])], ['above-most', good => Array.from({ length: field.max + 1 }, (_, i) => good[i % good.length])],
]
const records = field => [
  ...plain, ['unknown-key', always({ surplus: 1 })], ['prototype', always(JSON.parse('{"__proto__":1}'))], ['all', always(Object.fromEntries(field.keys.map(key => [key, 3])))],
  ['empty-key', always({ '': 1 })], ['list-value', always({ [field.keys[0]]: [1] })],
]

function wrong(field) {
  switch (field.type) {
    case 'int': case 'number': return numbers(field)
    case 'digits': return numerals(field)
    case 'loose': return [...numbers(field), ...numerals(field).map(([label, value]) => ['text-' + label, value])]
    case 'id': return ids
    case 'word': return words(field)
    case 'flag': return flags
    case 'date': return dates
    case 'link': return links
    case 'email': return emails
    case 'list': return lists(field)
    case 'record': return records(field)
    case 'form': return plain
    default: return texts(field)
  }
}

function* leaves(fields, before = []) {
  for (const [key, field] of Object.entries(fields ?? {})) {
    const keys = [...before, key]
    yield [keys, field]
    if (field.type === 'form') yield* leaves(field.fields, keys)
    if (field.type === 'list') yield* leaves({ 0: field.item }, keys)
    if (field.type === 'record') yield* leaves({ [field.keys[0]]: field.item }, keys)
  }
}

const size = text => Buffer.byteLength(text)
const bodies = Object.entries({
  bare: undefined, 'no-characters': () => '', 'only-spaces': () => ' \n ', 'open-brace': () => '{', 'top-list': () => '[]', 'list-of-one': good => `[${good}]`,
  'top-null': () => 'null', 'top-true': () => 'true', 'top-number': () => '7', 'top-text': () => '"text"', comma: good => good.replace(/}$/, ',}'), tail: good => good + ' x', two: good => good + good,
  mark: good => '\ufeff' + good, spaced: good => '\r\n\t ' + good + ' \n', 'single-quotes': () => "{'a':1}", comment: good => '/**/' + good, 'not-a-number': () => '{"turns":NaN}', 'bare-line': () => '{"name":"a\nb"}',
  prototype: good => good === '{}' ? '{"__proto__":{"amount":5}}' : '{"__proto__":{"amount":5},' + good.slice(1),
  surplus: good => JSON.stringify({ surplus: [1], playerId: 'x', role: 'admin', ...JSON.parse(good) }),
  first: good => good === '{}' ? '{"turns":1,"turns":2}' : good.slice(0, -1) + ',' + good.slice(1).replace(/:.*$/s, ':null}'),
  deep: () => '{"a":' + '['.repeat(31) + ']'.repeat(31) + '}', limit: good => good + ' '.repeat(102400 - size(good)), 'past-limit': good => good + ' '.repeat(102401 - size(good)),
})
const types = ['text/plain', 'application/x-www-form-urlencoded', 'APPLICATION/JSON; Charset="UTF-8"', 'application/json;charset=latin1', 'application/problem+json', 'text/json', 'multipart/form-data; boundary=x', 'json']
const searches = Object.entries({
  twice: (good, key) => `${key}=2&${key}=3`, 'half-escape': (good, key) => key + '=%zz', 'lone-percent': (good, key) => `${key}=%&${good}`, 'null-char': (good, key) => key + '=%00', plus: (good, key) => key + '=+2',
  semicolon: (good, key) => key + '=1;x=2', gaps: good => `&&${good}&&`, 'no-value': (good, key) => key, 'no-name': good => '=2&' + good, 'escaped-name': (good, key) => `%${key.charCodeAt(0).toString(16)}${key.slice(1)}=2`,
  prototype: good => '__proto__=1&constructor=2&hasOwnProperty=3&' + good, many: good => 'x=1&'.repeat(1000) + good, long: good => `x=${'y'.repeat(6000)}&${good}`, question: good => '?' + good,
  'other-case': (good, key) => `${key.toUpperCase()}=0&${good}`, surplus: good => 'surplus=1&' + good, 'bad-utf8': (good, key) => key + '=%C3%28',
})
const sessions = { nobody: null, broken: 'invalid', old: 'expired', 'no-season': 'unavailable', deleted: 'gone', 'lost-player': 'retired', stranger: 'c' }
const segments = { slash: '%2F', dots: '%2e%2e%2f', twice: '%2525', semicolon: ';x=1', plus: 'a+b' }
const bearers = {
  'small-bearer': t => 'bearer ' + t, 'two-spaces': t => 'Bearer  ' + t, basic: () => 'Basic YTpi', 'only-bearer': () => 'Bearer', cut: t => 'Bearer ' + t.slice(0, -2), quoted: t => `Bearer "${t}"`,
  twice: t => `Bearer ${t}, Bearer ${t}`, unsigned: t => 'Bearer ' + Buffer.from('{"alg":"none","typ":"JWT"}').toString('base64url') + '.' + t.split('.')[1] + '.',
}

const heads = {
  'denied-origin': { origin: 'https://other.example.invalid' }, 'known-origin': { origin: 'http://localhost:3002' }, 'null-origin': { origin: 'null' },
  'any-tag': { 'if-none-match': '*' }, 'other-tag': { 'if-none-match': 'W/"1-x"' }, 'fresh-tag': { 'if-none-match': '*', 'cache-control': 'no-cache' },
  'as-delete': { 'x-http-method-override': 'DELETE' }, 'as-page': { accept: 'text/html' },
}

// One reader checks all fields of a kind, so its plainest mistakes, like the ways to send a session, need fewer routes.
const shuffle = dice(246)
const deck = []
for (const r of routes) {
  const add = (share, card) => {
    if (shuffle.chance(share)) deck.push({ r, ...card, named: named.some(test => test({ route: r.route, ...card })) })
  }
  for (const part of ['path', 'query', 'body'])
    for (const [keys, field] of leaves(r[part]))
      for (const [label, change] of wrong(field))
        if (part === 'body' || label !== 'very-long') add(plain.some(([name]) => name === label) ? .35 : 1, { part, keys, field, label, change })
  if (r.method !== 'GET') {
    for (const [label, write] of bodies) add(r.body ? .4 : .15, { write, label })
    for (const [i, type] of types.entries()) add(r.body ? .4 : .1, { write: good => good, type, label: 'type-' + i })
  }
  for (const [label, search] of searches) add(r.query ? 1 : .08, { search, label })
  // The original checks the session before it decodes the path, so `d`, who may do everything, sends what has no meaning.
  for (const key of Object.keys(r.path ?? {})) {
    for (const [label, value] of Object.entries(broken)) add(.8, { part: 'path', keys: [key], label, change: raw(value), who: 'd' })
    for (const [label, value] of Object.entries(segments)) {
      add(.8, { part: 'path', keys: [key], label, change: raw(value) })
      add(.2, { part: 'path', keys: [key], label, change: raw(value), who: null })
    }
  }
  for (const [label, who] of Object.entries(sessions)) add({ nobody: .4, broken: .1, old: .1, 'no-season': .5, stranger: .2 }[label] ?? .9, { who, label })
  for (const [label, bearer] of Object.entries(bearers)) add(.1, { bearer, label })
  for (const [label, head] of Object.entries(heads)) add(.1, { head, label })
}
for (let i = deck.length - 1; i > 0; i--) {
  const j = shuffle.below(i + 1)
  ;[deck[i], deck[j]] = [deck[j], deck[i]]
}

// What the first look at a field refuses is compared without a game already. So first comes what gets past it.
const whole = /^(most|int-end|past-int|wraps-int|safe-end|huge|exponent|point-zero)$/
const strange = /^(prototype|constructor|method|null-char|only-null|quote|percent|backslash|kanji|face|wide-fit|faces-fit|most|long|lines|padded|large-letters|small-letters|separator)$/
const deep = ({ field, label }) => !field ? /^(prototype|surplus|first|limit|many|other-case|half-escape|no-season|deleted|lost-player|stranger|known-origin|denied-origin|any-tag)$/.test(label)
  : field.type === 'text' ? strange.test(label) || label in segments : field.type === 'id' ? /^(absent|nil|other-version|large-letters)$/.test(label) || label in segments
  : /^(int|loose|digits|number)$/.test(field.type) ? whole.test(label) : ['list', 'record'].includes(field.type)
deck.sort((a, b) => deep(b) - deep(a))

const open = /^\w+ \/(health|seasons\/|leaderboard\/|auth\/(register|login|refresh|logout|verify-email|forgot-password|reset-password))/
const staff = /^\w+ \/admin\/|^(GET|PATCH) \/support\//
const sender = (w, { route }) => open.test(route) ? w.pick([null, null, null, 'a']) : staff.test(route) ? w.pick(['d', 'd', 'd', 'd', 'a'])
  : w.pick(['a', 'a', 'a', 'a', 'b', 'c', 'd'])

async function request(w, r, who, sure) {
  const me = w.users[who] ?? w.users.c
  const parts = {}
  for (const part of ['path', 'query', 'body']) {
    parts[part] = {}
    for (const [key, field] of Object.entries(r[part] ?? {}))
      if (!field.optional || sure?.has(key) || w.chance(.4)) parts[part][key] = await sensible(w, me, field)
  }
  await agree[r.route]?.(w, me, parts)
  return parts
}

async function spoil(w, me, parts, { part, keys, field, change }) {
  let target = parts[part]
  for (const [i, key] of keys.slice(0, -1).entries()) target = target[key] ??= keys[i + 1] === '0' ? [] : {}
  const key = keys.at(-1)
  const value = change(target[key] ?? await sensible(w, me, field))
  if (value === undefined && !Array.isArray(target)) delete target[key]
  else if (key === '__proto__') Object.defineProperty(target, key, { value, enumerable: true })
  else target[key] = value
}

// «1e400» stands for a number or a piece of an address that has to go out just like this.
const encode = body => JSON.stringify(body).replace(/"«([^»"]*)»"/g, '$1')
const segment = value => /^«.*»$/.test(value) ? value.slice(1, -1) : encodeURIComponent(value)

// Only text fits into a path or a query. An empty path segment would name another route.
function fits({ path, query }) {
  return Object.values(path).every(value => typeof value === 'string' && !['', '.', '..'].includes(value))
    && Object.values(query).every(value => typeof value === 'string')
}

// The clock of the recording stands still, so what is listed by its time gets different ones before somebody asks for the list.
const alike = (rows, key) => rows.filter((row, i) => rows.findIndex(other => +other[key] === +row[key]) !== i)
async function spread(w, me) {
  const same = alike(await w.db.item.findMany({ where: { ownerId: me.id }, orderBy: { id: 'asc' } }), 'createdAt')
  if (same.length) await w.db.player.update({ where: { id: me.id }, data: { items: {
    update: same.map(({ id }) => ({ where: { id }, data: { createdAt: earlier(w) } })),
  } } })
}

// The stash is listed as the table has it.
async function single(w, me) {
  const [first, ...rest] = await w.db.item.findMany({ where: { ownerId: me.id, inStash: true }, orderBy: { id: 'asc' } })
  if (rest.length) await w.db.item.deleteMany({ where: { ownerId: me.id, inStash: true, id: { not: first.id } } })
}

async function spreadEvents(w) {
  const events = await w.db.worldEvent.findMany({ where: { status: 'active' }, orderBy: [{ startedAt: 'asc' }, { id: 'asc' }] })
  for (const { id } of alike(events, 'startedAt')) await w.db.worldEvent.update({ where: { id }, data: { startedAt: earlier(w) } })
}

// A raid lists its members by their time, its fights list them as the table does.
async function spreadMembers(w) {
  const members = await w.db.guildExpeditionMember.findMany({ orderBy: [{ expeditionId: 'asc' }, { signedUpAt: 'asc' }, { playerId: 'asc' }] })
  const raids = new Set(alike(members, 'signedUpAt').map(member => member.expeditionId))
  for (const [i, { id, expeditionId }] of members.entries())
    if (raids.has(expeditionId)) await w.db.guildExpeditionMember.update({ where: { id }, data: { signedUpAt: new Date(+w.now - (members.length - i) * 1000) } })
}

async function send(w, r, name, who, parts, { write, type, search, bearer, head } = {}) {
  // The bestiary lists the mobs of all worlds by the IDs of their zones, and a new world has random ones.
  if (!fits(parts) || w.worlds && r.route === 'GET /bestiary') return
  w.worlds ||= /\/bootstrap$/.test(r.route)
  if (/^GET \/(inventory|game\/bootstrap|vex\/exchanges)$/.test(r.route) && w.users[who]) await spread(w, w.users[who])
  if (r.route === 'GET /inventory/stash' && w.users[who]) await single(w, w.users[who])
  if (/combat|event|zone|boss|gathering|exploration|bootstrap/.test(r.route)) await spreadEvents(w)
  if (/expedition/.test(r.route)) await spreadMembers(w)
  const path = r.route.replace(/:(\w+)/g, (_, key) => segment(parts.path[key]))
  const plainQuery = Object.entries(parts.query).map(([key, value]) => key + '=' + encodeURIComponent(value)).join('&')
  const query = search ? search(plainQuery, Object.keys(r.query ?? { page: 1 })[0]) : plainQuery
  // Our server keeps this report for ten minutes, also beyond the end of a suite.
  if (who === 'd' && r.route === 'GET /admin/analytics/balance' && !/\bperiod=(?!(1h|24h|7d|30d)\b)/.test(query)) who = 'a'
  const options = { headers: { ...head } }
  let body
  if (r.method !== 'GET' && (r.body || write || type)) {
    const good = encode(parts.body)
    const text = write ? write(good) : good
    body = parts.body
    // The replay puts its own sessions in place of recorded ones only where they are a whole value.
    if (text !== JSON.stringify(body)) options.raw = w.sessions.reduce((t, session) => t.replaceAll(session, token(w.users.b)), text)
  }
  if (type) options.headers['content-type'] = type
  if (bearer) options.headers.authorization = bearer(token(w.users[who ?? 'a']))
  return w.call(name, bearer ? null : who, path + (query ? '?' + query : ''), body, options)
}

const states = {
  ready: async (w, me) => {
    await w.db.guildExpeditionMember.deleteMany({ where: { playerId: me.id } })
    await change(w, me, {
      currentZoneId: me.homeTownId, characterLevel: 20, characterXp: levelXp(20), gold: 20000, tutorialStep: -1, attributePoints: 5,
      currentHp: 100, isRecovering: false, recoveryCost: null, currentStamina: 100, currentMana: 50, activeEncounterSiteId: null,
    }, 10000)
  },
  wild: (w, me) => change(w, me, { currentZoneId: w.zones[1].id }),
  far: (w, me) => change(w, me, { currentZoneId: w.pick(w.zones).id }),
  nowhere: (w, me) => change(w, me, { currentZoneId: null }),
  poor: (w, me) => change(w, me, { gold: 0 }, 0),
  tired: (w, me) => change(w, me, {}, w.pick([1, 99, 100, 249, 499])),
  // With a full bag too, the original answers with the check that is done first.
  out: async (w, me) => {
    await states.light(w, me)
    await change(w, me, { currentHp: 0, isRecovering: true, recoveryCost: starterMaxHp })
  },
  dying: (w, me) => change(w, me, { currentHp: w.pick([0, 1]) }),
  spent: (w, me) => change(w, me, { currentStamina: 0, currentMana: 0 }),
  beginner: (w, me) => change(w, me, { characterLevel: 1, characterXp: 0n, tutorialStep: w.below(14), attributePoints: 0 }),
  searching: async (w, me) => change(w, me, { activeEncounterSiteId: await things.site(w, me) }),
  guildless: quit,
  member: (w, me) => join(w, me, 'member'),
  officer: (w, me) => join(w, me, 'officer'),
  leader: (w, me) => join(w, me, 'leader'),
  loaded: async (w, me) => {
    await change(w, me, { currentHp: 100, isRecovering: false, recoveryCost: null })
    await w.db.item.createMany({ data: Array.from({ length: 30 }, () => ({
      ownerId: me.id, templateId: w.goods.find(g => g.name === 'Copper Chainmail').id, currentDurability: 40, maxDurability: 60, createdAt: earlier(w),
    })) })
  },
  light: (w, me) => w.db.item.deleteMany({ where: { ownerId: me.id, inStash: false, equipment: { none: {} } } }),
  unverified: (w, me) => w.db.account.update({ where: { id: me.accountId }, data: { emailVerified: false } }),
  premium: (w, me) => w.db.account.update({ where: { id: me.accountId }, data: { emailVerified: true, isPremium: true, premiumExpiresAt: hours(w, 24) } }),
}

function change(w, me, data, currentTurns) {
  const now = { lastHpRegenAt: w.now, lastStaminaRegenAt: w.now, lastManaRegenAt: w.now }
  return w.db.player.update({ where: { id: me.id }, data: {
    ...now, ...data, ...(currentTurns === undefined ? {} : { turnBank: { update: { currentTurns, lastRegenAt: w.now } } }),
  } })
}

async function mood(w, who) {
  if (w.users[who] && w.chance(.3)) await states[w.chance(.35) ? 'ready' : w.pick(Object.keys(states))](w, w.users[who])
}

async function setup(w) {
  const { db, users } = w
  const { a, b, c, d } = users
  // A client follows its player from room to room. Here nobody does, so nobody listens to a zone or a guild.
  for (const key of ['a', 'b', 'c', 'd']) {
    await db.player.update({ where: { id: users[key].id }, data: { currentZoneId: null } })
    await w.emit('outside', key, 'chat:refresh-rooms')
    await db.player.update({ where: { id: users[key].id }, data: { currentZoneId: users[key].currentZoneId } })
  }
  const where = { seasonId: null }
  const orderBy = { id: 'asc' }
  w.zones = await db.zone.findMany({ where, orderBy })
  // The enemies of the raids have a zone too, but no family and no weight there.
  w.mobs = await db.mobTemplate.findMany({ where: { ...where, isExpeditionMob: false }, orderBy })
  w.goods = await db.itemTemplate.findMany({ where, orderBy })
  w.recipes = await db.craftingRecipe.findMany({ where, orderBy })
  w.families = await db.mobFamily.findMany({ orderBy })
  w.nodes = await db.resourceNode.findMany({ orderBy })
  w.wares = await db.shopItem.findMany({ orderBy })
  const { id, playerId, ...site } = await db.encounterSite.findFirstOrThrow({ where: { playerId: a.id } })
  w.site = site
  w.sessions = []
  w.mouse = w.mobs.find(m => m.name === 'Field Mouse' && m.zoneId === w.zones[1].id)
  await db.dropTable.create({ data: {
    mobTemplateId: w.mouse.id, itemTemplateId: w.goods.find(g => g.name === 'Copper Chainmail').id, dropChance: 1,
  } })
  // Fresh boards of the original give every quest the same time. That difference is named, so all start with a board.
  const targets = { kill_mobs: 3, travel_zones: 2, explore_turns: 350, weekly_explore: 1800 }
  for (const user of [a, b, c, d]) {
    await db.playerQuestState.upsert({ where: { playerId: user.id }, create: { playerId: user.id }, update: {} })
    await db.playerQuest.createMany({ data: Object.entries(targets).map(([questKey, targetValue], i) => ({
      playerId: user.id, questKey, targetValue, currentValue: i ? 0 : targetValue, status: i ? 'active' : 'completed', completedAt: i ? null : w.now,
      cadence: i === 3 ? 'weekly' : 'daily', rewardAmount: 5, assignedAt: hours(w, -1 - i), expiresAt: hours(w, i === 3 ? 108 : 12),
    })) })
    for (const [name, data] of [['Copper Dagger', {}], ['Wooden Sword', { currentDurability: 20 }], ['Copper Chainmail', { rarity: 'rare', inStash: true }],
      ['Minor Health Potion', { quantity: 4 }], ['Copper Ore', { quantity: 60 }], ['Copper Ore', { quantity: 9, inStash: true }]]) await give(w, user, name, data)
  }
  const found = (leader, name, tag, data) => db.guild.create({ data: {
    name, tag, leaderId: leader.id, level: level(w), treasuryTurns: 50000, ...data, members: { create: { playerId: leader.id, role: 'leader', joinedAt: earlier(w) } },
  } })
  const lanterns = await found(a, 'Lanterns', 'LAN', { recruitmentMode: 'open' })
  const birches = await found(b, 'Birches', 'BIR', { recruitmentMode: 'request_to_join' })
  await db.guildProject.create({ data: { guildId: lanterns.id, projectKey: 'war_room' } })
  await db.guildJoinRequest.create({ data: { guildId: lanterns.id, playerId: c.id } })
  for (const [guildId, launchedBy, status] of [[birches.id, b.id, 'in_progress'], [lanterns.id, a.id, 'recruiting']])
    await db.guildExpedition.create({ data: { guildId, launchedBy, status, ...await tierOneRooms(db), members: { create: expeditionMember(launchedBy) } } })
  await db.season.create({ data: { name: 'Later', startsAt: hours(w, 24), endsAt: hours(w, 2000) } })
  // Three of the sixty events draw a family from a list without an order.
  const templateIndex = w.below(57)
  await w.call('event', 'd', 'POST /admin/events/spawn', { templateIndex: templateIndex < 12 ? templateIndex : templateIndex + 3, zoneId: w.pick(w.zones).id })
  await w.call('boss', 'd', 'POST /admin/boss/spawn', { mobTemplateId: things.bossMob(w), zoneId: w.zones[1].id })
  await w.call('contracts', 'a', `GET /guild/${lanterns.id}/contracts`)
  await spreadEvents(w)
  await w.call('fight', 'a', 'POST /combat/start', { zoneId: a.currentZoneId })
  await w.call('duel', 'a', 'POST /pvp/challenge', { targetId: c.id })
  await w.call('ticket', 'a', 'POST /support/tickets', {
    privacy: 'private', category: 'bug', area: 'other', title: 'Dark lantern', description: 'It gives no light at night.',
  })
}

// The original keeps its rankings for a while and the clock stands still, so they are left out.
const ranking = ({ route }) => /^GET \/leaderboard\/(?!categories)/.test(route)
const all = deck.filter(({ r }) => !ranking(r))
const free = routes.filter(r => !ranking(r))

// Forty seeds share the deck.
export function odd(seed) {
  const hand = all.filter((_, i) => i % 40 === (seed - 1) % 40)
  let next = 0
  return walk({ seed, steps: 400, setup, moves: [
    [10, async w => {
      let card
      do card = hand[next++ % hand.length]
      while (card.named)
      // A body is read before anybody asks for the session.
      const who = 'who' in card ? card.who : card.write && w.chance(.2) ? w.pick([null, 'invalid']) : sender(w, card.r)
      await mood(w, who)
      const parts = await request(w, card.r, who, new Set(card.keys?.slice(0, 1)))
      if (card.keys) await spoil(w, w.users[who] ?? w.users.c, parts, card)
      await send(w, card.r, [...card.keys ?? [], card.label].join('-'), who, parts, card)
    }],
    // Several wrong fields: their order decides the text of the answer.
    [2, async w => {
      const card = w.pick(all)
      if (!card.keys || 'who' in card || card.named) return
      const cards = new Map([[card.keys[0], card]])
      for (let i = 0; i < 400 && cards.size < 4; i++) {
        const more = w.pick(all)
        if (more.r === card.r && more.keys && !('who' in more) && !more.named && !cards.has(more.keys[0])) cards.set(more.keys[0], more)
      }
      const who = sender(w, card.r)
      await mood(w, who)
      const parts = await request(w, card.r, who, new Set(cards.keys()))
      for (const each of cards.values()) await spoil(w, w.users[who] ?? w.users.c, parts, each)
      await send(w, card.r, 'several', who, parts)
    }],
    [3, async w => {
      const r = w.pick(free)
      const who = sender(w, r)
      await mood(w, who)
      await send(w, r, 'sensible', who, await request(w, r, who))
    }],
  ] })
}
