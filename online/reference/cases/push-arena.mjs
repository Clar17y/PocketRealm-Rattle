// Browser messages about the Arena. A stand-in answers for the push services of the browsers.
import { subscription } from '../services.mjs'

export default async function ({ call, users }) {
  const { a, b } = users
  await call('status', 'b', 'GET /notifications/status')
  await call('subscribe-phone', 'b', 'POST /notifications/subscribe', subscription('b-phone'))
  await call('subscribe-gone', 'b', 'POST /notifications/subscribe', subscription('b-gone', 410))
  await call('travel', 'a', 'POST /zones/travel', { zoneId: a.homeTownId })
  await call('scout', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('scout-again', 'a', 'POST /pvp/scout', { targetId: b.id })
  await call('no-more-scouts', 'b', 'PATCH /player/settings', { notifyPvpScout: false })
  await call('scout-unnoticed', 'a', 'POST /pvp/scout', { targetId: b.id })
}
