// Two guilds and what they do together: ranks, projects, upgrades, contracts, bosses and expeditions.
import { contractWeek, createCopperNode, itemFixtures, levelXp } from '../fixtures.mjs'
import { walk } from '../walk.mjs'

const hour = 3600000
const later = (w, ms) => new Date(w.now.getTime() + ms)
const names = ['Oak Wardens', 'oak wardens', ' River Folk ', 'Ash', 'Lantern Company', 'Os', 'Night Heron Fellowship',
  'Ravens of the Ninth Hill Above', 'The Longest Guild Name Anyone Ever Wrote', "Miller's Sons", 'Æsir & Vanir', '   ab']
const tags = ['OAK', 'oak', 'RF', ' ash ', 'LANT', 'x', 'NIGHT', 'NHF', 'r9', 'MS', 'æv', 'A B']
const materials = ['Copper Ore', 'Iron Ore', 'Copper Ingot', 'Oak Plank', 'Forest Sage', 'Wolf Leather', 'Silk Cloth', 'Rat Tail']
const projects = ['guild_forge', 'war_room', 'scout_network', 'apothecary', 'barracks', 'raid_hall', 'moat']
const quests = [['kill_mobs', 2], ['gather_resources', 3], ['weekly_gather', 40], ['craft_items', 4], ['weekly_craft', 1], ['explore_turns', 150], ['weekly_explore', 900],
  ['pvp_wins', 1], ['pvp_damage', 150], ['travel_zones', 1]]
const upgrades = ['xp_boost', 'gathering_yield', 'crafting_fortune', 'warriors_might', 'iron_skin', 'free_beer']

const builds = [
  { level: 20, skill: 20, attributes: { vitality: 0, strength: 0, dexterity: 0, intelligence: 0, luck: 0, evasion: 0 } },
  { level: 24, skill: 30, attributes: { vitality: 40, strength: 40, dexterity: 10, intelligence: 0, luck: 0, evasion: 10 }, weapon: 'Dark Iron Greatsword' },
  { level: 28, skill: 40, attributes: { vitality: 20, strength: 0, dexterity: 60, intelligence: 0, luck: 20, evasion: 20 }, weapon: 'Wraith Bow' },
  { level: 26, skill: 35, attributes: { vitality: 30, strength: 0, dexterity: 0, intelligence: 60, luck: 0, evasion: 0 }, weapon: 'Crystal Staff' },
  { level: 60, skill: 60, attributes: { vitality: 50, strength: 40, dexterity: 10, intelligence: 10, luck: 5, evasion: 5 }, weapon: 'Mithril Blade' },
  { level: 12, skill: 12, attributes: { vitality: 5, strength: 5, dexterity: 5, intelligence: 5, luck: 5, evasion: 5 }, weapon: 'Oak Shortbow' },
]
// The two arrows that leave wounds are missing.
const talents = {
  melee: ['power_strike', 'rending_slash', 'cleave', 'venomous_strike', 'battle_cry', 'devastating_blow', 'whirlwind', 'berserker_rage', 'execute', 'flame_sword', 'titans_wrath'],
  ranged: ['aimed_shot', 'scatter_shot', 'crippling_shot', 'eagle_eye', 'volley', 'snipers_mark', 'piercing_shot', 'shadow_arrow', 'death_mark'],
  magic: ['fire_bolt', 'enfeeble', 'minor_heal', 'frost_nova', 'curse', 'enhanced_fortitude', 'blizzard', 'earth_spikes', 'heal_ally', 'arcane_blast', 'life_drain', 'regeneration', 'meteor_strike'],
  survival: ['taunt', 'fortify', 'rally'],
}
const everyTalent = Object.fromEntries(Object.entries(talents).flatMap(([tree, list]) => list.map(action => [tree + '_' + action, 1])))
const ranks = ['common', 'uncommon', 'rare', 'epic', 'legendary']
// The bonuses that the game can roll in each slot.
const pools = {
  main_hand: ['critChance', 'critDamage', 'accuracy', 'luck'], head: ['armor', 'magicDefence', 'health', 'accuracy', 'luck'], chest: ['armor', 'magicDefence', 'health', 'luck'],
  legs: ['armor', 'magicDefence', 'health', 'dodge', 'luck'], boots: ['dodge', 'armor', 'magicDefence', 'luck'], gloves: ['critChance', 'accuracy', 'critDamage', 'attack', 'luck'],
  neck: ['health', 'luck', 'accuracy'], belt: ['armor', 'magicDefence', 'health', 'luck', 'inventorySlots'], ring: ['luck', 'accuracy', 'critChance', 'critDamage', 'dodge'],
  charm: ['luck', 'accuracy', 'dodge', 'critChance', 'critDamage', 'health'], backpack: ['inventorySlots', 'luck'],
}
const basics = ['light_attack', 'normal_attack', 'heavy_attack', 'defend', 'counter', 'ward']
const support = ['heal_ally', 'heal_ally', 'minor_heal', 'regeneration', 'enhanced_fortitude', ...talents.survival]
const drinks = { hp: 'use_hp_potion', stamina: 'use_stamina_potion', mana: 'use_mana_potion', any_debuff: 'use_cleanse_potion', any_magic_dot: 'use_resist_potion', has_buff: 'use_elixir_of_power' }
const effects = ['Battle Cry', 'Eagle Eye', 'Fortified', 'Rally', 'Regeneration', 'Poisoned', 'Withered', 'Elixir of Power']

function slot(w, own, sortOrder) {
  const act = () => w.pick(w.chance(0.55) ? own : w.chance(0.3) ? talents.survival : basics)
  const actionId = act(), type = w.pick(['', '', '', 'resource_below', 'resource_below', 'resource_above', 'has_buff', 'no_buff', 'has_debuff', 'no_debuff', 'any_debuff', 'any_magic_dot'])
  if (!type) return { sortOrder, actionId }
  const resource = w.pick(['hp', 'hp', 'stamina', 'mana']), drink = drinks[type.startsWith('resource') ? resource : type]
  return { sortOrder, actionId, conditionType: type, thenActionId: w.chance(0.5) ? act() : drink && w.chance(0.8) ? drink : w.pick(Object.values(drinks)),
    ...(type.startsWith('resource') ? { resource, threshold: w.pick([20, 50, 80, 100]) } : type.includes('any') ? {} : { effectName: w.pick(effects) }) }
}

