// The better balanced version is put in place and taken back while both sites play. Its page: online/balance/README.md
import { OLDEST, both, check, during, forget, guild, one, order, page, place, player, sql, until, wait } from '../world.mjs'

const FIGHTS = 3
const NEW_CHANCE = 0.0008
// Percent of the original's health and damage for the monsters of each raid. Those of the Corrupted Grove stay as they are.
const RAIDS = { wolf_pack: [85, 100], spider_nest: [70, 90], bandit_camp: [75, 100] }

const text = value => JSON.stringify(value)
const part = (value, percent) => Math.max(1, Math.floor((value * percent + 50) / 100))
const good = ({ status, json }, what) => {
  if (status >= 300) throw Error(`${what}: ${status} ${text(json)?.slice(0, 300)}`)
  return json
}
/** What the database says to `balanced.sql`, without the place in the file. */
const refusal = () => order('balanced apply').then(() => 'nothing', error => error.message.replace(/ CONTEXT: .*/, ''))
const REFUSED = 'balanced apply: refused ERROR: P0001: Nothing was changed. Rows without the original values: '
const TAKE_BACK = ' HINT: original.sql gives them the original values and discards what somebody chose.'

/** Everything that the two files can change, except in one season. */
const state = async (except = '') => (await one(`SELECT md5(string_agg(line, ' ' ORDER BY line)) sum FROM (
    SELECT to_jsonb(i)::text line FROM item_templates i WHERE season_id IS DISTINCT FROM $1
    UNION ALL SELECT to_jsonb(m)::text FROM mob_templates m WHERE season_id IS DISTINCT FROM $1
    UNION ALL SELECT to_jsonb(d)::text FROM drop_tables d JOIN mob_templates m ON m.id=d.mob_template_id WHERE m.season_id IS DISTINCT FROM $1
    UNION ALL SELECT to_jsonb(n)::text FROM game_numbers n WHERE key<>'STATIC_DATA_REVISION') all_rows`, except)).sum
/** Rows of a season with other values than the permanent world, and the number of its new loot rows. */
const season = id => one(`SELECT
    (SELECT count(*)::int FROM item_templates s JOIN item_templates p ON p.name=s.name AND p.tier=s.tier AND p.season_id IS NULL
      WHERE s.season_id=$1 AND s.base_stats<>p.base_stats) items,
    (SELECT count(*)::int FROM mob_templates s JOIN mob_templates p ON p.name=s.name AND p.is_expedition_mob=s.is_expedition_mob AND p.level=s.level AND p.season_id IS NULL
      WHERE s.season_id=$1 AND (s.hp,s.damage_min,s.damage_max)<>(p.hp,p.damage_min,p.damage_max)) monsters,
    (SELECT count(*)::int FROM drop_tables d JOIN mob_templates m ON m.id=d.mob_template_id WHERE m.season_id=$1 AND d.drop_chance=${NEW_CHANCE}) loot`, id)

const told = ({ status, json }, word) => status < 300 ? word : `${status} ${json?.error?.code} ${json?.error?.message}`

const opened = [], guilds = []
/** The next scene finds the values, the seasons and the raids as they were, whatever happens here.
    What belongs to the zones, monsters and items of a season goes with them. */
export default () => play().finally(async () => {
  try {
    await sql('DELETE FROM guild_expeditions WHERE guild_id = ANY($1)', guilds)
    for (const id of opened) for (const rows of ['crafting_recipes WHERE season_id=$1', 'mob_templates WHERE season_id=$1',
      'world_events WHERE zone_id IN (SELECT id FROM zones WHERE season_id=$1)', 'zones WHERE season_id=$1', 'item_templates WHERE season_id=$1',
      'seasons WHERE id=$1']) await sql('DELETE FROM ' + rows, id)
  } finally {
    await order('original apply')
  }
})

