import { stateFixtures } from '../fixtures.mjs'
import { prepareSpawn } from './push-schedule.mjs'

export default async function ({ db, users, call, refuse, now }) {
  await prepareSpawn(db, call)
  const { id: zoneId } = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  const { setZone, setTurns } = stateFixtures(db)
  await setZone(users.a, zoneId)
  await setTurns(users.a, 99, { lastRegenAt: now, regenProgress: 0 })
  // The scheduler runs before the debit.
  await refuse(400, 'INSUFFICIENT_TURNS', 'explore', 'a', 'POST /exploration/start', { zoneId, turns: 100 })
  await call('after-exploration', 'a', 'GET /events')
}
