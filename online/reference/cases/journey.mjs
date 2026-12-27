import { password } from '../session.mjs'

export default async function ({ db, call, missing }) {
  const email = 'first@example.invalid'
  const account = { username: 'FirstTraveller', email, password }
  await call('register', null, 'POST /auth/register', account, { bind: 'first' })
  await call('duplicate', null, 'POST /auth/register', account)
  await call('wrong-password', null, 'POST /auth/login', { email, password: 'Wrong-Password' })
  const login = await call('login', null, 'POST /auth/login', { email, password }, { bind: 'first' })
  if (!login.accessToken) throw Error('login failed')
  await call('profile', 'first', 'GET /player')
  const { homeTownId: town, currentZoneId: zoneId } =
    await db.player.findUniqueOrThrow({ where: { id: login.player.id } })
  const mob = await db.mobTemplate.findFirstOrThrow({ where: { zoneId, name: 'Field Mouse' } })
  await call('already-here', 'first', 'POST /zones/travel', { zoneId })
  await call('unseen', 'first', 'POST /zones/travel', { zoneId: missing })
  await call('home', 'first', 'POST /zones/travel', { zoneId: town })
  await call('town', 'first', 'POST /exploration/start', { zoneId: town, turns: 100 })
  await call('return', 'first', 'POST /zones/travel', { zoneId })
  await call('too-short', 'first', 'POST /exploration/start', { zoneId, turns: 1 })
  await call('explore', 'first', 'POST /exploration/start', { zoneId, turns: 100 })
  await call('unknown-mob', 'first', 'POST /combat/start', { zoneId, mobTemplateId: missing })
  await call('fight', 'first', 'POST /combat/start', { zoneId, mobTemplateId: mob.id, attackSkill: 'melee' })
  await call('after', 'first', 'GET /player')
}
