import { subscription } from '../services.mjs'

export default async function ({ call, refuse }) {
  const add = 'POST /notifications/subscribe'
  const remove = 'DELETE /notifications/unsubscribe'
  const status = 'GET /notifications/status'
  const { endpoint, keys } = subscription('fields')
  for (const [name, route, body] of [['status', status], ['add', add, {}], ['remove', remove, {}]]) {
    await refuse(401, 'UNAUTHORIZED', name + '-missing', null, route, body)
    await refuse(401, 'UNAUTHORIZED', name + '-prefix', null, route, body, { headers: { authorization: 'Basic invalid' } })
    await refuse(401, 'INVALID_TOKEN', name + '-invalid', 'invalid', route, body)
    await refuse(401, 'INVALID_TOKEN', name + '-expired', 'expired', route, body)
  }
  for (const [name, route] of [['add', add], ['remove', remove]]) {
    const invalid = (label, body) => refuse(400, 'VALIDATION_ERROR', name + '-' + label, 'a', route, body)
    await invalid('array', [])
    await invalid('empty', {})
    await invalid('type', { endpoint: 7, keys })
    await invalid('relative', { endpoint: '/local', keys })
    await invalid('empty-url', { endpoint: '', keys })
    await refuse(500, 'INTERNAL_ERROR', name + '-broken-json', null, route, {}, { raw: '{' })
  }
  for (const [name, value] of [
    ['absent', undefined], ['null', null], ['array', []], ['missing-fields', {}],
    ['wrong-types', { p256dh: false, auth: 1 }], ['empty-fields', { p256dh: '', auth: '' }],
    ['missing-auth', { p256dh: 'x' }], ['missing-key', { auth: 'x' }],
  ]) await refuse(400, 'VALIDATION_ERROR', name, 'a', add, { endpoint, keys: value })
  await call('gone-status', 'gone', status, undefined, { expected: '200' })
  await refuse(500, 'INTERNAL_ERROR', 'gone-add', 'gone', add, { endpoint, keys })
  await call('gone-remove', 'gone', remove, { endpoint }, { expected: '200' })
  await call('unchanged', 'a', status)
}
