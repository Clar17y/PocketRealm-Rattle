import assert from 'node:assert/strict'
import { draws, stateFixtures } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call }) {
  const zone = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  await db.zone.update({ where: { id: zone.id }, data: { zoneExitChance: null } })
  await stateFixtures(db).setZone(users.a, zone.id)
  // A recently cancelled boss blocks scheduled spawns but allows discovery.
  const { event } = await call('previous', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: wolf.id, zoneId: zone.id,
  }, { expected: '200' })
  await call('cancel', 'd', 'POST /admin/events/' + event.id + '/cancel', undefined, { expected: '200' })
  await call('browser', 'b', 'POST /notifications/subscribe', subscription('watcher'))
  // With no zone exit, the request stream gives one event on turn 45 and no ambush.
  await call('discover', 'a', 'POST /exploration/start', { zoneId: zone.id, turns: 100 },
    { ...draws('000000000dd1'), expected: '200' })
  assert.equal(await db.worldEvent.count({ where: { type: 'boss', createdBy: 'player_discovery' } }), 1)
  await call('active', 'a', 'GET /boss/active')
}
