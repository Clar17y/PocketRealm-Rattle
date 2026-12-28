import assert from 'node:assert/strict'
import { prepareSpawn } from './push-schedule.mjs'

export default async function ({ db, call }) {
  await prepareSpawn(db, call)
  const zone = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  await db.worldEvent.create({ data: {
    type: 'buff', zoneId: zone.id, title: 'Busy', description: 'Active', effectType: 'damage_up', effectValue: 1,
  } })
  await call('blocked', 'c', 'GET /events', undefined, { expected: '200' })
  assert.equal(await db.bossEncounter.count(), 0)
}
