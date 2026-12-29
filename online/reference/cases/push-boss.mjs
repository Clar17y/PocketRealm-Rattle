import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'

export default async function ({ call, db, users, now }) {
  const { a, c } = users
  for (const who of ['a', 'b', 'c', 'd'])
    await call('subscribe-' + who, who, 'POST /notifications/subscribe', subscription(who))
  await call('tablet', 'a', 'POST /notifications/subscribe', subscription('tablet'))
  await call('skip-appearance', 'a', 'PATCH /player/settings', { notifyBossAppeared: false })
  await call('skip-kill', 'b', 'PATCH /player/settings', { notifyBossKilled: false })
  await db.player.update({ where: { id: users.d.id }, data: { currentZoneId: users.d.homeTownId } })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const { encounter } = await call('spawn', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: wolf.id, zoneId: a.currentZoneId,
  }, { expected: '200' })
  const id = encounter.id
  const path = '/boss/' + id
  // Two earlier participants did no damage. One returns for the last round.
  await db.bossParticipant.createMany({ data: [a, c].map(({ id: playerId }) => ({
    encounterId: id, playerId, roundNumber: 1, status: 'knocked_out', currentHp: 0, turnsCommitted: 100,
  })) })
  await db.bossEncounter.update({ where: { id }, data: { roundNumber: 1 } })
  for (const who of ['a', 'b'])
    await call('join-' + who, who, 'POST ' + path + '/signup', {}, { expected: '200' })
  await db.bossEncounter.update({ where: { id }, data: { currentHp: 1, maxHp: 300, nextRoundAt: now } })
  const result = await call('defeat', 'a', 'GET ' + path, undefined, { expected: '200' })
  assert.equal(result.encounter.status, 'defeated')
  await call('again', 'b', 'GET ' + path)
  await call('active', 'd', 'GET /boss/active')
}
