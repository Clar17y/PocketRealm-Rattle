import assert from 'node:assert/strict'
import { draws } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call, refuse, now }) {
  const { a } = users
  // Repeat the two-fighter killing round from bossfall on each entry path.
  const round = draws('8ac1cfb76fb1')
  await call('browser', 'a', 'POST /notifications/subscribe', subscription('a'))
  await call('no-spawns', 'a', 'PATCH /player/settings', { notifyBossAppeared: false })
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  async function due(name) {
    const { encounter: { id } } = await call('spawn-' + name, 'd', 'POST /admin/boss/spawn', {
      mobTemplateId: wolf.id, zoneId: a.currentZoneId,
    }, { expected: '200' })
    for (const who of ['a', 'b'])
      await call('join-' + name + '-' + who, who, 'POST /boss/' + id + '/signup', {}, { expected: '200' })
    await db.bossEncounter.update({ where: { id }, data: { currentHp: 1, maxHp: 300, nextRoundAt: now } })
    return id
  }
  const defeated = async id => {
    const saved = await db.bossEncounter.findUniqueOrThrow({ where: { id } })
    assert.equal(saved.status, 'defeated')
  }
  const active = await due('active')
  await call('list', 'c', 'GET /boss/active', undefined, round)
  await defeated(active)
  const signup = await due('signup')
  await refuse(410, 'ENCOUNTER_ENDED', 'too-late', 'c', 'POST /boss/' + signup + '/signup', {}, round)
  await defeated(signup)
  const bad = await due('bad')
  await refuse(500, 'BOSS_SIGNUP_FAILED', 'invalid', 'c', 'POST /boss/bad/signup', {}, round)
  await defeated(bad)
  const events = await due('events')
  await call('events', 'c', 'GET /events', undefined, round)
  await defeated(events)
  await call('no-repeat', 'a', 'GET /boss/active')
}
