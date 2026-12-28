import assert from 'node:assert/strict'
import { prepareSpawn } from './push-schedule.mjs'

export default async function ({ db, call, now }) {
  await prepareSpawn(db, call)
  const zone = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const data = { zoneId: zone.id, title: 'Earlier', description: 'Past', effectType: 'damage_up', effectValue: 0, status: 'completed' }
  // The unrelated recent event suppresses the ambient event roll.
  await db.worldEvent.create({ data: { ...data, type: 'buff' } })
  await db.worldEvent.create({ data: {
    ...data, type: 'boss', startedAt: new Date(now.getTime() - 12 * 3600000),
    bossEncounter: { create: { mobTemplateId: wolf.id, baseHp: 300, currentHp: 0, maxHp: 300, status: 'defeated' } },
  } })
  await call('twelve-hours', 'a', 'GET /events', undefined, { expected: '200' })
  assert.equal(await db.bossEncounter.count(), 1)
}