const player = (w, who) => w.people[who]
const hand = who => who.toUpperCase()
const member = (w, who) => w.db.guildMember.findUnique({ where: { playerId: player(w, who) }, include: { guild: true } })
const nameOf = (w, id) => w.crew.find(who => player(w, who) === id)
const guilds = w => w.db.guild.findMany({ orderBy: { name: 'asc' }, include: { members: { orderBy: { playerId: 'asc' } } } })
// Turns, life, stamina and mana come back with the time since they were last counted.
const since = w => later(w, -w.pick([0, 0, 0, 0, 0, 999, 1000, 61000, 30 * hour]))
const bank = (w, who, currentTurns) =>
  w.db.turnBank.update({ where: { playerId: player(w, who) }, data: { currentTurns, lastRegenAt: since(w), regenProgress: w.pick([0, 0, 9]) } })
const health = (w, currentHp) => ({ currentHp, lastHpRegenAt: since(w), isRecovering: false, recoveryCost: null })
const treasury = (w, id, treasuryTurns) => w.db.guild.update({ where: { id }, data: { treasuryTurns } })
const move = (w, who, currentZoneId) => w.db.player.update({ where: { id: player(w, who) }, data: { currentZoneId } })

// The rewards for 5,000 kills come without bonuses.
function rolled(w, { id, slot, baseStats }) {
  if (id.startsWith('achievement_')) return { rarity: 'legendary' }
  const rank = w.pick([0, 0, 1, 2, 3, 4]), pool = [...['attack', 'magicPower', 'rangedPower'].filter(key => slot === 'main_hand' && baseStats[key] > 0), ...pools[slot]]
  if (!rank) return {}
  const bonusStats = {}
  for (let i = 0; i < rank; i++) {
    const key = w.pick(pool)
    bonusStats[key] = (bonusStats[key] ?? 0) + (key === 'critChance' ? w.between(3, 5) / 100 : key === 'critDamage' ? w.between(10, 20) / 100 : Math.max(1, Math.round((baseStats[key] ?? 0) * w.between(10, 30) / 100)))
  }
  return { rarity: ranks[rank], bonusStats }
}

async function give(w, who, name, quantity, special) {
  const template = await w.db.itemTemplate.findFirstOrThrow({ where: { name }, orderBy: { id: 'asc' } })
  return w.db.item.create({ data: { ownerId: player(w, who), templateId: template.id, quantity, ...(special && rolled(w, template)),
    ...(template.stackable ? {} : { currentDurability: template.maxDurability, maxDurability: template.maxDurability }) } })
}

// A guild ID as people send it: mostly a real one, sometimes nobody's.
async function anyGuild(w, own) {
  if (own && w.chance(0.8)) return own
  if (w.chance(0.04)) return w.missing
  if (w.chance(0.03)) return 'no-such-guild'
  const list = await guilds(w)
  return list.length ? w.pick(list).id : w.missing
}

async function crewOf(w, guild, roles) {
  const list = guild.members.filter(m => !roles || roles.includes(m.role)).map(m => nameOf(w, m.playerId)).filter(Boolean)
  return list.length && w.chance(0.93) ? w.pick(list) : w.pick(w.crew)
}

// Mostly somebody without a guild.
async function loner(w) {
  const taken = (await w.db.guildMember.findMany({ select: { playerId: true } })).map(m => m.playerId)
  const free = w.crew.filter(who => !taken.includes(player(w, who)))
  return w.chance(0.1) ? w.pick(w.crew) : free.length ? w.pick(free) : null
}

async function found(w) {
  const who = await loner(w)
  if (!who) return
  if (w.chance(0.85)) await bank(w, who, w.pick([49999, 50000, 52000, 90000]))
  const description = w.pick([undefined, null, '', 'We guard the river.', 'long '.repeat(40), 'long '.repeat(41)])
  await w.call('found', who, 'POST /guild', { name: w.pick(names), tag: w.pick(tags), ...(description === undefined ? {} : { description }) })
}

async function look(w) {
  const who = w.pick(w.crew), own = (await member(w, who))?.guildId
  const id = await anyGuild(w, own)
  await w.call('look', who, 'GET ' + w.pick(['/guild', '/guild', '/guild/' + id, '/guild/' + id,
    `/guild/${id}/log`, `/guild/${id}/log?page=${w.pick(['2', '3', '0', 'x', '1.5'])}`, `/guild/${id}/upgrades`, `/guild/${id}/projects`,
    `/guild/${id}/contracts`, `/guild/${id}/specialization`, `/guild/${id}/requests`,
    '/guild/search', '/guild/search?query=' + encodeURIComponent(w.pick(['oak', 'R', 'zz', ' ash', 'LANT'])),
    '/guild/search?page=' + w.pick(['2', '-1', 'x'])]))
}

async function settings(w) {
  const list = await guilds(w)
  if (!list.length) return
  const guild = w.pick(list), who = await crewOf(w, guild, ['leader', 'officer'])
  const body = {}
  if (w.chance(0.5)) body.recruitmentMode = w.pick(['open', 'open', 'request_to_join', 'closed', 'invite_only'])
  if (w.chance(0.3)) body.minLevelRequirement = w.pick([0, 10, 21, 25, 100, 101, -1, 12.5])
  if (w.chance(0.4)) body.taxRate = w.pick([0, 1, 7, 10, 20, 21, -1, 3.5, '5'])
  if (w.chance(0.3)) body.description = w.pick([null, '', 'Open to all.', 'x'.repeat(201)])
  await w.call('settings', who, 'PATCH /guild/' + (w.chance(0.95) ? guild.id : await anyGuild(w)), body)
}

async function join(w) {
  const who = await loner(w), list = await guilds(w)
  if (!who || !list.length) return
  const guild = w.pick(list), open = guild.recruitmentMode === 'open'
  await w.call('join', who, `POST /guild/${guild.id}/${open === w.chance(0.9) ? 'join' : 'request'}`)
}

async function answer(w) {
  const requests = await w.db.guildJoinRequest.findMany({ orderBy: { id: 'asc' }, include: { guild: { include: { members: { orderBy: { playerId: 'asc' } } } } } })
  const open = requests.filter(r => r.status === 'pending')
  const request = open.length && w.chance(0.9) ? w.pick(open) : requests.length ? w.pick(requests) : null
  if (!request) return
  const who = await crewOf(w, request.guild, ['leader', 'officer'])
  if (w.chance(0.3)) await w.call('requests', who, `GET /guild/${request.guildId}/requests`)
  await w.call('answer', who, `POST /guild/${request.guildId}/requests/${w.chance(0.95) ? request.id : w.missing}/${w.pick(['accept', 'accept', 'accept', 'reject'])}`)
}

