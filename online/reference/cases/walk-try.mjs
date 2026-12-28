import { walk } from '../walk.mjs'

const zones = db => db.zone.findMany({ orderBy: { id: 'asc' } })

export default walk({
  seed: 1, steps: 40,
  moves: [
    [2, w => w.call('player', 'a', 'GET /player')],
    [3, async w => w.call('travel', 'a', 'POST /zones/travel', { zoneId: w.pick(await zones(w.db)).id })],
    [5, async w => {
      const { currentZoneId: zoneId } = await w.db.player.findUniqueOrThrow({ where: { id: w.users.a.id } })
      await w.call('explore', 'a', 'POST /exploration/start', { zoneId, turns: 10 * w.between(1, 60) })
    }],
    [1, w => w.call('rest', 'a', 'POST /player/rest', { turns: w.between(0, 200) })],
  ],
})
