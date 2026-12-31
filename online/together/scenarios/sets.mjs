// A raid in the armour of the raid shop, fought on both sites while somebody changes what the sets give. Rules: realm/online/NUMBERS.md
import { KINDS, after, both, check, guild, one, page, player, sql, tune } from '../world.mjs'

// In percent: more health, critical hits, second hits, more mana back, and how much of a heal somebody else gets.
const KEYS = ['VANGUARD_MAX_HP', 'SHARPSHOOTER_CRIT_CHANCE', 'SHARPSHOOTER_DOUBLE_HIT', 'ARCANIST_MANA_REGEN', 'ARCANIST_HEAL_SPLASH']
  .map(name => `EXPEDITION_SET_CONSTANTS.${name}_PERCENT`)
const PLANS = { vanguard: 'counter', sharpshooter: 'scatter_shot', arcanist: 'heal_ally' }

const text = value => JSON.stringify(value)
const part = (whole, percent) => Math.floor(whole * percent / 100)
const promised = ([health, critical, double, mana, splash]) => [`+${health}% max HP`, 'Counter triggers AoE taunt',
  `+${critical}% crit chance`, `${double}% double-hit`, `+${mana}% mana regen`, `Heal splash ${splash}% to lowest HP`]

export default async function () {
  const people = []
  for (const home of ['a', 'b', 'a']) people.push(await player(home, { name: 'Raider', level: 40, turns: 60000 }))
  const [tank, archer, healer] = people, everybody = people.map(me => me.id)
  await guild(people)
  await sql(`UPDATE players SET attributes='{"vitality":80}', expedition_tokens=360 WHERE id = ANY($1)`, everybody)
  await sql(`WITH bow AS (INSERT INTO items (id, template_id, owner_id, rarity, quantity) SELECT gen_random_uuid(), min(id), $1, 'common', 1 FROM item_templates
    WHERE season_id IS NULL AND slot='main_hand' AND required_skill='ranged' AND required_level<=40 RETURNING id)
    UPDATE player_equipment SET item_id=(SELECT id FROM bow) WHERE player_id=$1 AND slot='main_hand'`, archer.id)

  // Each buys four pieces of a set at home and puts them on at the other site.
  for (const [i, [name, action]] of Object.entries(PLANS).entries()) {
    const me = people[i]
    for (const slot of ['head', 'chest', 'legs', 'boots']) {
      const bought = await me.ask(me.home, 'POST', '/expedition/shop/purchase', { itemId: `${name}_${slot}` })
      const worn = await me.ask(me.away, 'POST', '/equipment/equip', { itemId: bought.json?.item?.id, slot })
      if (worn.status !== 200) throw Error(`${name} ${slot}: ${bought.status} ${worn.status} ${text([bought.json, worn.json])}`)
    }
    await sql(`WITH plan AS (INSERT INTO combat_templates (id, player_id, name, is_active, updated_at) VALUES (gen_random_uuid(), $1, 'Raid', true, now()) RETURNING id)
      INSERT INTO combat_template_slots (id, template_id, sort_order, action_id) SELECT gen_random_uuid(), id, 0, $2 FROM plan`, me.id, action)
  }

  // What both pages and both shops say about the bonuses.
  const told = async (percents, pages) => {
    const shops = await both(async site => [...new Set((await tank.ask(site, 'GET', '/expedition/shop')).json.items.flatMap(item => [item.setBonus2pc, item.setBonus4pc]))])
    const numbers = pages.map(({ numbers }) => KEYS.map(key => numbers[key]))
    check(`both sites promise ${percents.join(', ')} percent`, numbers.every(list => text(list) === text(percents)) && shops.every(list => text(list) === text(promised(percents))), [numbers, shops])
  }
  const give = async percents => told(percents, await after(() => Promise.all(KEYS.map((key, i) => tune(key, percents[i])))))
  const [original, high, low] = [[10, 10, 15, 15, 30], [25, 100, 100, 50, 50], [10, 0, 0, 0, 100]]
  await told(original, await both(page))
  await give(high)

  const { json } = await tank.ask('a', 'POST', '/expedition/launch', { tier: 1 }), id = json?.expedition?.id
  if (!id) throw Error('no raid: ' + text(json))
  // These monsters hardly hurt and never fall by themselves.
  const { rooms } = await one('SELECT room_definitions rooms FROM guild_expeditions WHERE id=$1', id)
  for (const mob of rooms.flatMap(room => room.mobs)) {
    Object.assign(mob, { hp: 100000, maxHp: 100000 })
    Object.assign(mob.stats, { defence: 0, magicDefence: 0, dodge: 0, damageMin: 1, damageMax: 1 })
  }
  await sql('UPDATE guild_expeditions SET room_definitions=$2::jsonb WHERE id=$1', id, text(rooms))
  const order = async (site, what) => {
    const { status, json } = await tank.ask(site, 'POST', `/expedition/${id}/${what}`, {})
    if (status !== 200) throw Error(`${what}: ${status} ${text(json)}`)
  }
  const members = async () => Object.fromEntries((await sql(`SELECT player_id id, current_hp hp, max_hp most, current_mana mana, threat_value threat
    FROM guild_expedition_members WHERE expedition_id=$1`, id)).map(({ id, ...row }) => [id, row]))
  const usual = async () => (await both(async site => (await tank.ask(site, 'GET', '/hp')).json.maxHp)).sort()

  const [bare] = await usual()
  for (const me of people) await me.ask(me.home, 'POST', `/expedition/${id}/signup`, {})
  const signed = (await members())[tank.id], raised = bare + part(bare, high[0])
  check('a set that was bought at one site counts at the sign-up on the other', signed?.most === raised && signed.hp === raised && raised > bare, [bare, signed])
  await order('a', 'force-start')

  // One round at this site. The archer needs the heal most, and the tank comes next. Nobody is held by a web or by roots.
  const fight = async site => {
    await sql(`UPDATE guild_expedition_members SET current_hp=CASE player_id WHEN $2 THEN 50 WHEN $3 THEN 90 ELSE 400 END, current_mana=50, current_stamina=max_stamina, threat_value=0, active_effects='[]'
      WHERE expedition_id=$1`, id, archer.id, tank.id)
    await order(site, 'force-round')
    const { phases } = await one("SELECT round_summaries->-1->'phases' phases FROM guild_expeditions WHERE id=$1", id), now = await members()
    const hits = phases.playerAttacks.filter(line => line.playerId === archer.id && line.hit), second = hits.filter(line => line.actionLabel.endsWith(' (double hit)'))
    return { most: now[tank.id].most, taunt: now[tank.id].threat >= 500, critical: hits.length > 0 && hits.every(line => line.crit), second: second.length, first: hits.length - second.length,
      mana: now[healer.id].mana, heals: phases.healing.map(line => [line.targetPlayerId, line.amountHealed]) }
  }
  // A heal costs 35, and with magic 40 each round brings 11 back.
  const gives = ([health, critical, double, mana, splash], most, taunt) => found => {
    const [[first, heal] = [], ...others] = found.heals
    return found.most === most + part(most, health) && found.taunt === taunt && (found.critical || critical < 100) && found.first > 0 && found.second === part(found.first, double) &&
      found.mana === 15 + Math.floor(11 + 11 * mana / 100) && first === archer.id && heal > 0 && text(others) === text([[tank.id, part(heal, splash)]])
  }
  const early = []
  for (const site of ['a', 'b', 'a', 'b']) early.push(await fight(site))
  check('rounds on both sites give the same bonuses', early.every(gives(high, bare, true)), early)

  // A room keeps what its first round found. Servers of different kinds keep it in different places, so each has only its own.
  await tank.ask('b', 'POST', '/equipment/unequip', { slot: 'head' })
  await give(low)
  const [less] = await usual(), old = gives(high, bare, true), fresh = gives(low, less, false)
  const [own, other] = [await fight('a'), await fight('b')]
  check('the site that began a room keeps its bonuses, and so does another one of the same kind', less < bare && old(own) && (KINDS.a === KINDS.b ? old : fresh)(other), [bare, less, own, other])

  await sql(`UPDATE guild_expeditions SET room_definitions=jsonb_set(room_definitions, '{0,mobs}',
    (SELECT jsonb_agg(mob||'{"hp":1}') FROM jsonb_array_elements(room_definitions->0->'mobs') mob)) WHERE id=$1`, id)
  for (let i = 0; i < 20 && !(await one('SELECT current_room room FROM guild_expeditions WHERE id=$1', id)).room; i++) await order('b', 'force-round')
  const next = [await fight('b'), await fight('a')]
  check('the next room has the new bonuses on both sites', next.every(fresh), next)
  await give(original)
}
