// A boss with fighters of both sites. Each round comes due while both sites are asked for it.
import { check, one, place, player, sql, until, wait, watch } from '../world.mjs'

const ROUNDS = 8

export default async function () {
  const host = await player('a', { name: 'Host', role: 'admin' }), fighters = []
  for (let i = 0; i < 6; i++) fighters.push(await player(i % 2 ? 'b' : 'a', { name: 'Fighter', zone: 'Forest Edge' }))
  // Unlike Ancient Spirit, Alpha Wolf never heals itself.
  await sql("UPDATE world_events SET status='expired' WHERE status='active'")
  const wolf = await one("SELECT id FROM mob_templates WHERE season_id IS NULL AND name='Alpha Wolf' AND boss_base_hp IS NOT NULL")
  const made = await host.ask('a', 'POST', '/admin/boss/spawn', { mobTemplateId: wolf.id, zoneId: await place('Forest Edge') })
  const id = made.json?.encounter?.id
  if (!id) throw Error(`no wolf: ${made.status} ${JSON.stringify(made.json)}`)
  const signed = []
  for (const me of fighters) signed.push(await me.ask(me.home, 'POST', `/boss/${id}/signup`, { autoSignUp: true }))
  check('fighters of both sites sign up', signed.every(r => r.status === 200), signed.map(r => [r.status, r.json?.error?.code]))
  // The fighters stay healthy, so every round has all six of them.
  const state = () => one('SELECT round_number round, current_hp hp, max_hp max, status FROM boss_encounters WHERE id=$1', id)
  const seen = []
  for (let round = 1; round <= ROUNDS; round++) {
    await sql("UPDATE boss_participants SET current_hp=100000, status='alive' WHERE encounter_id=$1 AND round_number=$2", id, round)
    const roster = await sql('SELECT player_id FROM boss_participants WHERE encounter_id=$1 AND round_number=$2', id, round)
    const joined = roster.length === fighters.length && fighters.every(me => roster.some(row => row.player_id === me.id))
    const before = await state()
    await sql("UPDATE boss_encounters SET next_round_at=now()+interval '250 milliseconds' WHERE id=$1", id)
    await watch(fighters, '/boss/' + id)
    await until(async () => (await state()).round >= round, 8)
    await wait(400)
    const { n: turns, damage } = await one('SELECT count(*)::int n, coalesce(sum(total_damage),0)::int damage FROM boss_participants WHERE encounter_id=$1 AND round_number=$2', id, round)
    const last = await state()
    const expected = Math.max(0, Math.round(last.max * (before.hp / before.max)) - damage)
    seen.push({ round, joined, turns, before: before.hp, damage, expected, after: last.hp, max: last.max, played: last.round, status: last.status })
    if (last.status === 'defeated' || last.round < round) break
  }
  check('all six fighters play each due round once', seen.length === ROUNDS &&
    seen.every(r => r.joined && r.turns === fighters.length && r.played === r.round), seen)
  // The original writes the boss's health without a condition before each round. Only its lock keeps a round of the other site safe.
  check('each round keeps earlier damage and subtracts its own', seen.every((r, i) =>
    r.max === 150 * fighters.length && r.after === r.expected && (!i || r.before === seen[i - 1].after)), seen)
  const { told } = await one('SELECT round_summaries told FROM boss_encounters WHERE id=$1', id)
  check('the health after a round is the one that the round ended with', seen.every(r => Math.abs(100 * r.after / r.max - (told?.find(t => t.round === r.round)?.bossHpPercent ?? -9)) <= 0.51),
    seen.map(r => [r.after, r.max, told?.find(t => t.round === r.round)?.bossHpPercent]))
  check('the story tells every round once with its damage', JSON.stringify(told?.map(t => [t.round, t.totalPlayerDamage])) === JSON.stringify(seen.map(r => [r.round, r.damage])), told?.map(t => [t.round, t.totalPlayerDamage]))
  const banks = await sql('SELECT p.username, b.current_turns turns FROM turn_banks b JOIN players p ON p.id=b.player_id WHERE p.id = ANY($1) ORDER BY 1', fighters.map(me => me.id))
  const cost = 10000 - 200 * (seen.length + 1)
  check('every round costs each fighter once', banks.length === fighters.length && banks.every(b => b.turns >= cost && b.turns < cost + 150), [cost, ...banks.map(b => b.turns)])
  const paid = await one('SELECT count(*)::int n FROM (SELECT player_id, round_number FROM boss_participants WHERE encounter_id=$1 GROUP BY 1,2 HAVING count(*)>1) twice', id)
  check('nobody stands twice in a round', paid.n === 0, paid)
}
