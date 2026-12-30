// What a player changes on one site is what the other site shows and uses in the next moment.
import { check, one, place, player, redis, sql } from '../world.mjs'

const pairs = [['a', 'b'], ['b', 'a']]

// History can read SQL directly. Look at the original's cached copy before any follow-up request.
async function seed(key, value, seconds) {
  const old = JSON.stringify(value)
  await redis.set(key, old, 'EX', seconds)
  return await redis.get(key) === old
}

export default async function () {
  for (const [here, there] of pairs) {
    const me = await player(here, { name: 'Mover' }), way = ` (changed on ${here}, read on ${there})`
    const armour = await one(`SELECT id, slot, max_durability wear FROM item_templates WHERE season_id IS NULL AND slot IS NOT NULL AND required_level<=20 AND (base_stats->>'health')::int>0 AND required_skill IS NULL
      ORDER BY (base_stats->>'health')::int DESC, id LIMIT 1`)
    const { id: item } = await one(`INSERT INTO items (id, template_id, owner_id, rarity, current_durability, max_durability, quantity)
      VALUES (gen_random_uuid(), $1, $2, 'common', $3, $3, 1) RETURNING id`, armour.id, me.id, armour.wear)
    const health = async site => (await me.ask(site, 'GET', '/hp')).json.maxHp
    const bare = await health(there)
    const put = await me.ask(here, 'POST', '/equipment/equip', { itemId: item, slot: armour.slot })
    const [own, other] = [await health(here), await health(there)]
    check('new clothes count at once' + way, put.status === 200 && own > bare && own === other, [put.status, put.json?.error, bare, own, other])

    const lord = await player(there, { name: 'Lord', turns: 60000 })
    const tag = 'C' + lord.username.slice(4)
    await lord.ask(there, 'POST', '/guild', { name: 'Caches ' + tag, tag })
    const { id: guild } = await one('SELECT guild_id id FROM guild_members WHERE player_id=$1', lord.id)
    await sql("UPDATE guilds SET recruitment_mode='open' WHERE id=$1", guild)
    const before = (await me.ask(there, 'GET', '/guild')).json?.guild?.id ?? null
    const member = 'guild:member:' + me.id, seededGuild = await seed(member, null, 300)
    const joined = await me.ask(here, 'POST', `/guild/${guild}/join`, {})
    const cachedGuild = await redis.get(member)
    check('joining clears the old guild' + way, seededGuild && cachedGuild === null, [seededGuild, cachedGuild])
    const after = (await me.ask(there, 'GET', '/guild')).json?.guild?.id ?? null
    const chat = await me.ask(there, 'GET', `/chat/history?channelType=guild&channelId=guild:${guild}`)
    check('a new guild counts at once' + way, joined.status < 300 && before === null && after === guild && chat.status === 200, [joined.status, joined.json?.error, before, after === guild, chat.status])

    const road = await place('Forest Edge'), town = await place('Millbrook')
    await me.ask(there, 'GET', `/chat/history?channelType=zone&channelId=zone:${town}`)
    const location = 'player:zone:' + me.id, seededTown = await seed(location, town, 60)
    const gone = await me.ask(here, 'POST', '/zones/travel', { zoneId: road })
    const cachedTown = await redis.get(location)
    check('travel clears the old place' + way, seededTown && cachedTown === null, [seededTown, cachedTown])
    const { zone } = await one('SELECT current_zone_id zone FROM players WHERE id=$1', me.id)
    const [old, fresh] = [await me.ask(there, 'GET', `/chat/history?channelType=zone&channelId=zone:${town}`), await me.ask(there, 'GET', `/chat/history?channelType=zone&channelId=zone:${zone}`)]
    check('a new place counts at once' + way, gone.status === 200 && zone !== town && old.status === 403 && fresh.status === 200, [gone.status, gone.json?.error, zone !== town, old.status, fresh.status])
  }
}
