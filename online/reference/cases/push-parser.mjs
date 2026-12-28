import { subscription } from '../services.mjs'

export default async function ({ call, refuse }) {
  const add = 'POST /notifications/subscribe'
  const device = subscription('size')
  const headers = { 'content-type': 'application/json' }
  const body = JSON.stringify(device).padEnd(100 * 1024)
  await refuse(500, 'INTERNAL_ERROR', 'blocked', 'a', add, device, { headers: { origin: 'https://other.example.invalid' } })
  await refuse(500, 'INTERNAL_ERROR', 'over', 'a', add, undefined, { headers, raw: body + ' ' })
  await call('empty', 'a', 'GET /notifications/status')
  await call('exact', 'a', add, undefined, { headers, raw: body, expected: '200' })
  await call('set', 'a', 'GET /notifications/status')
  await refuse(400, 'VALIDATION_ERROR', 'no-content', 'a', add)
  await refuse(400, 'VALIDATION_ERROR', 'no-delete-body', 'a', 'DELETE /notifications/unsubscribe')
  await refuse(500, 'INTERNAL_ERROR', 'primitive', 'a', add, undefined, { headers, raw: 'null' })
  await call('preserved', 'a', 'GET /notifications/status')
}
