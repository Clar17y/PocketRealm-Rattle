// A boss with fighters of both sites. Each round comes due while both sites are asked for it.
import { both, check, one, place, player, sql, until, wait } from '../world.mjs'

const ROUNDS = 8

export default async function () {
  const zone = await place('Forest Edge'), host = await player('a', { name: 'Host', role: 'admin' }), fighters = []
  for (let i = 0; i < 6; i++) fighters.push(await player(i % 2 ? 'b' : 'a', { name: 'Fighter', zone: 'Forest Edge' }))
  await sql("UPDATE world_events SET status='expired' WHERE status='active'")
  const mob = await one('SELECT id FROM mob_templates WHERE season_id IS NULL AND boss_base_hp IS NOT NULL ORDER BY level DESC LIMIT 1')
  const spawned = await host.ask('a', 'POST', '/admin/boss/spawn', { mobTemplateId: mob.id, zoneId: zone })
  const id = spawned.json?.encounter?.id
  if (!id) throw Error(`no boss: ${spawned.status} ${JSON.stringify(spawned.json)}`)
  const signed = []
  for (const me of fighters) signed.push(await me.ask(me.home, 'POST', `/boss/${id}/signup`, { autoSignUp: true }))
  check('fighters of both sites sign up', signed.every(r => r.status === 200), signed.map(r => [r.status, r.json?.error?.code]))
  // The fighters stay healthy, so every round has all six of them.
  const state = () => one('SELECT round_number round, current_hp hp, max_hp max, status FROM boss_encounters WHERE id=$1', id)
  const seen = []
  for (let round = 1; round <= ROUNDS; round++) {
    await sql("UPDATE boss_participants SET current_hp=100000, status='alive' WHERE encounter_id=$1 AND round_number=$2", id, round)
    const joined = (await one('SELECT count(*)::int n FROM boss_participants WHERE encounter_id=$1 AND round_number=$2', id, round)).n
    const before = await state()
    await sql("UPDATE boss_encounters SET next_round_at=now()+interval '250 milliseconds' WHERE id=$1", id)
    for (let i = 0; i < 14; i++) {
      await both(site => Promise.all([0, 1].map(k => fighters[k].ask(site, 'GET', '/boss/' + id))))
      await wait(60)
    }
    const after = await until(async () => { const now = await state(); return now.round >= round && now }, 8) ?? await state()
    await wait(400)
    const { n: turns, damage } = await one('SELECT count(*)::int n, coalesce(sum(total_damage),0)::int damage FROM boss_participants WHERE encounter_id=$1 AND round_number=$2', id, round)
    const last = await state()
    seen.push({ round, joined, turns, before: before.hp, damage, after: last.hp, max: last.max, played: last.round, status: last.status })
    if (last.status === 'defeated' || last.round < round) break
  }
  check('each due round is played once', seen.every(r => r.played === r.round), seen.map(r => r.played))
  // The original writes the boss's health without a condition before each round. Only its lock keeps a round of the other site safe.
  check('a round begins with the health that the last one left', seen.every((r, i) => !i || r.before === seen[i - 1].after), seen)
  const { told } = await one('SELECT round_summaries told FROM boss_encounters WHERE id=$1', id)
  check('the health after a round is the one that the round ended with', seen.every(r => Math.abs(100 * r.after / r.max - (told?.find(t => t.round === r.round)?.bossHpPercent ?? -9)) <= 0.51),
    seen.map(r => [r.after, r.max, told?.find(t => t.round === r.round)?.bossHpPercent]))
  check('the story tells every round once with its damage', JSON.stringify(told?.map(t => [t.round, t.totalPlayerDamage])) === JSON.stringify(seen.map(r => [r.round, r.damage])), told?.map(t => [t.round, t.totalPlayerDamage]))
  const banks = await sql('SELECT p.username, b.current_turns turns FROM turn_banks b JOIN players p ON p.id=b.player_id WHERE p.id = ANY($1) ORDER BY 1', fighters.map(me => me.id))
  const cost = 10000 - 200 * (seen.length + 1)
  check('every round costs each fighter once', banks.every(b => b.turns >= cost && b.turns < cost + 150), [cost, ...banks.map(b => b.turns)])
  const paid = await one('SELECT count(*)::int n FROM (SELECT player_id, round_number FROM boss_participants WHERE encounter_id=$1 GROUP BY 1,2 HAVING count(*)>1) twice', id)
  check('nobody stands twice in a round', paid.n === 0, paid)
}