async function play() {
  const admin = await player('a', { name: 'Keeper', level: 60, role: 'admin' })
  const day = n => new Date(Date.now() + n * 86_400_000).toISOString()
  const open = async (site, name) => {
    const { season } = good(await admin.ask(site, 'POST', '/admin/seasons', { name, startsAt: day(-1), endsAt: day(30) }), 'season')
    opened.push(season.id)
    good(await admin.ask(site, 'POST', `/admin/seasons/${season.id}/bootstrap`, {}), 'bootstrap')
    return season.id
  }
  const early = await open('a', 'Early')

  // A hero for each site who owns a changed breastplate, wears changed greaves and fights the weakest ordinary monster of Forest Edge.
  const forest = await place('Forest Edge')
  const prey = await one(`SELECT id, name FROM mob_templates WHERE zone_id=$1 AND season_id IS NULL AND NOT is_boss AND NOT is_expedition_mob ORDER BY level, name LIMIT 1`, forest)
  const heroes = { a: await player('a', { name: 'Hunter', level: 60, turns: 60000 }), b: await player('b', { name: 'Hunter', level: 60, turns: 60000 }) }
  for (const { id } of Object.values(heroes)) {
    await sql('UPDATE players SET current_zone_id=$2 WHERE id=$1', id, forest)
    await sql(`INSERT INTO items (id, owner_id, template_id, rarity, current_durability, max_durability)
      SELECT gen_random_uuid(), $1, id, 'common', max_durability, max_durability FROM item_templates
      WHERE name IN ('Iron Breastplate', 'Iron Greaves') AND season_id IS NULL`, id)
    await forget(id)
  }
  // The heroes have no strength. In the balanced version these pieces of level 12 ask for nine points.
  const dress = (name, slot) => both(async site => {
    const { id } = await one('SELECT i.id FROM items i JOIN item_templates t ON t.id=i.template_id WHERE i.owner_id=$1 AND t.name=$2', heroes[site].id, name)
    return told(await heroes[site].ask(site, 'POST', '/equipment/equip', { itemId: id, slot }), 'on')
  })
  if (text(await dress('Iron Greaves', 'legs')) !== text(['on', 'on'])) throw Error('greaves')
  const fight = async site => {
    const me = heroes[site]
    await sql('UPDATE players SET current_hp=100, is_recovering=false, last_hp_regen_at=now() WHERE id=$1', me.id)
    return me.ask(site, 'POST', '/combat/start', { zoneId: forest, mobTemplateId: prey.id })
  }

  // A guild with two members just below and two at the new level.
  const people = [await player('a', { name: 'Leader', level: 60, turns: 60000 })]
  for (const [i, level] of [14, 14, 15, 15].entries()) people.push(await player(i % 2 ? 'b' : 'a', { name: 'Member', level, turns: 60000 }))
  const [leader, ...members] = people, home = await guild(people)
  guilds.push(home)
  const raid = async site => {
    await sql('DELETE FROM guild_expeditions WHERE guild_id=$1', home)
    await sql('DELETE FROM expedition_cooldowns WHERE player_id = ANY($1)', people.map(me => me.id))
    const { expedition: { id } } = good(await leader.ask(site, 'POST', '/expedition/launch', { tier: 1 }), 'raid')
    const { theme, rooms } = await one('SELECT theme_id theme, room_definitions rooms FROM guild_expeditions WHERE id=$1', id)
    return { id, theme, mobs: rooms.flatMap(room => room.mobs) }
  }
  // The server picks the theme of a raid by chance.
  const changedRaid = async site => {
    for (let i = 0; i < 40; i++) {
      const found = await raid(site)
      if (RAIDS[found.theme]) return found
    }
    throw Error('only raids whose monsters stay as they are')
  }
  const signup = async (site, id, me) => told(await me.ask(site, 'POST', `/expedition/${id}/signup`, {}), 'in')

  // What both sites show: the numbers, the breastplate in the hero's backpack, the health in greaves and one item of each set.
  // A TypeScript server remembers the sum of worn gear for up to ten minutes. Here it has to read it again.
  const look = () => both(async site => {
    const { numbers } = await page(site)
    const { items } = good(await heroes[site].ask(site, 'GET', '/inventory'), 'inventory')
    await forget(heroes[site].id)
    const { maxHp: health } = good(await heroes[site].ask(site, 'GET', '/hp'), 'health')
    const shop = good(await leader.ask(site, 'GET', '/expedition/shop'), 'shop').items
    const stats = Object.entries(items.find(item => item.template.name === 'Iron Breastplate').template.baseStats).sort()
    return { road: numbers['EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN'], level: numbers['EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.1'],
      asks: [numbers['EQUIPMENT_CONSTANTS.ARMOR_ATTRIBUTE_PER_LEVEL'], numbers['EQUIPMENT_CONSTANTS.WEAPON_ATTRIBUTE_PER_LEVEL']],
      plate: Object.fromEntries(stats), health, pieces: shop.length, chests: shop.filter(item => item.slot === 'chest').map(item => Object.entries(item.stats).sort()) }
  })
  const same = (seen, expected) => seen.every(one => text(one) === text(expected))
  const ORIGINAL = { road: 0.04, level: 10, asks: [0, 0], plate: { armor: 13 }, health: 104, pieces: 15, chests: [
    [['armor', 18], ['health', 50]], [['accuracy', 12], ['critChance', 0.05], ['critDamage', 0.08]], [['magicDefence', 16], ['magicPower', 10]]] }
  const BALANCED = { road: 0.03, level: 15, asks: [0.75, 0.5], plate: { armor: 13, health: 3, magicDefence: 6 }, health: 107, pieces: 15, chests: [
    [['armor', 23], ['health', 8], ['magicDefence', 7]],
    [['accuracy', 3], ['armor', 18], ['critChance', 0.04], ['dodge', 5], ['magicDefence', 4]],
    [['armor', 7], ['dodge', 3], ['magicDefence', 16], ['magicPower', 5]]] }

  const [start, before] = [await state(), await look()]
  const monsters = Object.fromEntries((await sql('SELECT name, hp, damage_min low, damage_max high FROM mob_templates WHERE is_expedition_mob AND season_id IS NULL'))
    .map(row => [row.name, row]))
  check('both sites begin with the values of the original', same(before, ORIGINAL), before)

  // Four values that somebody could have chosen. Each stops the first file, and the other one takes it back.
  const kept = []
  for (const [change, name] of [
    [`UPDATE item_templates SET base_stats='{"armor":99}' WHERE name='Croc Scale Vest' AND season_id IS NULL`, 'Croc Scale Vest'],
    [`UPDATE mob_templates SET hp=1 WHERE name='Fenris, the Ancient' AND season_id='${early}'`, 'Fenris, the Ancient in season ' + early],
    [`UPDATE game_numbers SET value=0.05 WHERE key='EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN'`, 'EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN'],
    [`INSERT INTO drop_tables (id, mob_template_id, item_template_id, drop_chance) SELECT 'own', m.id, i.id, 0.5
      FROM mob_templates m, item_templates i WHERE m.name='Forest Rat' AND i.name='Copper Chainmail' AND m.season_id IS NULL AND i.season_id IS NULL`,
    'Forest Rat with Copper Chainmail']]) {
    await sql(change)
    const chosen = await state(), said = await refusal()
    kept.push([chosen !== start, said === REFUSED + '1, among them ' + name + TAKE_BACK || said, await state() === chosen])
    await order('original apply')
    kept.at(-1).push(await state() === start)
  }
  check('a value that somebody chose is not overwritten', kept.flat().every(passed => passed === true), kept)

  // Two rows that a database without the last migrations lacks, and a chosen value.
  const lost = `EQUIPMENT_CONSTANTS.WEAPON_ATTRIBUTE_PER_LEVEL`
  await sql(`UPDATE item_templates SET name='Another robe' WHERE name='Arcanist Robes'`)
  await sql(`UPDATE game_numbers SET key='ANOTHER' WHERE key=$1`, lost)
  await sql(`UPDATE mob_templates SET hp=1 WHERE name='Fenris, the Ancient' AND season_id IS NULL`)
  const incomplete = await refusal()
  await sql(`UPDATE item_templates SET name='Arcanist Robes' WHERE name='Another robe'`)
  await sql(`UPDATE game_numbers SET key=$1 WHERE key='ANOTHER'`, lost)
  await order('original apply')
  check('a missing row is named first, with the pages that help', await state() === start && incomplete === REFUSED + `3, among them Arcanist Robes (missing), ${lost} (missing), Fenris, the Ancient` +
    ' HINT: A row with another name, tier or level counts as missing. NUMBERS.md and REPAIRS.md in realm/online tell how to add the shared numbers and the items of the raid shop.', incomplete)

  // Both heroes keep fighting while all values change. A monster's row is held when the file comes to it, so the file waits
  // for a moment with all its locks and with changed items that nobody can see yet.
  let applied = false
  const busy = both(async site => {
    const fights = []
    while (!applied) fights.push({ begun: Date.now(), status: (await fight(site)).status, done: Date.now() })
    return fights
  })
  let file, begun, done
  try {
    await during(`SELECT 1 FROM mob_templates WHERE name='The Broodqueen' AND season_id IS NULL FOR SHARE`, async () => {
      file = order('balanced apply')
      file.catch(() => {}) // Told by the `await` below, also if the file fails before that.
      const waits = () => one(`SELECT count(DISTINCT held.relation)::int tables FROM pg_stat_activity file JOIN pg_locks held ON held.pid=file.pid
        WHERE file.wait_event_type='Lock' AND file.query LIKE '%balanced_monsters%' AND held.mode='ShareRowExclusiveLock' AND held.granted`)
      if (!await until(waits, 10, ({ tables }) => tables === 4)) throw Error('the file does not wait')
      begun = Date.now()
      await wait(1500)
      done = Date.now()
    })
    await file
    await wait(500)
  } finally {
    applied = true
  }
  const fights = await busy, meanwhile = fights.map(list => list.filter(fight => fight.begun > begun && fight.done < done).length)
  check('people go on playing while the values change', fights.flat().every(({ status }) => status === 200) && meanwhile.every(Boolean), meanwhile)
  const changed = await state()

  // A season that begins later, made by the other site.
  const late = await open('b', 'Late')
  const seasons = [await season(early), await season(late)]
  check('a running season and a later one have the new values too', seasons.every(row => text(row) === text({ items: 0, monsters: 0, loot: 525 })), seasons)

  // From now on this one monster always drops its new gear.
  const gear = await sql(`UPDATE drop_tables SET drop_chance=1 WHERE mob_template_id=$1 AND drop_chance=${NEW_CHANCE} RETURNING item_template_id id`, prey.id)
  await wait(OLDEST)
  const after = await look()
  check('both sites show the new values within ten seconds', changed !== start && same(after, BALANCED), after)

  // Room for all pieces, and none that the heroes found before.
  const ids = Object.values(heroes).map(me => me.id)
  await sql(`DELETE FROM items WHERE owner_id = ANY($1) AND id NOT IN (SELECT item_id FROM player_equipment WHERE item_id IS NOT NULL)
    AND template_id NOT IN (SELECT id FROM item_templates WHERE name='Iron Breastplate')`, ids)
  const found = await both(async site => {
    const list = []
    for (let i = 0; i < FIGHTS; i++) {
      const { rewards } = good(await fight(site), 'fight')
      list.push(rewards.loot.filter(({ itemTemplateId }) => gear.some(({ id }) => id === itemTemplateId)))
    }
    return list
  })
  const owned = await sql(`SELECT rarity, bonus_stats IS NOT NULL AND bonus_stats<>'{}' bonus FROM items
    WHERE owner_id = ANY($1) AND template_id = ANY($2)`, ids, gear.map(({ id }) => id))
  check('an ordinary monster drops gear on both sites, and rare gear has bonuses', gear.length === 5 &&
    found.flat().every(loot => new Set(loot.map(item => item.itemTemplateId)).size === 5) && owned.length === 2 * FIGHTS * 5 &&
    owned.every(({ rarity, bonus }) => bonus === (rarity !== 'common')) && owned.some(({ bonus }) => bonus), found.map(list => list.map(loot => loot.map(item => item.rarity + ' ' + item.itemName))))

  const raids = [await changedRaid('a'), await changedRaid('b')]
  check('raids have the weaker monsters on both sites', raids.every(({ theme, mobs }) => mobs.length > 4 && mobs.every(mob => {
    const { hp, low, high } = monsters[mob.name], [health, damage] = RAIDS[theme]
    return mob.maxHp === part(hp, health) && mob.stats.damageMin === part(low, damage) && mob.stats.damageMax === part(high, damage)
  })), raids.map(({ theme, mobs }) => [theme, ...mobs.map(mob => [mob.name, mob.maxHp, mob.stats.damageMin, mob.stats.damageMax])]))
  const answers = []
  for (const [i, me] of members.entries()) answers.push(await signup(i % 2 ? 'b' : 'a', raids[1].id, me))
  check('a raid takes members from level 15 on', answers.every((answer, i) => answer === (i < 2 ? '400 LEVEL_TOO_LOW Character level 15 required for tier 1' : 'in')), answers)

  const plate = await dress('Iron Breastplate', 'chest')
  check('plate asks both heroes for strength', plate.every(answer => answer === '400 INSUFFICIENT_ATTRIBUTE Insufficient strength to equip item (requires 9)'), plate)

  const now = await state(), again = await refusal()
  check('a second run is refused and changes nothing', again.startsWith(REFUSED) && again.endsWith(TAKE_BACK) && await state() === now, again)

  await order('original apply')
  await wait(OLDEST)
  const end = await look(), rest = await season(late)
  check('the other file brings back every value of the original', await state(late) === start && same(end, ORIGINAL) &&
    text(rest) === text({ items: 0, monsters: 0, loot: 0 }), [end, rest])
  const worn = await dress('Iron Breastplate', 'chest')
  check('and plate asks for nothing any more', worn.every(answer => answer === 'on'), worn)
}
