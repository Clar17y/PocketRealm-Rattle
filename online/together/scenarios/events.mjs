// Both sites begin events in the same moment. The limits count for the whole world.
import { KINDS, both, check, one, player, sql } from '../world.mjs'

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
  const count = async () => (await one("SELECT count(*)::int n FROM world_events WHERE status='active'")).n
  const seen = { effect: [], place: [], world: [] }
  for (let i = 0; i < TIMES; i++) {
    const clear = () => sql("UPDATE world_events SET status='expired' WHERE status='active'")
    await clear()
    await both(site => begin(site, kinds[0], zones[0]))
    seen.effect.push(await count())
    // The place has one of its two events already. Each site begins another one.
    await both(site => begin(site, kinds[site === 'a' ? 1 : 2], zones[0]))
    seen.place.push(await count())
    // The world has three of its four.
    await clear()
    for (const zone of zones.slice(0, 3)) await begin('a', kinds[0], zone)
    await both(site => begin(site, kinds[0], zones[site === 'a' ? 3 : 4]))
    seen.world.push(await count())
  }
  check('an effect begins once in a place', seen.effect.every(n => n === 1), seen.effect)
  check('a place never has more than two events', seen.place.every(n => n <= 2), seen.place)
  check('the world never has more than four', seen.world.every(n => n <= 4), seen.world)
  // The original gives up with 500 if somebody else was faster.
  check('our server never answers with a fault', !Object.keys(answers).some(key => /^rattle 5/.test(key)), answers)
}
