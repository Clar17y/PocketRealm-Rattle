// Admin grant boundaries and the audit in the same transaction.
import assert from 'node:assert/strict'

export default async function ({ users, call, refuse, missing }) {
  const playerId = users.a.id
  const grant = 'POST /admin/premium/grant'
  const list = 'GET /admin/premium/purchases/'
  const one = { playerId, days: 1 }
  for (const [name, body] of [
    ['list', []], ['missing', {}], ['wrong-types', { playerId: 7, days: '1', reason: false }],
    ['empty-player', { ...one, playerId: '' }], ['fraction', { ...one, days: 1.5 }],
    ['zero', { ...one, days: 0 }], ['too-many', { ...one, days: 3651 }],
    ['null-reason', { ...one, reason: null }], ['empty-reason', { ...one, reason: '' }],
    ['blank-reason', { ...one, reason: '  \t  ' }], ['long-reason', { ...one, reason: 'x'.repeat(501) }],
  ]) await refuse(400, 'VALIDATION_ERROR', name, 'd', grant, body)

  await refuse(404, 'NOT_FOUND', 'unknown', 'd', grant, { ...one, playerId: missing })
  await refuse(404, 'NOT_FOUND', 'space', 'd', grant, { ...one, playerId: ' ' })
  await call('unknown-history', 'd', list + missing, undefined, { expected: '200' })
  await call('space-history', 'd', list + '%20', undefined, { expected: '200' })
  await call('broken-encoding', 'd', list + '%ZZ')
  await call('retired-history', 'retired', list + playerId, undefined, { expected: '200' })
  await refuse(500, 'INTERNAL_ERROR', 'audit-failed', 'retired', grant, one)
  assert.deepEqual(await call('rolled-back', 'd', list + playerId), { purchases: [] })
  await call('unchanged', 'a', 'GET /premium/status')

  await call('one-day', 'd', grant, { ...one, extra: true }, { expected: '200' })
  await call('one-letter', 'd', grant, { ...one, reason: ' x ' }, { expected: '200' })
  await call('maximum', 'd', grant, { playerId, days: 3650, reason: ' ' + 'x'.repeat(500) + ' ' }, { expected: '200' })
  const own = await call('own', 'a', 'GET /premium/purchases')
  assert.deepEqual(await call('encoded-player', 'd', list + playerId.replaceAll('-', '%2D')), own)
  await call('self-grant', 'd', grant, { ...one, playerId: users.d.id }, { expected: '200' })
  await call('self-history', 'd', list + users.d.id, undefined, { expected: '200' })
}
