import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'

export async function prepareSpawn(db, call) {
  await call('browser', 'b', 'POST /notifications/subscribe', subscription('watcher'))
  // Leave one possible wild zone with one boss in its families.
  await db.zone.updateMany({ where: { zoneType: 'wild', name: { not: 'Deep Forest' } }, data: { zoneType: 'town' } })
}

export default async function ({ db, call, users }) {
  await prepareSpawn(db, call)
  for (const who of ['a', 'b', 'd']) await call('add-' + who, who, 'POST /notifications/subscribe', subscription(who))
  await call('second', 'a', 'POST /notifications/subscribe', subscription('second'))
  await call('silent', 'b', 'PATCH /player/settings', { notifyBossAppeared: false })
  await db.player.update({ where: { id: users.d.id }, data: { currentZoneId: users.d.homeTownId } })
  await call('spawn', 'a', 'GET /events', undefined, { expected: '200' })
  assert.equal(await db.bossEncounter.count(), 1)
  await call('same-minute', 'a', 'GET /events', undefined, { expected: '200' })
  assert.equal(await db.bossEncounter.count(), 1)
}
