// Four players trade: crafting, forge, gear, stash, shops and mines.
import { walk } from '../walk.mjs'

const supplies = ['Copper Ore', 'Oak Log', 'Forest Sage', 'Oak Plank', 'Copper Ingot',
  'Minor Health Potion', 'Minor Stamina Potion', 'Alpha Wolf Fang', 'Spirit Essence']
const weapons = ['Wooden Sword', 'Copper Dagger', 'Oak Staff']
const gear = [...weapons, 'Copper Helm', 'Copper Chainmail', 'Cloth Satchel', 'Wolfsbane Blade', 'Spirit Staff']
const products = ['Copper Ingot', 'Oak Plank', 'Minor Health Potion', 'Minor Stamina Potion', ...weapons, 'Copper Helm']
const byId = { id: 'asc' }
const actor = w => w.pick(['a', 'a', 'b', 'b', 'c', 'd'])
const odd = w => w.pick([-1, 0, 1.5, 99999, 'two', null])
const guest = (w, who) => w.chance(.15) ? w.pick([null, 'expired']) : who

function stock(w, who, name, extra = {}) {
  const t = w.templates.get(name)
  const durability = t.maxDurability
  return {
    ownerId: w.users[who].id, templateId: t.id, createdAt: new Date(w.acquired++),
    ...(t.stackable ? { quantity: w.between(2, 21) } : {
      maxDurability: durability, currentDurability: w.between(0, durability),
    }),
    ...extra,
  }
}

async function bag(w, who) {
  return w.db.item.findMany({
    where: { ownerId: w.users[who].id }, include: { template: true, equipment: true },
    orderBy: [{ createdAt: 'asc' }, byId],
  })
}

async function overflow(w) {
  const { db, users: { c }, call } = w
  const zoneId = c.currentZoneId
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  w.mouse = mouse.id
  const itemTemplateId = w.templates.get(w.pick(weapons)).id
  await db.dropTable.create({ data: { mobTemplateId: mouse.id, itemTemplateId, dropChance: 1 } })
  const result = await call('fight', 'c', 'POST /combat/start', { zoneId, mobTemplateId: mouse.id })
  const sessionId = result.pendingLootSessionId
  if (!sessionId) throw Error('Expected a drop outside the full bag')
  await call('overflow', 'c', 'GET /inventory/loot/' + sessionId)
  const space = w.between(0, 2)
  const pieces = (await bag(w, 'c')).filter(i => !i.equipment.length)
  for (let i = 0; i < space; i++)
    await call('make-room', 'c', 'DELETE /inventory/' + pieces.splice(w.below(pieces.length), 1)[0].id)
  const selectedIndices = w.pick([[0], [0, 0], [99, 0]])
  await call('claim', 'c', 'POST /inventory/loot/claim', { sessionId, selectedIndices })
  w.spent = sessionId
}