async function rank(w) {
  const list = await guilds(w)
  if (!list.length) return
  const guild = w.pick(list), who = await crewOf(w, guild, w.chance(0.7) ? ['leader'] : ['leader', 'officer'])
  const others = guild.members.filter(m => m.playerId !== player(w, who))
  const targetId = others.length && w.chance(0.92) ? w.pick(others).playerId : w.pick([player(w, w.pick(w.crew)), w.missing, 'nobody'])
  const act = w.pick(['promote', 'promote', 'promote', 'demote', 'demote', 'kick', 'kick', 'transfer'])
  if (act === 'kick' && await boosted(w, guild.id)) return
  await w.call(act, who, `POST /guild/${guild.id}/${act}`, { targetId })
}

async function leave(w) {
  const who = w.pick(w.crew), mine = await member(w, who)
  if (!mine && w.chance(0.9)) return
  const id = mine?.guildId ?? w.missing
  if (mine && await boosted(w, id)) return
  if (mine?.role === 'leader' && w.chance(0.4)) {
    if (w.chance(0.5)) await w.call('disband', who, 'DELETE /guild/' + id)
    return
  }
  await w.call('leave', who, `POST /guild/${id}/leave`)
}

async function upgrade(w) {
  const list = await guilds(w)
  if (!list.length) return
  const guild = w.pick(list), who = await crewOf(w, guild, ['leader', 'officer'])
  if (w.chance(0.5)) await treasury(w, guild.id, w.pick([4999, 5000, 8000, 60000, 199000, 230000]))
  if (w.chance(0.25) && !guild.specialization) await w.db.guild.update({ where: { id: guild.id }, data: { level: w.pick([1, 9, 10, 25]), xp: 0n } })
  const plain = guild.id !== w.home && w.chance(0.8)
  await w.call('upgrade', who, `POST /guild/${guild.id}/upgrades/activate`,
    { upgradeKey: plain ? 'free_beer' : w.pick(upgrades), tier: w.chance(0.8) ? w.pick([1, 1, 10, 10, 25]) : w.pick([0, 2, 1.5, undefined]) })
  if (w.chance(0.3)) await w.call('upgrades', who, `GET /guild/${guild.id}/upgrades`)
}

async function project(w) {
  const list = await guilds(w)
  if (!list.length) return
  const guild = w.pick(list), who = await crewOf(w, guild)
  const works = await w.db.guildProject.findMany({ where: { guildId: guild.id }, orderBy: { id: 'asc' } })
  const active = works.find(p => p.status === 'active')
  if (!active || w.chance(0.1)) {
    const officer = await crewOf(w, guild, ['leader', 'officer'])
    await w.call('project', officer, `POST /guild/${guild.id}/projects/start`, { projectKey: w.pick(projects) })
    return
  }
  const route = `POST /guild/${guild.id}/projects/${w.chance(0.95) ? active.id : w.pick([...works.map(p => p.id), w.missing])}/contribute/`
  if (w.chance(0.25)) await nearlyDone(w, active)
  if (w.chance(0.5)) {
    if (w.chance(0.5)) await bank(w, who, w.pick([0, 500, 30000, 90000]))
    if (w.chance(0.3)) await treasury(w, guild.id, w.pick([0, 700, 40000]))
    await w.call('turns', who, route + 'turns', { amount: w.chance(0.85) ? w.pick([1, 250, 1000, 20000, 50000, 60000]) : w.pick([0, -5, 2.5]),
      source: w.chance(0.85) ? w.pick(['player', 'player', 'guild']) : w.pick(['nobody', undefined]) })
  } else {
    const wanted = { guild_forge: ['Copper Ore', 'Copper Ingot', 'Iron Ore'], war_room: ['Wolf Leather', 'Oak Plank'], scout_network: ['Forest Sage', 'Oak Plank'],
      apothecary: ['Forest Sage', 'Silk Cloth'], barracks: ['Wolf Leather', 'Copper Ingot'] }[active.projectKey]
    const item = await give(w, who, w.pick(wanted && w.chance(0.85) ? wanted : materials), w.pick([1, 30, 199, 200, 450]))
    await w.call('materials', who, route + 'materials', { templateId: w.chance(0.95) ? item.templateId : w.missing, quantity: w.chance(0.9) ? w.pick([1, 10, 60, 199, 200, 201]) : w.pick([0, -1, 1.5]) })
  }
}

async function nearlyDone(w, active) {
  const goal = { guild_forge: { ore: 1000, ingot: 500 }, war_room: { leather: 750, plank: 500 }, scout_network: { herb: 500, plank: 750 },
    apothecary: { herb: 1000, cloth: 750 }, barracks: { leather: 1500, ingot: 1000 } }[active.projectKey]
  if (!goal) return
  const turns = ['apothecary', 'barracks'].includes(active.projectKey) ? 500000 : 150000
  await w.db.guildProject.update({ where: { id: active.id }, data: {
    turnsContributed: turns - w.pick([0, 1, 1000]),
    materialsProgress: Object.fromEntries(Object.entries(goal).map(([key, n]) => [key, n - w.pick([0, 0, 1, 10])])),
  } })
}

async function special(w) {
  const list = await guilds(w)
  if (!list.length) return
  const guild = w.pick(list), who = await crewOf(w, guild, ['leader'])
  const leader = nameOf(w, guild.leaderId) === who
  const act = w.pick(['select', 'respec'])
  // A selection that succeeds answers 500 in the original, which cannot write its own reply.
  const path = leader && (act === 'select' ? guild.level >= 10 && !guild.specialization : guild.specialization) ? 'piracy' : w.pick(['warfare', 'industry', 'discovery', 'piracy'])
  await w.call(act, who, `POST /guild/${guild.id}/specialization/${act}`, { path })
}

