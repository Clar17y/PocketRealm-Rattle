import { load } from '../storage.mjs'

export default async function ({ call, missing }) {
  const { included, guards } = load('routes.json')
  const concrete = path => path.replace(/:([a-zA-Z]+)/g, (_, name) => {
    if (name === 'num') return '1'
    if (name === 'publicId') return 'SUP-00000000'
    return missing
  })
  for (const key of included) {
    const policy = guards[key]
    const path = key.replace('/api/v1', '')
    const route = concrete(path)
    const test = (label, who, url = route) =>
      call(label + ' ' + path, who, url, /^(POST|PATCH|PUT) /.test(url) ? {} : undefined)
    if (policy.includes('authenticate')) {
      await test('missing', null)
      await test('invalid', 'invalid')
    }
    if (policy.includes('requireAdmin')) await test('nonadmin', 'a')
    if (policy.includes('requireActiveSeason')) {
      await test('unavailable', 'unavailable')
      await test('ended', 'c')
    }
    const actor = policy.includes('requireAdmin') ? 'd' : 'a'
    if (path.includes(':')) await test('malformed-path', actor, path.replace(/:\w+/g, 'bad'))
    if (path.includes(':') || !path.startsWith('GET ') || /chat|estimate/.test(path))
      await test('empty', actor)
  }
  await call('expired', 'expired', 'GET /player')
  await call('deleted-player', 'gone', 'GET /player')
  await call('deleted-account-resend', 'gone', 'POST /auth/resend-verification', {})
  await call('deleted-account-email', 'gone', 'POST /auth/change-email',
    { email: 'gone@example.invalid', password: 'irrelevant' })
  await call('deleted-account-password', 'gone', 'POST /auth/change-password',
    { currentPassword: 'irrelevant', newPassword: 'New-Test-Password' })
}
