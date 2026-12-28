import assert from 'node:assert/strict'
import { prepareSpawn } from './push-schedule.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, call, now, answer }) {
  await prepareSpawn(db, call)
  const zone = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  await db.worldEvent.create({ data: {
    zoneId: zone.id, type: 'boss', title: 'Past', description: 'Ended', effectType: 'damage_up', effectValue: 0,
    status: 'completed', startedAt: new Date(now.getTime() - 12 * 3600000 - 1),
    bossEncounter: { create: { mobTemplateId: wolf.id, baseHp: 300, currentHp: 0, maxHp: 300, status: 'defeated' } },
  } })
  await call('dead', 'b', 'POST /notifications/subscribe', subscription('dead', 410))
  answer('push', 'POST /410/dead', { status: 410 })
  await call('just-after', 'a', 'GET /events', undefined, { expected: '200' })
  assert.equal(await db.bossEncounter.count(), 2)
  assert.equal(await db.pushSubscription.count(), 1)
}
