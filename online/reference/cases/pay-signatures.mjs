// The signature covers the exact JSON bytes, including whitespace. Use the lab's fixed time.
import { signed } from '../services.mjs'
import { event, session, webhook } from './pay-checkout.mjs'

export default async function ({ call, users, now }) {
  const seconds = now.getTime() / 1000
  const data = event('evt_signed', session(users.a.id, 'cs_signed'))
  const raw = JSON.stringify({ ...data, note: 'caf\u00e9' }, null, 2) + '\n'
  const padded = bytes => raw + ' '.repeat(bytes - Buffer.byteLength(raw))
  const good = signed(raw)
  const signature = good.headers['stripe-signature']
  const [stamp, tag] = signature.split(',')
  const post = (name, options, expected = '500 INTERNAL_ERROR') =>
    call(name, null, webhook, undefined, { ...options, expected })
  const header = (name, value, expected) =>
    post(name, { raw, headers: { ...good.headers, 'stripe-signature': value } }, expected)
  await header('empty', '', '400 STRIPE_SIGNATURE_MISSING')
  await header('no-time', tag)
  await header('no-tag', stamp)
  await header('other-version', signature.replace('v1=', 'v0='))
  await header('short', stamp + ',v1=abc')
  await header('bad-time', 't=none,' + tag)
  await post('wrong-key', signed(raw, { secret: 'different-fixture' }))
  await post('changed-whitespace', { ...good, raw: raw.trim() })
  await post('bad-json', signed('{'))
  await post('empty-body', signed(''))
  await post('wrong-type', { raw, headers: { ...good.headers, 'content-type': 'text/plain' } })
  await post('old', signed(raw, { at: seconds - 301 }))
  await post('oversize', signed(padded(102401)))
  await call('before-valid', 'a', 'GET /premium/purchases')
  await post('at-limit', signed(raw, { at: seconds - 300 }), '200')
  await post('future', signed(raw, { at: seconds + 301 }), '200')
  await header('second-tag', stamp + ',v1=other,' + tag, '200')
  await header('first-tag', signature + ',v1=other', '200')
  await header('space-after-comma', stamp + ', ' + tag)
  await header('last-time', 't=1,' + signature, '200')
  await header('first-time', signature + ',t=1')
  await post('full-size', signed(padded(102400)), '200')
  await post('raw', good, '200')
  await call('after-valid', 'a', 'GET /premium/purchases')
}