async function contracts(w) {
  const list = await guilds(w)
  if (!list.length) return
  const guild = w.pick(list), who = await crewOf(w, guild)
  if (w.chance(0.35)) {
    const { weekStartedAt, expiresAt } = contractWeek(w.now)
    await w.db.guildContract.deleteMany({ where: { guildId: guild.id } })
    await w.db.guildContract.createMany({ data: ['boss_rounds', w.pick(['gather_actions', 'kill_count', 'craft_items']), w.pick(['exploration_turns', 'kill_family', 'pvp_wins'])].map((contractKey, i) => ({
      guildId: guild.id, contractKey, targetValue: w.pick([1, 2, 40]), rewardGuildXp: w.pick([50, 400, 3000]), rewardTreasuryTurns: w.pick([125, 9000]),
      rewardRenown: 7 + i, weekStartedAt, expiresAt })) })
  }
  if (w.chance(0.1)) await w.db.guildContract.updateMany({ where: { guildId: guild.id },
    data: { expiresAt: later(w, -hour), weekStartedAt: later(w, -8 * 24 * hour) } })
  await w.call('contracts', who, `GET /guild/${guild.id}/contracts`)
  if (w.chance(0.75)) return
  const officer = await crewOf(w, guild, ['leader', 'officer']), playerId = player(w, officer), questTokens = w.pick([19, 20, 90, 90])
  const open = await w.db.guildContract.findMany({ where: { guildId: guild.id }, orderBy: { contractKey: 'asc' } })
  await w.db.playerQuestState.upsert({ where: { playerId }, create: { playerId, questTokens }, update: { questTokens } })
  await w.call('reroll', officer, 'POST /shop/purchase/' + w.reroll.id, { targetContractId: open.length && w.chance(0.95) ? w.pick(open).id : w.missing })
}

// Somebody whom no expedition holds, ready to spend turns in this zone.
async function idler(w, zoneId) {
  const locked = (await w.db.guildExpeditionMember.findMany({ where: { expedition: { status: { in: ['recruiting', 'in_progress'] } } }, select: { playerId: true } })).map(m => m.playerId)
  const free = w.crew.filter(who => who !== w.packer && !locked.includes(player(w, who)))
  const who = free.length && w.chance(0.93) ? w.pick(free) : w.pick(w.crew), mine = await member(w, who)
  if (mine && w.chance(0.15)) await treasury(w, mine.guildId, 215000 + 15000 * (mine.guild.level - 1) - w.pick([0, 3, 100]))
  await w.db.player.update({ where: { id: player(w, who) }, data: { currentZoneId: zoneId, ...health(w, 90) } })
  await bank(w, who, 5000)
  return who
}

async function work(w) {
  const who = await idler(w, w.zones[1])
  await w.call('explore', who, 'POST /exploration/start', { zoneId: w.zones[1], turns: w.pick([50, 137, 200, 500, 9]) })
}

// Other actions that pay the tax, gain by the bonuses of a guild or count for a contract.
async function toil(w) {
  const act = w.pick(['mine', 'mine', 'craft', 'smith', 'smith', 'forge', 'forge', 'salvage', 'repair', 'hunt', 'hunt', 'rest', 'refresh', 'recover', 'forecast', 'duel', 'travel'])
  const away = ['mine', 'hunt', 'rest', 'refresh', 'recover'].includes(act)
  const who = await idler(w, w.zones[away ? 1 : 0]), playerId = player(w, who)
  if (act === 'mine') {
    const node = await createCopperNode(w.db, w.zones[1], playerId, w.between(5, 75))
    return w.call('mine', who, 'POST /gathering/mine', { playerNodeId: node.id, turns: w.pick([30, 70, 137]) })
  }
  if (act === 'craft' || act === 'smith') {
    const recipe = act === 'craft' ? w.plank : w.pick(w.gear), quantity = w.pick([1, 1, 3, ...(act === 'craft' ? [12] : [])])
    for (const { templateId, quantity: n } of recipe.materials) await w.db.item.create({ data: { ownerId: playerId, templateId, quantity: n * quantity } })
    return w.call(act, who, 'POST /crafting/craft', { recipeId: recipe.id, quantity })
  }
  if (act === 'forge') {
    const template = w.pick(w.armour.filter(t => !t.id.startsWith('achievement_'))), { id: templateId, maxDurability } = template, made = rolled(w, template)
    const copy = () => w.db.item.create({ data: { ownerId: playerId, templateId, maxDurability, currentDurability: maxDurability, ...made } })
    const { id: itemId } = await copy(), { id: sacrificialItemId } = await copy()
    return w.call('forge', who, 'POST /crafting/forge/' + w.pick(['upgrade', 'upgrade', 'reroll']), { itemId, sacrificialItemId })
  }
  if (act === 'salvage' || act === 'repair') {
    const { id: itemId } = await give(w, who, w.pick(['Tin Sword', 'Copper Helm', 'Iron Boots']), 1)
    if (act === 'repair') await w.db.item.update({ where: { id: itemId }, data: { currentDurability: w.pick([0, 0.4, 12, 40]) } })
    return w.call(act, who, 'POST ' + (act === 'repair' ? '/inventory/repair' : '/crafting/salvage'), { itemId })
  }
  if (act === 'hunt') return w.call('hunt', who, 'POST /combat/start', { zoneId: w.zones[1] })
  if (act === 'rest') return w.call('rest', who, 'POST /hp/rest', { turns: w.pick([10, 45]) })
  if (act === 'refresh') return w.call('refresh', who, 'POST /resources/rest', { type: w.pick(['stamina', 'mana']), turns: w.pick([5, 20]) })
  if (act === 'recover') {
    if (w.chance(0.9)) await w.db.player.update({ where: { id: playerId }, data: { currentHp: 0, isRecovering: true, recoveryCost: w.pick([60, 200, 6000]) } })
    return w.call('recover', who, 'POST /hp/recover')
  }
  if (act === 'forecast') return w.call('forecast', who, 'GET ' + w.pick(['/exploration/estimate?turns=137', '/hp/rest/estimate?turns=45', '/resources/estimate?type=mana&turns=20']))
  if (act === 'duel') return w.call('duel', who, 'POST /pvp/challenge', { targetId: player(w, w.pick(w.crew)) })
  return w.call('travel', who, 'POST /zones/travel', { zoneId: w.zones[1] })
}

// Each new player speaks once: our limit of one message a second follows the clock, which stands still here.
async function talk(w) {
  const who = w.crew[4 + w.spoken]
  if (!who || w.chance(0.35)) return w.emit('rooms', w.pick(w.crew), 'chat:refresh-rooms')
  const mine = await member(w, who)
  w.spoken++
  const other = w.pick(await guilds(w))
  await w.emit('talk', who, 'chat:send', { channelType: 'guild', channelId: 'guild:' + (mine && w.chance(0.85) ? mine.guildId : other?.id ?? w.missing), message: w.pick(['Who is in?', ' Next round soon. ', 'x'.repeat(201)]) })
}

