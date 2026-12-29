// A guild raid with members of both sites. Each step comes due while both sites are asked for it.
import { both, check, forget, one, player, sql, until, wait } from '../world.mjs'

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
  const seen = []
  for (let step = 0; step < STEPS; step++) {
    // Healthy members keep the raid in its first room for all steps.
    await sql('UPDATE guild_expedition_members SET current_hp=max_hp, is_knocked_out=false WHERE expedition_id=$1', id)
    const before = await state()
    if (!before.waits) break
    await sql("UPDATE guild_expeditions SET next_round_at=now()+interval '250 milliseconds' WHERE id=$1", id)
    for (let i = 0; i < 14; i++) {
      await both(site => Promise.all([0, 1].map(k => people[k].ask(site, 'GET', '/expedition/active'))))
      await wait(60)
    }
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
    await sql('UPDATE guild_expedition_members SET current_hp=max_hp, is_knocked_out=false WHERE expedition_id=$1', id)
    const replies = await both(async site => { if (site === 'b') await wait(i * 15); return leader.ask(site, 'POST', `/expedition/${id}/auto-resolve`, {}) })
    const won = replies.filter(reply => reply.status === 200), fought = new Set(won.map(reply => reply.json.roundLogs[0]?.roomIndex)), now = await state()
    check('each room is fought before it is paid', won.length > 0 && fought.size === won.length && now.room === won.length,
      [replies.map(reply => [reply.status, reply.json?.error?.code, reply.json?.roundLogs?.[0]?.roomIndex]), now])
  }
}
