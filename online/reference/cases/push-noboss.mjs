import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'

export async function withoutBoss({ db, call }, forest) {
  await call('browser', 'a', 'POST /notifications/subscribe', subscription('a'))
  // Either no wild zone or only Forest Edge, whose families have no boss.
  const where = forest ? { zoneType: 'wild', name: { not: 'Forest Edge' } } : { zoneType: 'wild' }
  await db.zone.updateMany({ where, data: { zoneType: 'town' } })
  await db.worldEvent.create({ data: {
    type: 'buff', title: 'Recent', description: 'Past', effectType: 'damage_up', effectValue: 1, status: 'completed',
  } })
  await call(forest ? 'no-candidate' : 'no-zone', 'a', 'GET /events', undefined, { expected: '200' })
  assert.equal(await db.bossEncounter.count(), 0)
}

export default context => withoutBoss(context, true)