async function setup(w) {
  const { db, users, now } = w
  w.acquired = now.getTime() - 60000
  w.forest = users.a.currentZoneId
  w.town = users.a.homeTownId
  const templates = await db.itemTemplate.findMany({ where: { seasonId: null }, orderBy: byId })
  w.templates = new Map(templates.map(t => [t.name, t]))
  w.recipes = await db.craftingRecipe.findMany({ where: { seasonId: null }, orderBy: byId })
  w.shop = await db.shopItem.findMany({ where: { enabled: true }, orderBy: byId })
  w.nodes = await db.resourceNode.findMany({ where: { zoneId: w.forest }, orderBy: byId })
  w.guild = await db.guild.create({ data: {
    name: 'Copper Road', tag: 'ORE', leaderId: users.a.id, taxRate: w.between(1, 10),
    members: { create: [{ playerId: users.a.id, role: 'leader' }, { playerId: users.b.id }] },
  } })
  const items = []
  const discoveries = []
  for (const who of ['a', 'b', 'c', 'd']) {
    const playerId = users[who].id
    const questTokens = who === 'c' ? 0 : w.between(120, 950)
    await db.playerQuestState.upsert({
      where: { playerId }, update: { questTokens },
      create: { playerId, questTokens, lastDailyReset: now, lastWeeklyReset: now },
    })
    await db.player.update({ where: { id: playerId }, data: {
      currentZoneId: who === 'a' || who === 'b' ? w.town : w.forest,
      gold: who === 'b' ? w.between(0, 500) : 20000, expeditionTokens: who === 'a' ? 500 : w.pick([0, 80, 350]),
    } })
    for (const node of w.nodes) {
      discoveries.push({ playerId, resourceNodeId: node.id, remainingCapacity: w.between(2, 60),
        discoveredAt: new Date(now.getTime() - w.between(1, 36000000)) })
    }
    if (who === 'c') {
      for (let i = 0; i < 24; i++) items.push(stock(w, who, w.pick(weapons)))
      continue
    }
    for (const name of supplies) items.push(stock(w, who, name, { inStash: w.chance(.2) }))
    for (const name of gear) items.push(stock(w, who, name, {
      inStash: w.chance(.15), isSoulbound: w.chance(.1), rarity: w.pick(['common', 'uncommon', 'rare']),
    }))
  }
  await db.item.createMany({ data: items })
  // Replace the starter pair and date new discoveries separately to avoid ties on the first page.
  await db.playerResourceNode.deleteMany({ where: { playerId: { in: Object.values(users).map(u => u.id) } } })
  await db.playerResourceNode.createMany({ data: discoveries })
  for (const who of ['a', 'b']) await enter(w, who, w.town)
  await overflow(w)
  w.outfits = (await w.call('outfits', 'a', 'GET /expedition/shop')).items
  const outfit = w.pick(w.outfits)
  await w.call('buy', 'a', 'POST /expedition/shop/purchase', { itemId: outfit.id })
  const piece = (await bag(w, 'a')).find(i => i.template.name === outfit.name)
  if (piece) await w.call('wear', 'a', 'POST /equipment/equip', { itemId: piece.id, slot: outfit.slot })
  for (const who of ['a', actor(w), guest(w, 'b')])
    await w.call('equipment', who, 'GET /player/equipment')
}

const recipeFor = (w, name) => w.recipes.find(r => r.resultTemplateId === w.templates.get(name).id)

async function workshop(w) {
  await setup(w)
  const who = w.pick(['a', 'b'])
  const ingredients = [['Warg Hide', 4], ['Witch Cloth', 6], ['Cut Ruby', 1], ['Cut Amber', 1], ['Cut Resin', 1]]
  await w.db.item.createMany({ data: ingredients.map(([name, quantity]) => stock(w, who, name, { quantity })) })
  const copper = (await bag(w, who)).find(i => i.template.name === 'Copper Ingot')
  await w.db.item.update({ where: { id: copper.id }, data: { quantity: 9 } })
  const chains = [
    ['Warg Leather', 'Warg Hide Gloves'], ['Cursed Fabric', 'Cursed Belt'],
    ['Copper Ring'], ['Copper Pendant'], ['Copper Charm'],
  ]
  while (chains.length) {
    const [chain] = chains.splice(w.below(chains.length), 1)
    for (const name of chain) {
      const { crafted } = await w.call('craft', who, 'POST /crafting/craft', {
        recipeId: recipeFor(w, name).id, quantity: name === chain.at(-1) ? 1 : 2,
      })
      const slot = w.templates.get(name).slot
      if (slot && crafted) await w.call('wear', who, 'POST /equipment/equip', { itemId: crafted.craftedItemIds[0], slot })
    }
  }
}

// A page asks for the rooms of its new zone after each trip. In the original others still hear the former zone.
const enter = (w, who, zoneId) => w.emit('switch', who, 'chat:switch-zone', { zoneId })

async function travel(w, who, zoneId) {
  const result = await w.call('travel', who, 'POST /zones/travel', { zoneId })
  if (!result.error) await enter(w, who, zoneId)
}

