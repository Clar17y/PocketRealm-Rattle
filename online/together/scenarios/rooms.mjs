// Rattle servers share a fight by hand. No room pays twice.
import { KINDS, check, one, player, redis, sql } from '../world.mjs'

export default async function () {
  const { family, zone } = await one(`SELECT f.mob_family_id family, z.id zone FROM zone_mob_families f JOIN zones z ON z.id=f.zone_id
    WHERE z.name='Forest Edge' AND z.season_id IS NULL ORDER BY 1 LIMIT 1`)
  for (const [here, there] of [['a', 'b'], ['b', 'a']]) {
    const me = await player(here, { name: 'Delver', level: 60, turns: 60000, zone: 'Forest Edge', role: 'admin' })
    // A new character has no attribute points and sometimes loses. Then nothing is paid, and the last check is bad without a fault.
    await sql(`UPDATE players SET attributes='{"vitality":0,"strength":60,"dexterity":0,"intelligence":0,"luck":0,"evasion":60}' WHERE id=$1`, me.id)
    const way = ` (${KINDS[here]} first, then ${KINDS[there]})`
    const nest = async () => {
      await me.ask(here, 'POST', '/admin/encounter/spawn', { mobFamilyId: family, zoneId: zone, size: 'small' })
      return (await one('SELECT id FROM encounter_sites WHERE player_id=$1 ORDER BY discovered_at DESC, id LIMIT 1', me.id)).id
    }
    const act = (site, id, what) => me.ask(site, 'POST', `/combat/sites/${id}/${what}`, what === 'round' ? { action: 'template' } : {})
    const visible = KINDS[here] === 'original' && KINDS[there] === 'rattle'

    const left = await nest(), key = `encounter-combat:${me.id}:${left}`
    const first = await act(here, left, 'start-room'), second = await act(there, left, 'start-room')
    if (visible) check('a second fight in one room is refused' + way, first.status === 200 && second.json?.error?.code === 'COMBAT_SESSION_ELSEWHERE', [first.status, second.status, second.json?.error])
    if (visible) {
      const stray = await act(there, left, 'round'), alive = await redis.exists(key)
      const { site } = await one('SELECT active_encounter_site_id site FROM players WHERE id=$1', me.id)
      check('a round at the wrong site is refused and changes nothing' + way, stray.status === 409 && stray.json?.error?.code === 'COMBAT_SESSION_ELSEWHERE' && alive === 1 && site === left,
        [stray.status, stray.json?.error, alive, site === left])
    }
    const away = await act(there, left, 'abandon'), kept = await redis.exists(key), late = await act(here, left, 'round')
    check('whoever leaves a site ends its fight everywhere' + way, away.status === 200 && !kept && late.status >= 400, [away.status, kept, late.status, late.json?.error])

    // The room is played on both sites, one after the other. The second one must not pay for it again.
    const both = await nest()
    const shared = KINDS[here] === 'rattle' && KINDS[there] === 'rattle'
    const begun = [(await act(here, both, 'start-room')).status], ends = []
    if (!shared) begun.push((await act(there, both, 'start-room')).status)
    for (const site of [there, here]) {
      let reply
      for (let i = 0; i < 80 && (reply = await act(site, both, 'round')).json?.outcome === 'ongoing'; i++);
      ends.push([site, reply.status, reply.json?.outcome ?? reply.json?.error?.code])
      if (shared && site === there) {
        const logs = await sql(`SELECT result->>'mode' mode, turns_spent cost, (result->'rewards'->>'xp')::int xp
          FROM activity_logs WHERE player_id=$1 AND result->>'siteId'=$2 AND result->>'source'='encounter_site_room'`, me.id, both)
        check('one manual start finishes and pays on the other site' + way,
          begun[0] === 200 && reply.status === 200 && reply.json?.roomCleared === true && logs.length === 1 &&
          logs[0].mode === 'manual' && logs[0].cost > 0 && logs[0].xp > 0, [begun, ends, logs])
      }
    }
    const auto = await act(there, both, 'auto-resolve')
    const paid = await sql(`SELECT (result->>'room')::int room, count(*)::int n FROM activity_logs WHERE player_id=$1 AND result->>'siteId'=$2
      AND (result->'rewards'->>'xp')::float8>0 GROUP BY 1 ORDER BY 1`, me.id, both)
    check('no room pays twice' + way, paid.length > 0 && paid.every(row => row.n === 1), [begun, ends, [auto.status, auto.json?.outcome], paid])
  }
}
