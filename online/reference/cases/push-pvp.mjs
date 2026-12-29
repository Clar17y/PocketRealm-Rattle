import { lockInExpedition, stateFixtures } from '../fixtures.mjs'
import { subscription } from '../services.mjs'

export default async function ({ db, users, call, refuse, now, missing }) {
  const { a, b } = users
  const { setZone, setLevel, setTurns, setRecovering } = stateFixtures(db)
  const scout = 'POST /pvp/scout'
  const attack = 'POST /pvp/challenge'
  const target = { targetId: b.id }
  async function both(name, code, body = target, status = 400, who = 'a') {
    await refuse(status, code, 'scout-' + name, who, scout, body)
    await refuse(status, code, 'challenge-' + name, who, attack, body)
  }
  await call('subscribe', 'b', 'POST /notifications/subscribe', subscription('b'))
  await both('missing', 'VALIDATION_ERROR', {})
  await both('type', 'VALIDATION_ERROR', { targetId: 1 })
  await both('uuid', 'VALIDATION_ERROR', { targetId: 'x' })
  await both('absent', 'NOT_FOUND', target, 404, 'gone')
  await both('wild', 'NOT_IN_TOWN')
  await setZone(a, a.homeTownId)
  const guild = await lockInExpedition(db, a.id, 'Night Ridge', 'RDGE')
  const family = await db.mobFamily.findFirstOrThrow()
  const site = await db.encounterSite.create({ data: {
    playerId: a.id, zoneId: a.homeTownId, mobFamilyId: family.id, name: 'Site', size: 'small', mobs: [],
  } })
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: site.id } })
  await both('site', 'ENCOUNTER_SITE_LOCKED', {})
  await db.player.update({ where: { id: a.id }, data: { activeEncounterSiteId: null } })
  await both('party', 'EXPEDITION_LOCKED', {})
  await db.guild.delete({ where: { id: guild.id } })
  await setRecovering(a, true)
  await both('recovering', 'IS_RECOVERING')
  await refuse(400, 'SELF_CHALLENGE', 'self', 'a', attack, { targetId: a.id })
  await db.player.update({ where: { id: a.id }, data: { isRecovering: false, recoveryCost: null } })
  await refuse(400, 'NO_HP', 'no-hp', 'a', attack, target)
  await setRecovering(a, false)
  await both('unknown', 'NOT_FOUND', { targetId: missing }, 404)
  await setLevel(a, 9)
  await refuse(400, 'INSUFFICIENT_LEVEL', 'low', 'a', attack, target)
  await setLevel(a, 10)
  await setLevel(b, 9)
  await refuse(400, 'TARGET_INSUFFICIENT_LEVEL', 'low-target', 'a', attack, target)
  await setLevel(b, 10)
  await db.pvpRating.create({ data: { playerId: b.id, rating: 1251, bestRating: 1251 } })
  await refuse(400, 'OUT_OF_BRACKET', 'rating-high', 'a', attack, target)
  await db.pvpRating.update({ where: { playerId: b.id }, data: { rating: 1250 } })
  const turns = n => setTurns(a, n, { lastRegenAt: now, regenProgress: 0 })
  await turns(99)
  await refuse(400, 'INSUFFICIENT_TURNS', 'scout-short', 'a', scout, target)
  await turns(100)
  await call('scout-exact', 'a', scout, target, { expected: '200' })
  await turns(499)
  await refuse(400, 'INSUFFICIENT_TURNS', 'challenge-short', 'a', attack, target)
  await turns(500)
  await db.player.update({ where: { id: a.id }, data: { currentHp: 1 } })
  await call('challenge-exact', 'a', attack, target, { expected: '200' })
  await refuse(400, 'ON_COOLDOWN', 'cooldown', 'a', attack, target)
  await db.turnBank.delete({ where: { playerId: a.id } })
  await db.pvpCooldown.deleteMany({ where: { attackerId: a.id } })
  await db.pvpRating.update({ where: { playerId: b.id }, data: { rating: 1000 } })
  await both('bank', 'NOT_FOUND', target, 404)
}
