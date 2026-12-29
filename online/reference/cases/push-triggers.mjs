import assert from 'node:assert/strict'
import { password } from '../session.mjs'
import { prepareSpawn } from './push-schedule.mjs'
import { stateFixtures } from '../fixtures.mjs'

export default async function ({ db, call, users, race, now }) {
  await prepareSpawn(db, call)
  const login = 'POST /auth/login'
  const refresh = 'POST /auth/refresh'
  const actors = ['a', 'c']
  const sessions = []
  for (const who of actors) {
    const { refreshToken } = await call('switch-' + who, who, 'POST /auth/switch-player',
      { playerId: users[who].id }, { expected: '200' })
    sessions.push([null, refresh, { refreshToken }])
  }
  await race('bad-logins', actors.map(who => [null, login, { email: users[who].email, password: 'wrong' }]))
  await race('empty-refresh', [[null, refresh, {}], [null, refresh, {}]])
  assert.equal(await db.bossEncounter.count(), 0)
  const tokens = await race('refresh', sessions)
  assert.ok(tokens.every(result => result.accessToken))
  assert.equal(await db.bossEncounter.count(), 1)
  const logins = await race('login', actors.map(who => [null, login, { email: users[who].email, password }]))
  assert.ok(logins.every(result => result.accessToken))
  const { id: zoneId } = await db.zone.findFirstOrThrow({ where: { name: 'Deep Forest' } })
  const { setZone, setTurns } = stateFixtures(db)
  for (const who of actors) {
    await setZone(users[who], zoneId)
    await setTurns(users[who], 99, { lastRegenAt: now, regenProgress: 0 })
  }
  const results = await race('explore', actors.map(who => [who, 'POST /exploration/start', { zoneId, turns: 100 }]))
  assert.ok(results.every(result => result.error.code === 'INSUFFICIENT_TURNS'))
  assert.equal(await db.bossEncounter.count(), 1)
}