async function mine(w) {
  const who = w.pick(['a', 'b', 'c', 'd', 'd'])
  const playerId = w.users[who].id
  const { currentZoneId } = await w.db.player.findUniqueOrThrow({ where: { id: playerId } })
  if (currentZoneId !== w.forest && w.chance(.7))
    await travel(w, who, w.forest)
  const nodes = await w.db.playerResourceNode.findMany({ where: { playerId }, orderBy: byId })
  let node = w.pick(nodes)
  if (!node || w.chance(.25)) node = await w.db.playerResourceNode.create({ data: {
    playerId, resourceNodeId: w.pick(w.nodes).id, remainingCapacity: w.between(1, 75),
    discoveredAt: new Date(w.acquired++),
  } })
  await w.call('mine', who, 'POST /gathering/mine', {
    playerNodeId: w.chance(.08) ? w.missing : node.id, turns: w.pick([1, 10, 30, 70, 100, 137, 300, odd(w)]),
  })
}

async function craft(w) {
  const who = actor(w)
  const where = { id: w.users[who].id }
  const { currentZoneId, lastTravelledFromZoneId } = await w.db.player.findUniqueOrThrow({ where })
  if (currentZoneId !== w.town && w.chance(.75)) {
    // With several worn pieces only a safe way back, because a fight lists their wear in no fixed order.
    if (lastTravelledFromZoneId !== w.town && (await bag(w, who)).filter(i => !free(i)).length > 1)
      await w.db.player.update({ where, data: { lastTravelledFromZoneId: w.town } })
    await travel(w, who, w.town)
  }
  const target = w.pick(products)
  const recipe = w.chance(.8) ? recipeFor(w, target) : w.pick(w.recipes)
  await w.call('craft', who, 'POST /crafting/craft', {
    recipeId: w.chance(.06) ? w.missing : recipe.id, quantity: w.chance(.9) ? w.between(1, 4) : odd(w),
  })
}

const free = i => !i.equipment.length
const wearable = i => !!i.template.slot
const carried = i => !i.inStash && free(i)

async function forge(w) {
  const who = actor(w)
  const action = w.pick(['upgrade', 'reroll'])
  const pieces = await bag(w, who)
  let item = w.pick(pieces.filter(i => wearable(i) && carried(i) && (action === 'upgrade' || i.rarity !== 'common')))
  if (!item || w.chance(.2)) item = w.pick(pieces)
  if (!item) return
  let other = w.pick(pieces.filter(i => i.id !== item.id && i.templateId === item.templateId && i.rarity === item.rarity))
  if (w.chance(.28)) other = w.pick(pieces)
  if (!other) other = await w.db.item.create({ data: stock(w, who, item.template.name, { rarity: item.rarity }) })
  await w.call(action, who, 'POST /crafting/forge/' + action, {
    itemId: item.id, sacrificialItemId: w.chance(.1) ? w.missing : other.id,
  })
}

const actions = [
  ['equipment/equip', i => wearable(i) && carried(i)],
  ['inventory/use', i => i.template.itemType === 'consumable'],
  ['inventory/repair', i => wearable(i) && i.currentDurability < i.maxDurability],
  ['inventory/sell', carried], ['inventory/sell/bulk', carried],
  ['inventory/stash/deposit', carried], ['inventory/stash/deposit/batch', carried],
  ['inventory/stash/withdraw', i => i.inStash], ['inventory/stash/withdraw/batch', i => i.inStash],
  ['crafting/salvage', i => wearable(i) && free(i)], ['crafting/salvage/batch', wearable],
  ['discard', free],
]

