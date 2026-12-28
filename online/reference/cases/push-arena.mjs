// Browser messages about the Arena. A stand-in answers for the push services of the browsers.
import { subscription } from '../services.mjs'

export default async function ({ call, users, db, now }) {
  const { a, b, d } = users
  await call('status', 'b', 'GET /notifications/status')
  await call('subscribe-phone', 'b', 'POST /notifications/subscribe', subscription('b-phone'))
  await call('subscribe-gone', 'b', 'POST /notifications/subscribe', subscription('b-gone', 410))
  await call('travel', 'a', 'POST /zones/travel', { zoneId: a.homeTownId })
  await call('scout', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('scout-again', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('no-more-scouts', 'b', 'PATCH /player/settings', { notifyPvpScout: false })
  await call('scout-unnoticed', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('subscribe-attacker', 'a', 'POST /notifications/subscribe', subscription('a-phone'))
  await call('scout-self', 'a', 'POST /pvp/scout', { targetId: a.id }, { expected: '200' })
  await call('scout-no-device', 'a', 'POST /pvp/scout', { targetId: users.c.id }, { expected: '200' })
  // A wounded challenger avoids the separate error when the attacker wins.
  await db.player.updateMany({ where: { id: { in: [a.id, d.id] } }, data: {
    currentHp: 1, lastHpRegenAt: now, currentZoneId: a.homeTownId,
  } })
  await call('challenge', 'a', 'POST /pvp/challenge', { targetId: b.id }, { expected: '200' })
  await call('only-scouts', 'b', 'PATCH /player/settings', { notifyPvpScout: true, notifyPvpAttack: false })
  await call('challenge-unnoticed', 'd', 'POST /pvp/challenge', { targetId: b.id }, { expected: '200' })
  await call('scout-restored', 'a', 'POST /pvp/scout', { targetId: b.id }, { expected: '200' })
}
