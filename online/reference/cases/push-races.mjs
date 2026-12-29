import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'
import { stateFixtures } from '../fixtures.mjs'

export default async function ({ db, users, race, call, now }) {
  const { a, b, c } = users
  const { setZone, setTurns } = stateFixtures(db)
  const add = 'POST /notifications/subscribe'
  const remove = 'DELETE /notifications/unsubscribe'
  const status = 'GET /notifications/status'
  const prefs = 'PATCH /player/settings'
  const phone = subscription('phone')
  const tablet = subscription('tablet')
  const where = { playerId: b.id }
  await race('add-twice', [['b', add, phone], ['b', add, phone]])
  assert.equal(await db.pushSubscription.count({ where }), 1)
  await race('read-twice', [['b', status], ['b', status]])
  await race('share', [['b', add, tablet], ['a', add, phone]])
  await race('mute-twice', [['b', prefs, { notifyPvpScout: false }], ['b', prefs, { notifyPvpScout: false }]])
  await race('profiles', [['a', 'GET /player'], ['b', 'GET /player']])
  await race('bootstrap', [['a', 'GET /game/bootstrap'], ['b', 'GET /game/bootstrap']])
  await setZone(a, a.homeTownId)
  await setZone(c, c.homeTownId)
  const scout = 'POST /pvp/scout'
  const target = { targetId: b.id }
  await call('muted', 'a', scout, target)
  await call('restore', 'b', prefs, { notifyPvpScout: true })
  await race('two-scouts', [['a', scout, target], ['c', scout, target]])
  await race('remove-twice', [['b', remove, phone], ['b', remove, phone]])
  assert.equal(await db.pushSubscription.count({ where }), 1)
  await call('remaining', 'a', scout, target)
  await race('last-devices', [['a', remove, phone], ['b', remove, tablet]])
  await race('empty', [['b', status], ['a', status]])
  await call('subscribe-again', 'b', add, phone)
  // The cap has a preference but no browser producer.
  await setTurns(b, 64799, { lastRegenAt: new Date(now.getTime() - 3600000), regenProgress: 0 })
  const turns = await call('full-bank', 'b', 'GET /turns')
  assert.equal(turns.currentTurns, 64800)
  await call('disable-full', 'b', prefs, { notifyTurnBankFull: false })
  await call('full-again', 'b', 'GET /turns')
}