async function handle(w, action, eligible) {
  const who = actor(w)
  const pieces = await bag(w, who)
  const pool = pieces.filter(eligible)
  const item = w.pick(pool.length && w.chance(.75) ? pool : pieces)
  const quantity = w.chance(.18) ? odd(w) : w.chance(.5) ? w.between(1, item?.quantity ?? 1) : undefined
  let itemId = item?.id ?? w.missing
  if (w.chance(.07)) itemId = w.pick((await bag(w, who === 'a' ? 'b' : 'a')))?.id ?? w.missing
  if (w.chance(.05)) itemId = w.missing
  if (action === 'discard')
    return w.call('discard', who, 'DELETE /inventory/' + itemId + (quantity === undefined ? '' : '?quantity=' + quantity))

  let body = { itemId }
  if (action.endsWith('/batch') || action.endsWith('/bulk')) {
    // The original also shows the pieces of others in the reply to a batch. Ours does not (goods contract).
    const itemIds = action.endsWith('withdraw/batch') ? [item?.id ?? w.missing] : [itemId]
    const count = w.between(0, 3)
    // One piece at most that can be salvaged, because the original asks for no order.
    const extras = action === 'crafting/salvage/batch'
      ? pieces.filter(i => !wearable(i) || !free(i) || i.isSoulbound) : pieces
    for (let i = 0; i < count; i++) itemIds.push(w.pick(extras)?.id ?? w.missing)
    if (w.chance(.15)) itemIds.push(w.missing)
    body = { itemIds: w.chance(.07) ? [] : itemIds }
  } else if (action === 'equipment/equip') {
    body.slot = w.chance(.85) ? item?.template.slot ?? 'main_hand' : w.pick(['backpack', 'ring', 'other'])
  } else if (action.includes('stash') || action.endsWith('sell')) body.quantity = quantity
  await w.call(action.replaceAll('/', '-'), who, 'POST /' + action, body)
}

async function purchase(w) {
  const who = actor(w)
  const item = w.pick(w.shop)
  const body = {}
  if (item.key === 'teleport_scroll') body.targetZoneId = w.pick([w.forest, w.town, w.missing])
  if (item.key === 'bestiary_tome') body.targetMobTemplateId = w.pick([w.mouse, w.missing])
  const result = await w.call('purchase', who, 'POST /shop/purchase/' + (w.chance(.07) ? w.missing : item.id), body)
  // The clock stands still, so each scroll gets a time of its own.
  if (result.effect?.type === 'buff')
    await w.db.playerBuff.updateMany({
      where: { playerId: w.users[who].id, createdAt: w.now }, data: { createdAt: new Date(w.acquired++) },
    })
  if (!result.error && ['teleport_scroll', 'hearthstone'].includes(item.key))
    await enter(w, who, body.targetZoneId ?? w.town)
}

async function exchange(w) {
  const who = actor(w)
  const targets = {
    wayfarer_aegis: null, spiritbound_aegis: 'Wayfarer Aegis', vex_temper_tier_1_3: 'Copper Dagger',
    vex_temper_tier_4_5: 'Spirit Staff', fangstone: 'Wolfsbane Blade', spiritstone: 'Spirit Staff',
  }
  const key = w.pick(Object.keys(targets))
  const pieces = await bag(w, who)
  const target = w.chance(.75) ? pieces.find(i => i.template.name === targets[key]) : w.pick(pieces)
  await w.call('exchange', who, 'POST /vex/exchanges/' + key + '/purchase', { targetItemId: target?.id })
}

async function repair(w) {
  const who = actor(w)
  const pieces = (await bag(w, who)).filter(i => !free(i))
  const piece = pieces.length && w.chance(.6) ? w.pick(pieces) : null
  const currentDurability = piece && w.pick([0, .5, 1])
  const caller = guest(w, who)
  // The original keeps the bonuses of worn gear until it changes that gear itself. So a piece breaks only if the repair follows.
  if (piece && (caller === who || currentDurability > 0))
    await w.db.item.update({ where: { id: piece.id }, data: { currentDurability } })
  await w.call('repair-outfit', caller, 'POST /inventory/repair-equipped')
}

async function inspect(w, page) {
  const stash = page === 'inventory/stash'
  const vex = page === 'vex/exchanges'
  const candidates = ['a', 'b', 'c', 'd']
  while (candidates.length) {
    const [who] = candidates.splice(w.below(candidates.length), 1)
    const items = (await bag(w, who)).filter(i => i.inStash === stash && (!vex || i.quantity === 1))
    // The stash has no order, and random IDs decide between equal times.
    if (stash ? items.length > 1 : new Set(items.map(i => +i.createdAt)).size !== items.length) continue
    return w.call(page.replace('/', '-'), guest(w, who), 'GET /' + page)
  }
}

