import assert from 'node:assert/strict'
import { draws } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call, now }) {
  const { a } = users
  await call('browser', 'a', 'POST /notifications/subscribe', subscription('a'))
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const { encounter: { id } } = await call('spawn', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: wolf.id, zoneId: a.currentZoneId,
  }, { expected: '200' })
  const path = '/boss/' + id
  const update = data => db.bossEncounter.update({ where: { id }, data })
  await update({ status: 'in_progress', nextRoundAt: now })
  await call('empty', 'a', 'GET ' + path)
  await update({ nextRoundAt: new Date(now.getTime() + 1) })
  await call('signup', 'a', 'POST ' + path + '/signup', {}, { expected: '200' })
  await call('early', 'b', 'GET /boss/active')
  await update({ nextRoundAt: now, maxHp: 300, currentHp: 300 })
  const result = await call('ordinary-round', 'a', 'GET ' + path)
  assert.equal(result.encounter.status, 'in_progress')
  // A single fighter avoids simultaneous knockout announcements.
  await update({ roundNumber: 3 })
  await db.player.update({ where: { id: a.id }, data: { currentHp: 1, lastHpRegenAt: now } })
  await call('join-again', 'a', 'POST ' + path + '/signup', {}, { expected: '200' })
  await update({ currentHp: 300, maxHp: 300, nextRoundAt: now })
  const wiped = await call('wipe', 'a', 'GET ' + path, undefined, draws('6160fb363f5a'))
  assert.equal(wiped.encounter.status, 'waiting')
}
