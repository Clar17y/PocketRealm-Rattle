// Both sites begin events in the same moment. The limits count for the whole world.
import { KINDS, both, check, player, sql } from '../world.mjs'

const TIMES = 25

export default async function () {
  const host = await player('a', { name: 'Herald', role: 'admin' }), answers = {}
  const zones = (await sql("SELECT id FROM zones WHERE zone_type='wild' AND season_id IS NULL ORDER BY name LIMIT 5")).map(row => row.id)
  const { templates } = (await host.ask('a', 'GET', '/admin/events/templates')).json
  // One template for each effect, and none that needs a creature or a resource of the place.
  const kinds = [...new Map(templates.filter(t => t.targeting === 'zone').map(t => [t.effectType, t.id])).values()]
  const begin = async (site, templateIndex, zoneId) => {
    const reply = await host.ask(site, 'POST', '/admin/events/spawn', { templateIndex, zoneId, durationHours: 1 })
    const key = `${KINDS[site]} ${reply.status} ${reply.json?.error?.code ?? ''}`.trim()
    answers[key] = (answers[key] ?? 0) + 1
    return reply.status
  }
  const active = () => sql("SELECT zone_id zone, effect_type effect FROM world_events WHERE status='active' AND type<>'boss'")
  const success = status => status >= 200 && status < 300
  const race = async work => [(await both(work)).filter(success).length, await active()]
  const seen = { effect: [], place: [], seeds: [], world: [] }
  for (let i = 0; i < TIMES; i++) {
    const clear = () => sql("UPDATE world_events SET status='expired' WHERE status='active'")
    await clear()
    seen.effect.push(await race(site => begin(site, kinds[0], zones[0])))
    // The place has one of its two events already. Each site begins another one.
    seen.place.push(await race(site => begin(site, kinds[site === 'a' ? 1 : 2], zones[0])))
    // The world has three of its four.
    await clear()
    const seeds = []
    for (const zone of zones.slice(0, 3)) seeds.push(await begin('a', kinds[0], zone))
    seen.seeds.push([seeds.filter(success).length, await active()])
    seen.world.push(await race(site => begin(site, kinds[0], zones[site === 'a' ? 3 : 4])))
  }
  const seeded = rows => zones.slice(0, 3).every(zone => rows.some(row => row.zone === zone))
  check('an effect begins once in a place', seen.effect.every(([wins, rows]) => wins === 1 && rows.length === 1 && rows[0].zone === zones[0]), seen.effect)
  check('one winner takes the second zone slot', seen.place.every(([wins, rows]) => wins === 1 && rows.length === 2 &&
    rows.every(row => row.zone === zones[0]) && rows[0].effect !== rows[1].effect), seen.place)
  check('three distinct zones have events before the global race', seen.seeds.every(([wins, rows]) =>
    wins === 3 && rows.length === 3 && seeded(rows)), seen.seeds)
  check('one winner takes the fourth ambient slot', seen.world.every(([wins, rows]) =>
    wins === 1 && rows.length === 4 && seeded(rows) && rows.some(row => zones.slice(3).includes(row.zone))), seen.world)
  // The original gives up with 500 if somebody else was faster.
  check('our server never answers with a fault', !Object.keys(answers).some(key => /^rattle 5/.test(key)), answers)
}