const pages = ['player/buffs', 'crafting/recipes', 'shop', 'expedition/shop']

const moves = [
  ...pages.map(page => [2, w => w.call(page.replace('/', '-'), guest(w, actor(w)), 'GET /' + page)]),
  ...['inventory', 'inventory/stash', 'vex/exchanges'].map(page => [4, w => inspect(w, page)]),
  [3, w => w.call('nodes', actor(w), 'GET /gathering/nodes' +
    w.pick(['', '?pageSize=3', '?skillRequired=mining', '?page=-1', '?resourceType=ore']))],
  ...actions.map(([action, eligible]) => [4, w => handle(w, action, eligible)]),
  [9, mine], [10, craft], [9, forge], [9, purchase], [7, exchange], [4, repair],
  [4, async w => {
    const who = actor(w)
    const worn = (await bag(w, who)).flatMap(i => i.equipment)
    await w.call('unequip', who, 'POST /equipment/unequip', {
      slot: w.chance(.7) ? w.pick(worn)?.slot ?? 'neck' : w.pick(['ring', 'missing']),
    })
  }],
  [2, w => w.call('slots', guest(w, actor(w)), 'POST /equipment/init')],
  [4, w => w.call('outfit', actor(w), 'POST /expedition/shop/purchase', {
    itemId: w.chance(.85) ? w.pick(w.outfits).id : 'unknown',
  })],
  [2, w => w.call('tax', w.pick(['a', 'a', 'b']), 'PATCH /guild/' + w.guild.id, {
    taxRate: w.chance(.8) ? w.between(0, 10) : odd(w),
  })],
  [2, w => w.call('home', actor(w), 'PATCH /player/settings', { homeTownId: w.pick([w.forest, w.town]) })],
  [2, w => w.call('loot', actor(w), 'GET /inventory/loot/' + w.pick([w.spent, w.missing, 'bad']))],
  [2, w => w.call('retry', actor(w), 'POST /inventory/loot/claim', {
    sessionId: w.spent, selectedIndices: w.pick([[0], [], [-1]]),
  })],
  [2, w => w.call('templates', w.chance(.8) ? 'd' : 'a', 'GET /admin/items/templates?search=' +
    w.pick(['Copper', 'Ore', 'Staff', 'Potion', 'Sword']))],
  [3, w => {
    const who = w.chance(.85) ? 'd' : 'a'
    const name = w.pick([...supplies, ...gear])
    // Two equal rolls of critical damage once got another last digit from our server.
    const rarity = w.pick(['common', name === 'Wooden Sword' ? 'uncommon' : 'rare'])
    return w.call('grant', who, 'POST /admin/items/grant', {
      templateId: w.templates.get(name).id, rarity, quantity: w.chance(.8) ? w.between(1, 3) : odd(w),
    })
  }],
  [2, w => w.call('tokens', w.chance(.8) ? 'd' : 'b', 'POST /admin/tokens/grant', {
    amount: w.chance(.75) ? w.between(1, 100) : odd(w),
  })],
  [2, w => w.call('turns', guest(w, actor(w)), 'GET /turns')],
  [2, w => w.call('resources', w.chance(.8) ? 'd' : 'a', 'GET /admin/resource-nodes?zoneId=' + w.forest)],
  [2, async w => {
    await w.call('spawn', w.chance(.8) ? 'd' : 'a', 'POST /admin/resource-nodes/spawn', {
      resourceNodeId: w.pick(w.nodes).id, capacity: w.chance(.8) ? w.between(3, 40) : odd(w),
    })
    await w.db.playerResourceNode.updateMany({
      where: { playerId: w.users.d.id, discoveredAt: w.now }, data: { discoveredAt: new Date(w.acquired++) },
    })
  }],
  [2, async w => {
    const who = w.pick(['b', 'c'])
    const currentTurns = w.pick([0, 5, 100, 4000])
    await w.db.turnBank.update({ where: { playerId: w.users[who].id }, data: { currentTurns } })
    await travel(w, who, w.pick([w.forest, w.town]))
  }],
]

export const trade = seed => walk({ seed, steps: 300, setup: workshop, moves })