async function stash(w) {
  const who = w.pick(w.crew)
  if (w.chance(0.9)) await move(w, who, w.zones[0])
  const items = await w.db.item.findMany({ where: { ownerId: player(w, who) }, orderBy: { id: 'asc' } })
  const packed = items.filter(i => !i.inStash), stored = items.filter(i => i.inStash)
  if (!packed.length || w.chance(0.3)) packed.push(await give(w, who, w.pick([...materials, 'Tin Sword']), w.pick([1, 5, 40])))
  if (w.chance(0.4)) {
    const item = await give(w, who, w.pick([...materials, 'Tin Sword']), w.pick([1, 5, 40]))
    stored.push(await w.db.item.update({ where: { id: item.id }, data: { inStash: true } }))
  }
  const inward = !stored.length || w.chance(0.5), from = inward ? packed : stored
  const act = inward ? 'deposit' : 'withdraw'
  if (w.chance(0.25)) {
    await w.call(act + '-batch', who, `POST /inventory/stash/${act}/batch`, { itemIds: [w.pick(from).id, w.pick(from).id, ...(w.chance(0.2) ? [w.missing] : [])] })
  } else {
    const item = w.chance(0.92) ? w.pick(from) : w.pick(items.length ? items : from)
    const quantity = w.pick([undefined, 1, 2, item.quantity, item.quantity + 1, 0, '3'])
    await w.call(act, who, 'POST /inventory/stash/' + act, { itemId: item.id, ...(quantity === undefined ? {} : { quantity }) })
  }
  if (w.chance(0.2)) await w.call('stash', who, 'GET /inventory/stash')
}

const openBosses = w => w.db.bossEncounter.findMany({ where: { status: { in: ['waiting', 'in_progress'] } }, orderBy: { id: 'asc' }, include: { event: true, participants: true } })

// Both servers read all fighters of a boss without asking for an order. Fresh rows mostly stand in the same order on both.
async function muster(w, encounterId) {
  const rows = await w.db.bossParticipant.findMany({ where: { encounterId } })
  await w.db.bossParticipant.deleteMany({ where: { encounterId } })
  for (const { id, ...row } of rows) await w.db.bossParticipant.create({ data: row })
}

async function boss(w) {
  const open = await openBosses(w)
  if (!open.length || open.length < 2 && w.chance(0.04)) {
    const zoneId = w.pick(w.zones.slice(1, 6)), mobTemplateId = w.pick(w.bosses)
    await w.call('spawn', w.chance(0.97) ? 'd' : w.pick(w.crew), 'POST /admin/boss/spawn', { mobTemplateId, zoneId })
    return
  }
  const fight = w.pick(open), next = fight.participants.filter(p => p.roundNumber === fight.roundNumber + 1)
  if (next.length < 2 || next.length < 5 && w.chance(0.35)) {
    for (let i = 0; i < 3 && (!i || w.chance(0.6)); i++) await challenge(w, fight)
    return
  }
  if (w.chance(0.06)) return glance(w, fight)
  if (w.chance(0.02)) return w.call('cancel', 'd', `POST /admin/events/${fight.eventId}/cancel`)
  const data = { nextRoundAt: later(w, -60000) }
  if (w.chance(0.3)) Object.assign(data, { currentHp: w.pick([1, 5, 40]), maxHp: 300 * next.length })
  if (w.chance(0.1)) await w.db.bossParticipant.updateMany({ where: { id: { in: next.map(p => p.id) } }, data: { currentHp: w.pick([1, 3]) } })
  await muster(w, fight.id)
  await w.db.bossEncounter.update({ where: { id: fight.id }, data })
  await w.call('round', w.pick(w.crew), 'GET /boss/' + fight.id)
  if (w.chance(0.3)) await w.call('round-log', w.pick(w.crew), `GET /boss/${fight.id}/round/${fight.roundNumber + 1}`)
  if (w.chance(0.2)) await w.call('fighter', w.pick(w.crew), 'GET /boss/' + fight.id)
}

async function challenge(w, fight) {
  const who = w.pick(w.crew)
  if (w.chance(0.9)) await move(w, who, fight.event.zoneId)
  if (w.chance(0.7)) await w.db.player.update({ where: { id: player(w, who) }, data: health(w, w.pick([20, 90, 100])) })
  if (w.chance(0.4)) await bank(w, who, w.pick([199, 200, 399, 5000, 5000, 5000]))
  // The original signs up everybody with this mark at the same moment, in the order of chance. So one for each fight.
  const marked = await w.db.bossParticipant.findFirst({ where: { encounterId: fight.id, autoSignUp: true, playerId: { not: player(w, who) } } })
  await w.call('challenge', who, `POST /boss/${fight.id}/signup`, w.pick([{}, { autoSignUp: false }, ...(marked ? [] : [{ autoSignUp: true }, { autoSignUp: true }])]))
}

async function glance(w, fight) {
  const all = await w.db.bossEncounter.findMany({ orderBy: { id: 'asc' }, select: { id: true } })
  const id = fight ? fight.id : all.length ? w.pick(all).id : w.missing
  const who = w.pick(w.crew)
  // The history is sorted by random IDs, so only somebody with one fight asks for it.
  const fought = await w.db.bossParticipant.findMany({ where: { playerId: player(w, who) }, distinct: ['encounterId'], select: { encounterId: true } })
  const event = await w.db.worldEvent.findFirst({ orderBy: { id: w.pick(['asc', 'desc']) } })
  await w.call('glance', who, 'GET ' + w.pick(['/boss/active', ...(fought.length < 2 ? ['/boss/history', '/boss/history?page=2&pageSize=1'] : []), '/boss/' + id,
    `/boss/${id}/round/${w.pick([0, 1, 2, 9])}`, '/bestiary/bosses', '/events', '/events/zone/' + w.pick(w.zones), '/events/' + (event?.id ?? w.missing)]))
}

// The original reads a party without asking for an order, ours reads it by the time of signing up. The fixed clock
// gives everybody the same time, so the party gets different times in the order the original sees.
async function lineUp(w, id) {
  const { members } = await w.db.guildExpedition.findUniqueOrThrow({ where: { id }, include: { members: true } })
  if (members.every((m, i) => !i || members[i - 1].signedUpAt < m.signedUpAt)) return
  for (const [i, m] of members.entries()) await w.db.guildExpeditionMember.update({ where: { id: m.id }, data: { signedUpAt: later(w, (i - members.length) * 1000) } })
}

// In the original a member who leaves keeps the bonuses of the guild for up to 90 seconds.
const boosted = async (w, id) => await w.db.guildUpgrade.count({ where: { guildId: id, expiresAt: { gt: w.now } } })
  + await w.db.guildProject.count({ where: { guildId: id, status: 'completed' } }) + await w.db.guild.count({ where: { id, specialization: { not: null } } }) > 0

const openRun = (w, guildId) => w.db.guildExpedition.findFirst({ where: { guildId, status: { in: ['recruiting', 'in_progress'] } }, include: { members: { orderBy: { playerId: 'asc' } } } })

