// Numbers and rows that somebody changes in the shared tables while both sites play. Rules: realm/online/NUMBERS.md
import { after, both, check, forget, guild, one, page, place, player, sql, tune, wait } from '../world.mjs'

const AMBUSH = 'EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN'
const LEVEL = 'EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.1'
const [ARMOR, WEAPON] = ['ARMOR', 'WEAPON'].map(kind => `EQUIPMENT_CONSTANTS.${kind}_ATTRIBUTE_PER_LEVEL`)
const SETS = { VANGUARD_MAX_HP: 10, SHARPSHOOTER_CRIT_CHANCE: 10, SHARPSHOOTER_DOUBLE_HIT: 15, ARCANIST_MANA_REGEN: 15, ARCANIST_HEAL_SPLASH: 30 }
// The scene `costs` changes these.
const COSTS = {
  EXPLORATION: { AMBUSH_CHANCE_PER_TURN: 0.005, ENCOUNTER_SITE_CHANCE_PER_TURN: 0.0015, RESOURCE_NODE_CHANCE: 0.0005, HIDDEN_CACHE_CHANCE: 0.0002,
    SCENE_CHANCE_PER_TURN: 0, TRAVEL_SCENE_CHANCE_PER_TURN: 0 },
  COMBAT: { ENCOUNTER_TURN_COST: 50 }, GATHERING: { BASE_TURN_COST: 30 }, WORLD_EVENT: { BOSS_SIGNUP_TURN_COST: 200 }, EXPEDITION: { SIGNUP_TURN_COST: 300 },
  SPAR: { TURN_COST: 200 }, PVP: { SCOUT_TURN_COST: 100, CHALLENGE_TURN_COST: 500, REVENGE_TURN_COST: 250, K_FACTOR: 32 },
}
// Nobody changes these here. With the values of the original the later attributes and the jewellery sets do nothing.
const STATS = {
  HP: { HP_PER_VITALITY: 5, HP_PER_LEVEL: 0, REST_HEAL_SHARE: 0 }, COMBAT: { GLANCING_BLOW_DAMAGE: 1 },
  CHARACTER: { CRIT_CHANCE_PER_LUCK: 0, PROFESSION_LUCK_PER_LUCK: 0, STAMINA_AND_MANA_PER_SPIRIT: 0, REGEN_PER_SPIRIT: 0,
    DOUBLE_HIT_CHANCE_PER_SPEED: 0, INITIATIVE_PER_SPEED: 0, FIND_BONUS_PER_PERCEPTION: 0, MAX_FIND_BONUS: 0.6 },
  WORLD_EVENT: { BOSS_ATTACKS_CAN_MISS: 0, BOSS_DAMAGE_MULTIPLIER: 1 },
  JEWELLERY_SET: Object.fromEntries(['MIGHT', 'STONE', 'WIND', 'FORTUNE'].flatMap(name => [[`${name}_SMALL_BONUS`, 0], [`${name}_BIG_BONUS`, 0]])),
}
const named = groups => Object.entries(groups).flatMap(([group, numbers]) =>
  Object.entries(numbers).map(([name, value]) => [`${group}_CONSTANTS.${name}`, value]))
const ORIGINAL = { [AMBUSH]: 0.04, [LEVEL]: 10, [LEVEL.replace('.1', '.2')]: 16, [LEVEL.replace('.1', '.3')]: 23, [ARMOR]: 0, [WEAPON]: 0,
  ...Object.fromEntries(Object.entries(SETS).map(([name, value]) => [`EXPEDITION_SET_CONSTANTS.${name}_PERCENT`, value])),
  ...Object.fromEntries([...named(COSTS), ...named(STATS)]) }
const JOURNEYS = 10
// So often each hero puts plate on and loses the points for it in the same moment.
const ROUNDS = 6

const text = value => JSON.stringify(value)
const shows = (pages, numbers) => pages.every(page => text(Object.keys(page ?? {})) === '["numbers"]' &&
  text(Object.entries(page.numbers).sort()) === text(Object.entries({ ...ORIGINAL, ...numbers }).sort()))
const monsters = change => sql(`UPDATE mob_templates SET ${change} WHERE is_expedition_mob AND season_id IS NULL`)
const kinds = values => [...new Set(values)].sort()

