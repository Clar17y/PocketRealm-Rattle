// The parser runs before authentication. Keep malformed bytes alongside JSON cases.
export default async function ({ call }) {
  const headers = { 'content-type': 'application/json' }
  await call('origin-denied', 'a', 'GET /player', undefined, { headers: { origin: 'https://other.example.invalid' } })
  await call('allowed-origin', 'a', 'GET /player', undefined, { headers: { origin: 'http://localhost:3002' } })
  await call('basic-instead-of-bearer', null, 'GET /player', undefined,
    { headers: { authorization: 'Basic invalid' } })
  for (const [name, raw] of [
    ['unterminated', '{"turns":'], ['scalar', '123'], ['null', 'null'], ['array', '[]'],
    ['oversize', JSON.stringify({ value: 'x'.repeat(102401) })],
  ]) await call(name, 'a', 'PATCH /player/settings', undefined, { headers, raw })
  await call('wrong-media-type', 'a', 'PATCH /player/settings', undefined, {
    headers: { 'content-type': 'text/plain' }, raw: '{"combatLogSpeedMs":400}',
  })
}
