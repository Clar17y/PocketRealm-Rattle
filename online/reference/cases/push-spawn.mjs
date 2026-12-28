import { stateFixtures } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call, refuse, missing, now }) {
  const { a, b, d } = users
  const { setRecovering, setTurns } = stateFixtures(db)
  await call('browser', 'a', 'POST /notifications/subscribe', subscription('a'))
  const spawn = 'POST /admin/boss/spawn'
  const wolf = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Alpha Wolf', isBoss: true } })
  const body = { mobTemplateId: wolf.id, zoneId: a.currentZoneId }
  await refuse(403, 'FORBIDDEN', 'player', 'a', spawn, {})
  await refuse(403, 'FORBIDDEN', 'gone', 'gone', spawn, body)
  await db.account.update({ where: { id: d.accountId }, data: { role: 'player' } })
  await refuse(403, 'FORBIDDEN', 'demoted', 'd', spawn, body)
  await db.account.update({ where: { id: d.accountId }, data: { role: 'admin' } })
  await refuse(400, 'VALIDATION_ERROR', 'empty', 'd', spawn, {})
  await refuse(400, 'VALIDATION_ERROR', 'uuid', 'd', spawn, { mobTemplateId: 'x', zoneId: 'x' })
  await refuse(400, 'VALIDATION_ERROR', 'type', 'd', spawn, { mobTemplateId: 1, zoneId: null })
  await refuse(500, 'INTERNAL_ERROR', 'missing-mob', 'd', spawn, { ...body, mobTemplateId: missing })
  await refuse(500, 'INTERNAL_ERROR', 'missing-zone', 'd', spawn, { ...body, zoneId: missing })
  const { encounter, event } = await call('first', 'd', spawn, body, { expected: '200' })
  await refuse(409, 'SLOT_CONFLICT', 'duplicate', 'd', spawn, body)
  await db.worldEvent.createMany({ data: ['xp_up', 'loot_up'].map(effectType => ({
    type: 'buff', zoneId: a.homeTownId, title: 'Occupied', description: 'Busy', effectType, effectValue: 1,
  })) })
  await refuse(409, 'SLOT_CONFLICT', 'full', 'd', spawn, { ...body, zoneId: a.homeTownId })
  await call('cap', 'a', 'GET /events')
  await refuse(400, 'VALIDATION_ERROR', 'malformed', 'a', 'GET /boss/bad')
  await refuse(404, 'NOT_FOUND', 'absent', 'a', 'GET /boss/' + missing)
  const signup = 'POST /boss/' + encounter.id + '/signup'
  await refuse(500, 'BOSS_SIGNUP_FAILED', 'bad-id', 'a', 'POST /boss/bad/signup', {})
  await refuse(500, 'BOSS_SIGNUP_FAILED', 'bad-flag', 'a', signup, { autoSignUp: 'yes' })
  await refuse(404, 'NOT_FOUND', 'missing', 'a', 'POST /boss/' + missing + '/signup', {})
  await refuse(400, 'WRONG_ZONE', 'gone-player', 'gone', signup, {})
  await setRecovering(b, true)
  await refuse(400, 'IS_RECOVERING', 'recovering', 'b', signup, {})
  await setRecovering(b, false)
  await setTurns(b, 199, { lastRegenAt: now, regenProgress: 0 })
  await refuse(400, 'INSUFFICIENT_TURNS', 'short', 'b', signup, {})
  await setTurns(b, 200)
  await call('exact', 'b', signup, { autoSignUp: true }, { expected: '200' })
  await call('update', 'b', signup, { autoSignUp: false }, { expected: '200' })
  await db.turnBank.delete({ where: { playerId: a.id } })
  await refuse(404, 'NOT_FOUND', 'no-bank', 'a', signup, {})
  await call('cancel', 'd', 'POST /admin/events/' + event.id + '/cancel')
  await refuse(410, 'ENCOUNTER_ENDED', 'expired', 'b', signup, {})
  // An ordinary mob is accepted by the admin route too.
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Field Mouse', isBoss: false } })
  await call('ordinary-mob', 'd', spawn, { ...body, mobTemplateId: mouse.id }, { expected: '200' })
}