async function raid(w) {
  const list = (await guilds(w)).filter(g => g.members.length > 1)
  if (!list.length) return
  const guild = w.pick(list), run = await openRun(w, guild.id)
  if (!run) return launch(w, guild)
  return run.status === 'recruiting' ? recruit(w, guild, run) : advance(w, guild, run)
}

async function launch(w, guild) {
  if (w.chance(0.93)) await treasury(w, guild.id, w.pick([50000, 130000, 210000, 60000, 400000, 49999]))
  if (w.chance(0.85)) {
    await w.db.expeditionCooldown.deleteMany({ where: { playerId: { in: guild.members.map(m => m.playerId) } } })
    const old = await w.db.guildExpedition.findMany({ where: { guildId: guild.id, completedAt: { not: null } }, orderBy: [{ completedAt: 'asc' }, { id: 'asc' }], select: { id: true } })
    for (const [i, { id }] of old.entries()) await w.db.guildExpedition.update({ where: { id }, data: { completedAt: later(w, (i - old.length - 1) * 24 * hour) } })
  }
  const who = await crewOf(w, guild, ['leader', 'officer'])
  const reply = await w.call('launch', who, 'POST /expedition/launch', { tier: w.chance(0.88) ? 1 : w.pick([2, 3, 0, 4]) })
  const id = reply?.expedition?.id
  if (!id) return
  if (w.chance(0.75)) {
    const { roomDefinitions } = await w.db.guildExpedition.findUniqueOrThrow({ where: { id } })
    const hp = w.pick([1, 10, 60]), easy = w.chance(0.5) ? roomDefinitions.length : w.between(1, roomDefinitions.length)
    for (const room of roomDefinitions.slice(0, easy)) for (const mob of room.mobs) mob.hp = mob.stats.hp = Math.min(mob.hp, hp)
    await w.db.guildExpedition.update({ where: { id }, data: { roomDefinitions } })
  }
}

// A running bonus grows with every hired fighter. The original notices them only 90 seconds later.
async function hire(w) {
  const seat = await member(w, 'd')
  if (seat && await w.db.guildUpgrade.count({ where: { guildId: seat.guildId, expiresAt: { gt: w.now } } })) return
  // Their names come from the clock, which stands still here, and their accounts outlive them.
  if (await w.db.player.count({ where: { username: { startsWith: 'ExpBot_' } } })) return
  await w.db.account.deleteMany({ where: { email: { endsWith: '@bot.local' } } })
  await w.call('fill', 'd', 'POST /admin/expedition/fill')
}

async function recruit(w, guild, run) {
  const route = 'POST /expedition/' + run.id
  if (run.members.length < 2 || w.chance(run.members.length < guild.members.length ? 0.65 : 0.25)) {
    const idle = guild.members.map(m => nameOf(w, m.playerId)).filter(who => who && !run.members.some(m => m.playerId === player(w, who)))
    const who = idle.length && w.chance(0.93) ? w.pick(idle) : w.pick(w.crew)
    if (w.chance(0.8)) await w.db.player.update({ where: { id: player(w, who) }, data: health(w, w.pick([40, 100, 100])) })
    if (w.chance(0.6)) await bank(w, who, w.pick([299, 300, 900, 9000, 9000]))
    await w.call('enlist', who, route + '/signup')
    return
  }
  const who = await crewOf(w, guild, ['leader', 'officer'])
  await lineUp(w, run.id)
  if (w.chance(guild.members.some(m => m.playerId === player(w, 'd')) ? 0.3 : 0.02)) return hire(w)
  if (w.chance(0.04)) return w.call('abandon', who, route + '/abandon')
  const own = reader(w, guild)
  if (own && w.chance(0.3)) {
    await w.db.guildExpedition.update({ where: { id: run.id }, data: { nextRoundAt: later(w, -1000) } })
    return w.call('window', own, 'GET /expedition/' + w.pick(['active', run.id]))
  }
  await w.call('start', who, route + '/force-start')
}

// Somebody whose look plays a due round on both servers.
const reader = (w, guild) => {
  const list = guild.members.map(m => nameOf(w, m.playerId)).filter(Boolean)
  return list.length ? w.pick(list) : null
}

async function advance(w, guild, run) {
  await lineUp(w, run.id)
  const route = '/expedition/' + run.id, room = run.roomDefinitions[run.currentRoom]
  const who = await crewOf(w, guild, ['leader', 'officer'])
  const fighter = nameOf(w, w.pick(run.members).playerId) ?? who
  const event = w.next()
  const down = run.roundNumber === 0 && run.members.find(m => m.isKnockedOut && nameOf(w, m.playerId))
  if (down && w.chance(0.4)) {
    const who = nameOf(w, down.playerId)
    if (w.chance(0.8)) await bank(w, who, w.pick([499, 500, 9000]))
    return w.call('revive', who, 'POST ' + route + '/recover')
  }
  if (event < 0.14) {
    const targetMobId = w.pick([null, 'nothing', ...room.mobs.map(m => m.id)])
    return w.call('aim', w.chance(0.95) ? fighter : w.pick(w.crew), 'PATCH ' + route + '/target', { targetMobId })
  }
  if (event < 0.24) return w.call('tend', fighter, 'PATCH ' + route + '/heal-target', { healTargetPlayerId: w.pick([null, w.missing, ...run.members.map(m => m.playerId)]) })
  if (event < (run.roundNumber ? 0.26 : 0.32)) {
    const mine = run.members.find(m => m.playerId === player(w, fighter))
    if (mine && w.chance(run.roundNumber ? 0.5 : 0.85)) await w.db.guildExpeditionMember.update({ where: { id: mine.id }, data: { isKnockedOut: true, currentHp: 0 } })
    if (w.chance(0.8)) await bank(w, fighter, w.pick([499, 500, 9000]))
    return w.call('revive', fighter, 'POST ' + route + '/recover')
  }
  if (event < (run.roundNumber ? 0.32 : 0.35)) return w.call('visit', w.pick(w.crew), 'GET ' + w.pick([route, '/expedition/active', '/expedition/history', '/expedition/cooldowns', '/bestiary/expeditions']))
  if (event < (run.roundNumber ? 0.325 : 0.355)) return w.call('abandon', who, 'POST ' + route + '/abandon')
  if (w.chance(0.15)) {
    for (const m of run.members) if (!m.isKnockedOut && w.chance(0.6)) await w.db.guildExpeditionMember.update({ where: { id: m.id }, data: { currentHp: w.pick([1, 4, 30]) } })
    await lineUp(w, run.id)
  }
  if (event < 0.55 && run.roundNumber === 0) {
    const roomDefinitions = structuredClone(run.roomDefinitions)
    for (const mob of roomDefinitions[run.currentRoom].mobs) if (mob.hp > 0) mob.hp = Math.min(mob.hp, w.pick([1, 20]))
    await w.db.guildExpedition.update({ where: { id: run.id }, data: { roomDefinitions } })
  }
  if (run.roundNumber === 0 ? event < 0.68 : event < 0.38) return w.call('sweep', who, 'POST ' + route + '/auto-resolve')
  if (event < 0.8) return w.call('strike', who, 'POST ' + route + '/force-round')
  const own = reader(w, guild)
  if (!own) return
  await w.db.guildExpedition.update({ where: { id: run.id }, data: { nextRoundAt: later(w, -w.pick([1, 60000])) } })
  await w.call('bell', own, 'GET ' + w.pick([route, '/expedition/active']))
}