export default async function () {
  const start = await both(page)
  check('both sites show the numbers of the original, without a session and without the revision', shows(start, {}), start)

  const refused = []
  for (const [key, value] of [[AMBUSH, '0.16'], [AMBUSH, '-0.01'], [AMBUSH, 'NaN'], [LEVEL, '10.5'], [LEVEL, '0'], [LEVEL, '96']])
    refused.push(await sql(`UPDATE game_numbers SET value='${value}' WHERE key=$1`, key).then(() => 'taken', err => /game_numbers_value_allowed/.test(String(err))))
  check('the table refuses numbers outside its limits', refused.every(answer => answer === true), refused)

  // A traveller for each site. No monster of Forest Edge ever stops them.
  const walkers = { a: await player('a', { name: 'Walker', level: 60, turns: 60000 }), b: await player('b', { name: 'Walker', level: 60, turns: 60000 }) }
  const [forest, town] = [await place('Forest Edge'), await place('Millbrook')]
  const journeys = () => both(async site => {
    const me = walkers[site], seen = { ambushes: 0, costs: [] }
    for (let i = 0; i < JOURNEYS; i++) {
      await sql('UPDATE players SET current_zone_id=$2, last_travelled_from_zone_id=NULL, current_hp=5000 WHERE id=$1', me.id, forest)
      await forget(me.id)
      const { status, json } = await me.ask(site, 'POST', '/zones/travel', { zoneId: town })
      if (status !== 200 || json.breadcrumbReturn || json.aborted) throw Error(`journey: ${status} ${text(json).slice(0, 300)}`)
      seen.ambushes += json.events.filter(event => event.type.startsWith('ambush')).length
      seen.costs.push(json.travelCost)
    }
    return { ...seen, costs: kinds(seen.costs) }
  })

  // A guild whose members are just below and just at the level that comes later.
  const people = [await player('a', { name: 'Leader', level: 60, turns: 60000 })]
  for (const [i, level] of [14, 14, 15, 15, 9, 10].entries()) people.push(await player(i % 2 ? 'b' : 'a', { name: 'Member', level, turns: 60000 }))
  const [leader, ...members] = people, home = await guild(people)

  const mobs = async id => (await one('SELECT room_definitions rooms FROM guild_expeditions WHERE id=$1', id)).rooms.flatMap(room => room.mobs)
  const healths = list => kinds(list.map(mob => mob.maxHp))
  // One raid at a time, so an older one goes.
  const launch = async site => {
    await sql('DELETE FROM guild_expeditions WHERE guild_id=$1', home)
    await sql('DELETE FROM expedition_cooldowns WHERE player_id = ANY($1)', people.map(me => me.id))
    const { status, json } = await leader.ask(site, 'POST', '/expedition/launch', { tier: 1 })
    const id = json?.expedition?.id
    if (!id) throw Error(`no raid: ${status} ${text(json)}`)
    return { id, mobs: await mobs(id) }
  }
  const order = async (site, id, what) => {
    const { status, json } = await leader.ask(site, 'POST', `/expedition/${id}/${what}`, {})
    if (status !== 200) throw Error(`${what}: ${status} ${text(json)}`)
  }
  const signup = async (site, id, me) => {
    const { status, json } = await me.ask(site, 'POST', `/expedition/${id}/signup`, {})
    return status < 300 ? 'in' : `${status} ${json?.error?.code} ${json?.error?.message}`
  }
  const low = level => `400 LEVEL_TOO_LOW Character level ${level} required for tier 1`

  // Heroes with the best plate, sword and shield. In the original nobody needs points for them.
  const heroes = []
  for (let i = 0; i < 10; i++) heroes.push(await player(i % 2 ? 'b' : 'a', { name: 'Hero', level: 60 }))
  const everybody = heroes.map(me => me.id), [first, second] = heroes
  const best = {}
  for (const [slot, kind] of [['chest', 'heavy'], ['main_hand', 'melee'], ['off_hand', 'heavy']]) {
    best[slot] = await one(`SELECT id, required_level level FROM item_templates WHERE season_id IS NULL AND slot=$1 AND coalesce(required_skill, weight_class)=$2
      ORDER BY required_level DESC, id LIMIT 1`, slot, kind)
    for (const me of heroes) (me.gear ??= {})[slot] = (await one(`INSERT INTO items (id, template_id, owner_id, rarity, quantity) VALUES (gen_random_uuid(), $1, $2, 'common', 1) RETURNING id`, best[slot].id, me.id)).id
  }
  await sql(`INSERT INTO player_quest_state (id, player_id, last_daily_reset, last_weekly_reset, quest_tokens) SELECT gen_random_uuid(), id, now(), now(), 40 FROM players WHERE id = ANY($1)
    ON CONFLICT (player_id) DO UPDATE SET quest_tokens=40`, everybody)
  const { id: scroll } = await one("SELECT id FROM shop_items WHERE key='attribute_reset_scroll'")
  const points = (people, spent) => sql('UPDATE players SET attributes=$2::jsonb WHERE id = ANY($1)', people.map(me => me.id), text(spent))
  const wear = async (site, me, slot) => {
    const { status, json } = await me.ask(site, 'POST', '/equipment/equip', { itemId: me.gear[slot], slot })
    return status === 200 ? 'on' : `${status} ${json?.error?.code} ${json?.error?.message}`
  }
  const worn = me => both(async site => (await me.ask(site, 'GET', '/player/equipment')).json.equipment.filter(place => place.itemId).map(place => place.slot).sort().join())
  const read = (site, me) => me.ask(site, 'POST', `/shop/purchase/${scroll}`, {})
  const free = []
  for (const site of ['a', 'b']) for (const slot in best) free.push(await wear(site, first, slot))

  // The TypeScript server keeps these lists for 24 hours, so each site gets them once before the change.
  const lists = () => both(async site => {
    const zones = await leader.ask(site, 'GET', '/zones'), recipes = await leader.ask(site, 'GET', '/crafting/recipes')
    return [zones.json.zones.find(zone => zone.id === forest)?.travelCost, kinds(recipes.json.recipes.map(recipe => recipe.turnCost))]
  })
  const [oldLists, oldRoads] = [await lists(), await journeys()]
  await launch('b')
  const raid = await launch('a')

  const quiet = await after(async () => {
    await tune(AMBUSH, 0)
    await tune(LEVEL, 15)
    await tune(ARMOR, 0.75)
    await tune(WEAPON, 0.5)
    await monsters('hp=777')
    await sql('UPDATE zones SET travel_cost=60 WHERE id=$1', forest)
    await sql('UPDATE crafting_recipes SET turn_cost=77')
  })
  check('new numbers count on both sites within ten seconds', shows(quiet, { [AMBUSH]: 0, [LEVEL]: 15, [ARMOR]: 0.75, [WEAPON]: 0.5 }), quiet)

  const [plate, sword] = [Math.floor(best.chest.level * 0.75), Math.floor(best.main_hand.level * 0.5)]
  const weak = needed => `400 INSUFFICIENT_ATTRIBUTE Insufficient strength to equip item (requires ${needed})`
  const tries = []
  for (const site of ['a', 'b']) for (const strength of [sword - 1, sword, plate - 1, plate]) {
    await points([second], { strength, dexterity: 99, intelligence: 99 })
    tries.push(await wear(site, second, 'main_hand'), await wear(site, second, 'chest'), await wear(site, second, 'off_hand'))
  }
  const wanted = [weak(sword), weak(plate), 'on', 'on', weak(plate), 'on', 'on', weak(plate), 'on', 'on', 'on', 'on']
  check('gear asks for its points on both sites', free.every(answer => answer === 'on') && text(tries) === text([...wanted, ...wanted]), [free, tries])
  const stays = await worn(first)
  check('whoever wears a piece keeps it', stays.every(list => list === 'chest,main_hand,off_hand'), stays)

  const scrolls = []
  for (const [site, me] of [['a', first], ['b', second]]) {
    await points([me], { strength: 90 })
    const before = await worn(me), { status, json } = await read(site, me)
    scrolls.push([before, status, json?.effect, await worn(me)])
  }
  check('an Attribute Reset Scroll takes off what asks for points, and both sites see it', scrolls.every(([before, status, effect, after]) =>
    before[0] === 'chest,main_hand,off_hand' && status === 200 && effect.refundedPoints === 90 && text(after) === '["off_hand","off_hand"]'), scrolls)

  const undress = () => sql('UPDATE player_equipment SET item_id=NULL WHERE player_id = ANY($1)', everybody)
  // Putting plate on at one site and using the scroll at the other. One of them starts later. The pause grows with the
  // rounds, so both orders happen on a busy computer too.
  const orders = {}
  let kept = 0
  for (let round = 0; round < ROUNDS; round++) {
    await points(heroes, { strength: plate })
    await undress()
    await sql('DELETE FROM player_shop_purchases WHERE player_id = ANY($1)', everybody)
    await sql('UPDATE player_quest_state SET quest_tokens=40 WHERE player_id = ANY($1)', everybody)
    const [here, there] = round % 2 ? ['a', 'b'] : ['b', 'a']
    await Promise.all(heroes.map(async (me, i) => {
      const late = 3 * (round + 1) * (i - 4.5), [put, reset] = await Promise.all([
        wait(Math.max(0, -late)).then(() => wear(here, me, 'chest')), wait(Math.max(0, late)).then(() => read(there, me))])
      const order = `${put} / ${reset.status}`
      orders[order] = (orders[order] ?? 0) + 1
    }))
    kept += (await sql('SELECT slot FROM player_equipment WHERE player_id = ANY($1) AND item_id IS NOT NULL', everybody)).length
  }
  check('nobody keeps plate without strength, whichever site is first', kept === 0 && text(Object.keys(orders).sort()) === text([`${weak(plate)} / 200`, 'on / 200']), [orders, kept])

  // The points for plate, spent on strength at one site and on intelligence at the other, while the plate goes on.
  const spent = {}
  let [on, weaker] = [0, 0]
  for (let round = 0; round < ROUNDS; round++) {
    await sql(`UPDATE players SET attributes='{"strength":0}', attribute_points=$2 WHERE id = ANY($1)`, everybody, plate)
    await undress()
    const [here, there] = round % 2 ? ['a', 'b'] : ['b', 'a']
    const spend = (site, me, attribute) => me.ask(site, 'POST', '/player/attributes', { attribute, points: plate })
    await Promise.all(heroes.map(async (me, i) => {
      const wishes = [[here, 'strength'], [there, 'intelligence']]
      if (i % 2) wishes.reverse()
      const answers = await Promise.all([...wishes.map(([site, attribute]) => spend(site, me, attribute)), wait(2 * i).then(() => wear(there, me, 'chest'))])
      const statuses = answers.slice(0, 2).map(answer => answer.status).sort().join(' and ')
      spent[statuses] = (spent[statuses] ?? 0) + 1
    }))
    for (const { attributes } of await sql('SELECT attributes FROM players WHERE id IN (SELECT player_id FROM player_equipment WHERE item_id IS NOT NULL AND player_id = ANY($1))', everybody)) {
      on++
      if (attributes.strength < plate) weaker++
    }
  }
  check('the same points never count twice, whichever site is first', text(Object.keys(spent)) === '["200 and 400"]' && on > 0 && on < ROUNDS * heroes.length && !weaker, [spent, on, weaker])

  const none = await journeys()
  check('no road has an ambush at chance 0, and a new travel cost counts', none.every(seen => seen.ambushes === 0 && text(seen.costs) === '[60]'), [oldRoads, none])
  const newLists = await lists()
  check('changed places and recipes take the place of the kept ones', newLists.every(list => text(list) === '[60,[77]]') && oldLists.every(list => list[0] === 50 && text(list[1]) !== '[77]'), [oldLists, newLists])
  const answers = []
  for (const me of members.slice(0, 4)) for (const site of ['a', 'b']) answers.push(await signup(site, raid.id, me))
  check('a new raid level counts at sign-up on both sites', answers.slice(0, 4).every(answer => answer === low(15)) &&
    [4, 6].every(i => answers[i] === 'in' && answers[i + 1].includes('ALREADY_SIGNED_UP')), answers)
  check('a raid that has begun keeps its monsters', text(await mobs(raid.id)) === text(raid.mobs), healths(raid.mobs))
  const fresh = [await launch('a'), await launch('b')]
  check('changed rows of monsters count in the next raid', fresh.every(({ mobs }) => text(healths(mobs)) === '[777]'), fresh.map(({ mobs }) => healths(mobs)))
  const lost = fresh[1].id
  for (const me of members.slice(2, 4)) await signup('b', lost, me)

  // A season with rows of its own only for the last monster of each raid. Those four have a `the` in their names.
  const { id: season } = await one("INSERT INTO seasons (id, name, status, starts_at, ends_at) VALUES (gen_random_uuid(), 'Numbers', 'active', now(), now()+interval '1 day') RETURNING id")
  const columns = (await sql("SELECT column_name c FROM information_schema.columns WHERE table_name='mob_templates' AND table_schema='public'")).map(row => `"${row.c}"`)
  const values = columns.map(c => ({ '"id"': 'gen_random_uuid()', '"season_id"': `'${season}'`, '"hp"': '555' })[c] ?? c)
  const wild = await after(async () => {
    await tune(AMBUSH, 0.15)
    await tune(LEVEL, 50)
    await sql(`INSERT INTO mob_templates (${columns}) SELECT ${values} FROM mob_templates WHERE is_expedition_mob AND season_id IS NULL AND name ~* 'the '`)
    await monsters('hp=888')
  })
  // 600 turns at 0.15 are 90 ambushes, give or take 9. Four of those steps are more than chance does.
  const many = await journeys()
  check('the highest chance counts on both sites', shows(wild, { [AMBUSH]: 0.15, [LEVEL]: 50, [ARMOR]: 0.75, [WEAPON]: 0.5 }) && many.every(({ ambushes }) => ambushes > 54 && ambushes < 126), [wild, many])
  const party = await one('SELECT count(*)::int n FROM guild_expedition_members WHERE expedition_id=$1', lost)
  // A wipe on each site. Marked monsters show whether the next attempt gets new ones. It also needs a new party.
  const attempts = []
  for (const site of ['a', 'b']) {
    if (site === 'b') await signup(site, lost, leader)
    await order(site, lost, 'force-start')
    await sql(`UPDATE guild_expeditions SET room_definitions=regexp_replace(room_definitions::text, '"maxHp": \\d+', '"maxHp": 1', 'g')::jsonb WHERE id=$1`, lost)
    await sql('UPDATE guild_expedition_members SET current_hp=0 WHERE expedition_id=$1', lost)
    await order(site, lost, 'force-round')
    attempts.push([await one('SELECT status, wipe_count wipes FROM guild_expeditions WHERE id=$1', lost), healths(await mobs(lost))])
  }
  check('whoever has signed up stays on the list', party.n === 2, party)
  check('the attempt after a wipe meets monsters of the changed rows, and never those of a season', attempts.every(([now, list], i) =>
    now.status === 'recruiting' && now.wipes === i + 1 && text(list) === '[888]'), attempts)

  await sql('UPDATE guilds SET season_id=$2 WHERE id=$1', home, season)
  const mixed = [await launch('a'), await launch('b')]
  check('a guild of a season meets the monsters of its season, and the permanent ones where the season has none', mixed.every(({ mobs }) =>
    mobs.length > 1 && mobs.every((mob, i) => mob.maxHp === (i === mobs.length - 1 ? 555 : 888))), mixed.map(({ mobs }) => mobs.map(mob => [mob.name, mob.maxHp]).slice(-3)))
  await sql('UPDATE guilds SET season_id=NULL WHERE id=$1', home)

  // A number that the page does not allow, whatever the row's own limits say, one that is gone, and a key that nobody knows.
  const broken = await after(async () => {
    await sql('UPDATE game_numbers SET highest=1, value=0.5 WHERE key=$1', AMBUSH)
    await sql('DELETE FROM game_numbers WHERE key = ANY($1)', [LEVEL, ARMOR, WEAPON])
    await sql("INSERT INTO game_numbers VALUES ('SOMETHING_NEW', 7, 0, 9, true, 'A key that no server knows')")
    await monsters('hp=500, defence=1000000, magic_defence=1000000, evasion=0, accuracy=1, damage_min=1, damage_max=1')
  })
  // 600 turns at 0.04 are 24 ambushes, give or take 5.
  const usual = await journeys()
  check('the original number stands in for a forbidden and for a missing one', shows(broken, {}) && usual.every(({ ambushes }) => ambushes > 4 && ambushes < 44), [broken, usual])
  const hard = await launch('a'), late = []
  for (const me of members.slice(4)) for (const site of ['a', 'b']) late.push(await signup(site, hard.id, me))
  check('the original level counts again', late[0] === low(10) && late[1] === low(10) && late[2] === 'in', late)
  await signup('b', hard.id, members[3])
  await order('a', hard.id, 'force-start')
  const hits = []
  for (const site of ['a', 'b', 'a', 'b']) {
    await order(site, hard.id, 'force-round')
    const { attacks } = await one("SELECT round_summaries->-1->'phases'->'playerAttacks' attacks FROM guild_expeditions WHERE id=$1", hard.id)
    hits.push(attacks.filter(attack => attack.hit).map(attack => attack.totalDamage))
  }
  check('a raid is fought with the armour of the changed rows on both sites', hits.flat().length > 1 && hits.flat().every(damage => damage === 1), hits)
}
