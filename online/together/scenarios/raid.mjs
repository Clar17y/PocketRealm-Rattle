// A guild raid with members of both sites. Each step comes due while both sites are asked for it.
import { KINDS, both, check, forget, one, player, sql, until, wait, watch } from '../world.mjs'

const STEPS = 7

export default async function () {
  const people = []
  for (let i = 0; i < 5; i++) people.push(await player(i % 2 ? 'b' : 'a', { name: 'Raider', level: 40, turns: 60000 }))
  const [leader, ...others] = people, tag = 'R' + leader.username.slice(6)
  const founded = await leader.ask('a', 'POST', '/guild', { name: 'Raiders ' + tag, tag })
  const { id: guild } = await one('SELECT guild_id id FROM guild_members WHERE player_id=$1', leader.id)
  await sql('UPDATE guilds SET level=10, xp=6400, treasury_turns=200000 WHERE id=$1', guild)
  for (const me of others) await sql("INSERT INTO guild_members (guild_id, player_id, role) VALUES ($1, $2, 'member')", guild, me.id)
  await forget(...people.map(me => me.id))
  const launched = await leader.ask('a', 'POST', '/expedition/launch', { tier: 1 }), id = launched.json?.expedition?.id
  if (!id) throw Error(`no raid: ${founded.status} ${launched.status} ${JSON.stringify(launched.json)}`)
  for (const me of people) await me.ask(me.home, 'POST', `/expedition/${id}/signup`, {})
  const { n } = await one('SELECT count(*)::int n FROM guild_expedition_members WHERE expedition_id=$1', id)
  check('members of both sites sign up', n === 5, n)

  const state = () => one(`SELECT status, current_room room, round_number round, wipe_count wipes, next_round_at IS NOT NULL waits,
    jsonb_array_length(coalesce(round_summaries, '[]'::jsonb)) told FROM guild_expeditions WHERE id=$1`, id)
  // Some wounds never end by themselves and add up, so they go too. Otherwise the whole party can fall in one round.
  const heal = () => sql(`UPDATE guild_expedition_members SET current_hp=max_hp, current_stamina=max_stamina, current_mana=max_mana,
    is_knocked_out=false, active_effects='[]' WHERE expedition_id=$1`, id)
  const seen = []
  for (let step = 0; step < STEPS; step++) {
    // Healthy members keep the raid in its first room for all steps.
    await heal()
    const before = await state()
    if (!before.waits) break
    await sql("UPDATE guild_expeditions SET next_round_at=now()+interval '250 milliseconds' WHERE id=$1", id)
    await watch(people, '/expedition/active')
    await until(async () => { const now = await state(); return now.round > before.round || now.status !== before.status }, 8)
    await wait(400)
    seen.push([before, await state()])
  }
  const [start, ...rounds] = seen
  check('the raid starts once', start?.[0].status === 'recruiting' && start[1].status === 'in_progress' && start[1].round === 0, start)
  check('each due round is played once and told once', rounds.length > 0 && rounds.every(([before, after]) => after.round === before.round + 1 && after.told === before.told + 1), rounds)

  // Auto-Resolve on both sites in the same moment. Whoever is paid for a room has also fought in it.
  for (let i = 0; i < 6; i++) {
    await sql(`UPDATE guild_expeditions SET current_room=0, round_number=0, next_round_at=now()+interval '5 minutes',
      room_definitions=jsonb_set(room_definitions, '{0,mobs}', (SELECT jsonb_agg(mob||'{"hp":1}') FROM jsonb_array_elements(room_definitions->0->'mobs') mob)) WHERE id=$1`, id)
    await heal()
    const replies = await both(async site => { if (site === 'b') await wait(i * 15); return leader.ask(site, 'POST', `/expedition/${id}/auto-resolve`, {}) })
    const won = replies.filter(reply => reply.status === 200), fought = new Set(won.map(reply => reply.json.roundLogs[0]?.roomIndex)), now = await state()
    check('each room is fought before it is paid', won.length > 0 && fought.size === won.length && now.room === won.length,
      [replies.map(reply => [reply.status, reply.json?.error?.code, reply.json?.roundLogs?.[0]?.roomIndex]), now])
  }

  // A room locks the clothes of its fighters, and each site remembers them in its own way. A wipe ends that on both.
  const order = async (site, what) => {
    const reply = await leader.ask(site, 'POST', `/expedition/${id}/${what}`, {})
    if (reply.status !== 200) throw Error(`${what}: ${reply.status} ${JSON.stringify(reply.json)}`)
  }
  // How well this member hits in one more round. Everybody is healthy and at the beginning of the plan.
  const score = async (site, me) => {
    await sql("UPDATE guild_expeditions SET next_round_at=now()+interval '5 minutes' WHERE id=$1", id)
    await heal()
    await sql('UPDATE guild_expedition_members SET template_round=1 WHERE expedition_id=$1', id)
    await order(site, 'force-round')
    const { hits } = await one("SELECT round_summaries->-1->'phases'->'playerAttacks' hits FROM guild_expeditions WHERE id=$1", id)
    return hits.find(hit => hit.playerId === me.id)?.attackerHitScore
  }
  const hat = await one(`SELECT id, slot, max_durability wear FROM item_templates WHERE season_id IS NULL AND slot='head' AND required_level<=40
    AND required_skill IS NULL ORDER BY id LIMIT 1`)
  for (const [here, there, me] of [['a', 'b', others[0]], ['b', 'a', others[1]]]) {
    await sql(`UPDATE guild_expeditions SET current_room=0, round_number=0,
      room_definitions=jsonb_set(room_definitions, '{0,mobs}', (SELECT jsonb_agg(mob||jsonb_build_object('hp', mob->'maxHp')) FROM jsonb_array_elements(room_definitions->0->'mobs') mob)) WHERE id=$1`, id)
    const bare = await score(here, me)
    await sql('UPDATE guild_expedition_members SET current_hp=0 WHERE expedition_id=$1', id)
    await order(there, 'force-round')
    const { status } = await state()
    const { id: item } = await one(`INSERT INTO items (id, template_id, owner_id, rarity, current_durability, max_durability, quantity, bonus_stats)
      VALUES (gen_random_uuid(), $1, $2, 'common', $3, $3, 1, '{"accuracy":30}') RETURNING id`, hat.id, me.id, hat.wear)
    const worn = await me.ask(there, 'POST', '/equipment/equip', { itemId: item, slot: hat.slot })
    for (const who of people) await who.ask(there, 'POST', `/expedition/${id}/signup`, {})
    await order(there, 'force-start')
    const dressed = await score(there, me), elsewhere = await score(here, me)
    check(`after a wipe new clothes count on both sites (${KINDS[here]} before it, then ${KINDS[there]})`,
      status === 'recruiting' && worn.status === 200 && dressed > bare && elsewhere === dressed, [status, worn.status, worn.json?.error, bare, dressed, elsewhere])
  }
}