async function spend(w) {
  const who = w.pick(w.crew)
  if (w.chance(0.5)) return w.call('tokens', who, 'GET ' + w.pick(['/expedition/shop', '/expedition/cooldowns', '/expedition/history', '/expedition/history?page=2&pageSize=1', '/bestiary/expeditions']))
  if (w.chance(0.7)) await w.db.player.update({ where: { id: player(w, who) }, data: { expeditionTokens: w.pick([59, 60, 200]), currentZoneId: w.zones[0] } })
  await w.call('buy', who, 'POST /expedition/shop/purchase', { itemId: w.pick(['vanguard_gloves', 'arcanist_head', 'sharpshooter_boots', 'vanguard_crown']) })
}

async function admin(w) {
  const who = w.chance(0.95) ? 'd' : w.pick(w.crew), [route, body] = w.pick([
    ['POST /admin/guild/treasury', { amount: w.pick([1, 5000, 150000, 0, -5, 10000001]) }],
    ['POST /admin/expedition/reset-cooldowns'],
    ['POST /admin/expedition/fill'],
    ['GET /admin/events/active'],
    ['GET /admin/events/templates'],
    ['POST /admin/events/spawn', { templateIndex: w.pick([0, 4, 6, 12, 17, 99, -1]), zoneId: w.pick([...w.zones.slice(0, 6), w.missing]), ...(w.chance(0.5) ? { durationHours: w.pick([1, 168, 0, 200]) } : {}) }],
  ])
  if (who === 'd' && route.endsWith('fill')) return hire(w)
  await w.call('office', who, route, body)
}

// Mostly somebody whose raid is under way.
async function raider(w) {
  const list = await w.db.guildExpeditionMember.findMany({ where: { expedition: { status: 'in_progress' } }, orderBy: { playerId: 'asc' }, select: { playerId: true } })
  const busy = list.map(m => nameOf(w, m.playerId)).filter(Boolean)
  return busy.length && w.chance(0.8) ? w.pick(busy) : w.pick(w.crew)
}

async function dress(w) {
  const who = await raider(w), slot = w.pick(['main_hand', 'main_hand', 'chest', 'head', 'legs', 'charm'])
  const worn = await w.db.playerEquipment.findUnique({ where: { playerId_slot: { playerId: player(w, who), slot } } })
  if (worn?.itemId && w.chance(0.4)) return w.call('undress', who, 'POST /equipment/unequip', { slot })
  const name = slot === 'main_hand' ? w.pick(['Tin Sword', 'Maple Longbow', 'Maple Staff']) : w.pick(w.armour.filter(t => t.slot === slot && !t.id.startsWith('achievement_'))).name
  const item = await give(w, who, name, 1, true)
  await w.call('dress', who, 'POST /equipment/equip', { itemId: item.id, slot })
}

// A room keeps the values of gear and character from its first round. Plans and potions count from the next round on.
async function retrain(w) {
  const who = await raider(w), playerId = player(w, who)
  if (w.chance(0.25)) return w.call('points', who, 'POST /player/attributes', { attribute: w.pick(['vitality', 'strength', 'dexterity', 'intelligence', 'luck', 'evasion']), points: w.pick([1, 2, 2, 5, 6]) })
  const [plan, other, ...more] = await w.db.combatTemplate.findMany({ where: { playerId }, orderBy: [{ isActive: 'desc' }, { name: 'asc' }, { id: 'asc' }] })
  if (other && w.chance(0.3)) return w.call('switch', who, `POST /templates/${other.id}/activate`)
  if (w.chance(0.5)) await give(w, who, w.pick(['Health Potion', 'Mana Potion', 'Stamina Potion', 'Cleansing Potion', 'Resist Potion', 'Elixir of Power']), w.between(1, 4))
  const own = w.pick([talents.melee, talents.ranged, talents.magic, support])
  const slots = Array.from({ length: w.between(1, 6) }, (_, i) => slot(w, own, i)).map(({ sortOrder, actionId, thenActionId, conditionType: type, ...rest }) =>
    ({ sortOrder, actionId, ...(type && { thenActionId, condition: { type, ...rest } }) }))
  await w.call('replan', who, plan && (more.length > 1 || w.chance(0.8)) ? 'PATCH /templates/' + plan.id : 'POST /templates', { name: 'Plan ' + w.between(10, 99), slots })
}

async function enter(w, who) {
  const email = who + '@example.invalid'
  const reply = await w.call('enter-' + who, null, 'POST /auth/register',
    { username: 'Traveller' + hand(who), email, password: 'Sample-Only-4567' }, { bind: who })
  w.people[who] = reply.player.id
}

async function prepare(w, who) {
  const build = w.pick(builds), id = player(w, who)
  const { accountId } = await w.db.player.update({ where: { id }, data: { characterLevel: build.level, characterXp: levelXp(build.level), attributes: build.attributes,
    gold: 20000, tutorialStep: -1, currentZoneId: w.zones[1], ...health(w, 100), currentStamina: w.between(0, 139), lastStaminaRegenAt: since(w),
    currentMana: w.between(0, 110), lastManaRegenAt: since(w) } })
  await w.db.account.update({ where: { id: accountId }, data: { isPremium: w.chance(0.4), premiumExpiresAt: later(w, w.pick([-hour, hour, 99 * hour])) } })
  for (const [i, { id: shopItemId, buffType, buffValue: bonusValue, buffUses }] of w.scrolls.entries())
    if (w.chance(0.25)) await w.db.playerBuff.create({ data: { playerId: id, shopItemId, buffType, bonusValue, remainingUses: w.pick([1, 2, buffUses]), createdAt: later(w, -i * 1000) } })
  await w.db.playerSkill.updateMany({ where: { playerId: id }, data: { level: build.skill, xp: levelXp(build.skill) } })
  await bank(w, who, 10000)
  if (build.weapon) {
    const weapon = await give(w, who, build.weapon, 1, true)
    await w.db.playerEquipment.update({ where: { playerId_slot: { playerId: id, slot: 'main_hand' } }, data: { itemId: weapon.id } })
  }
  for (const slot of new Set(w.armour.map(t => t.slot))) {
    if (w.chance(0.5)) continue
    const template = w.pick(w.armour.filter(t => t.slot === slot)), { id: templateId, maxDurability } = template
    const { id: itemId } = await w.db.item.create({ data: { ownerId: id, templateId, maxDurability, currentDurability: w.pick([maxDurability, maxDurability, 3, 0.4, 0]), ...rolled(w, template) } })
    await w.db.playerEquipment.update({ where: { playerId_slot: { playerId: id, slot } }, data: { itemId } })
  }
  for (const name of ['Health Potion', 'Mana Potion', 'Stamina Potion', 'Cleansing Potion', 'Resist Potion', 'Elixir of Power', 'Minor Health Potion'])
    if (w.chance(0.6)) await give(w, who, name, w.between(1, 6))
  // Quests count the same deeds as the contracts of a guild.
  for (const [questKey, targetValue] of quests) if (w.chance(0.3)) await w.db.playerQuest.create({ data: { playerId: id, questKey, targetValue,
    cadence: questKey.startsWith('weekly') ? 'weekly' : 'daily', rewardAmount: 5, assignedAt: w.now, expiresAt: later(w, 24 * hour) } })
  if (who === w.packer) for (let i = 0; i < 24; i++) await give(w, who, 'Tin Sword', 1)
  // Everybody knows every action. The original's log of a raid has no name for an action that the first fighter lacks.
  const learned = await w.db.skillPointAllocation.findUnique({ where: { playerId: id } })
  if (learned) await w.db.skillPointAllocation.update({ where: { playerId: id }, data: { allocations: everyTalent } })
  else await w.db.skillPointAllocation.create({ data: { playerId: id, allocations: everyTalent } })
  if (w.chance(0.15)) return
  const skill = build.weapon ? { S: 'magic', B: 'ranged', W: 'ranged', O: 'ranged', C: 'magic' }[build.weapon[0]] ?? 'melee' : 'melee'
  const own = w.chance(0.3) ? support : talents[skill]
  await w.db.combatTemplate.updateMany({ where: { playerId: id }, data: { isActive: false } })
  await w.db.combatTemplate.create({ data: { playerId: id, name: 'Plan', isActive: true,
    slots: { create: Array.from({ length: w.between(1, 6) }, (_, i) => slot(w, own, i)) } } })
}

async function setup(w) {
  w.people = Object.fromEntries(Object.entries(w.users).map(([who, { id }]) => [who, id]))
  w.crew = ['a', 'b', 'c', 'd']
  w.zones = (await w.db.zone.findMany({ orderBy: { id: 'asc' } })).map(z => z.id)
  w.armour = await w.db.itemTemplate.findMany({ where: { itemType: 'armor', slot: { notIn: ['main_hand', 'off_hand'] } }, orderBy: { id: 'asc' } })
  for (const [name, slot] of [['Vanguard Gauntlets', 'gloves'], ['Sharpshooter Treads', 'boots']])
    await w.db.itemTemplate.create({ data: { name, itemType: 'armor', slot, baseStats: { armor: 8, health: 20 }, maxDurability: 120 } })
  w.bosses = (await w.db.mobTemplate.findMany({ where: { isBoss: true }, orderBy: { id: 'asc' } })).map(m => m.id)
  for (const who of [...'efg'].slice(0, w.between(1, 3))) {
    await enter(w, who)
    w.crew.push(who)
  }
  w.spoken = 0
  const { findRecipeByResult } = itemFixtures(w.db)
  w.plank = await findRecipeByResult('Oak Plank')
  w.gear = []
  for (const name of ['Wooden Sword', 'Copper Helm', 'Silk Robe', 'Tin Plate Greaves', 'Iron Boots']) w.gear.push(await findRecipeByResult(name))
  w.scrolls = await w.db.shopItem.findMany({ where: { buffType: { not: null } }, orderBy: { sortOrder: 'asc' } })
  w.reroll = await w.db.shopItem.findFirstOrThrow({ where: { key: 'guild_contract_reroll' } })
  w.packer = w.pick([null, ...w.crew])
  for (const who of w.crew) await prepare(w, who)
  const [first, second, ...rest] = w.crew.toSorted(() => w.next() - 0.5)
  for (const [leader, name, tag, share] of [[first, 'First Watch', 'FW', 0.6], [second, 'Second Watch', 'SW', 0.5]]) {
    const others = rest.splice(0, Math.round(share * (w.crew.length - 2)))
    const home = tag === 'FW', level = w.pick(home ? [1, 4, 10, 25] : [1, 1, 4, 10])
    const { id } = await w.db.guild.create({ data: { name, tag, leaderId: player(w, leader), treasuryTurns: w.pick([0, 60000, 210000]), taxRate: w.pick([0, 5, 20]),
      recruitmentMode: w.pick(['open', 'request_to_join', 'closed']), level, ...(home && level > 9 && w.chance(0.7) ? { specialization: w.pick(['warfare', 'industry', 'discovery']) } : {}),
      members: { create: [{ playerId: player(w, leader), role: 'leader' }, ...others.map((who, i) => ({ playerId: player(w, who), role: i ? 'member' : 'officer' }))] } } })
    if (!home) continue
    w.home = id
    for (const upgradeType of upgrades.slice(0, 5)) if (w.chance(0.3)) await w.db.guildUpgrade.create({ data: { guildId: id, upgradeType, tier: w.pick([1, 10, 25]),
      activatedAt: later(w, -hour), activatedBy: player(w, leader), expiresAt: later(w, w.pick([-hour, hour])) } })
  }
}

const moves = [
  [2, found], [3, look], [2.5, settings], [4, join], [3, answer], [3, rank], [3, leave], [2.5, upgrade], [4, project], [1, special],
  [2, contracts], [3, work], [6, toil], [1, talk], [2.5, stash], [1, spend], [1, admin], [1.5, dress], [2.5, retrain], [1, w => glance(w)], [16, boss], [30, raid],
]

// Half the steps of the other walks, because the log of a raid is long.
export const guild = seed => walk({ seed, steps: 150, setup, moves })
