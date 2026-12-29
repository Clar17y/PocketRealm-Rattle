import { asBot, linked } from './discord-link.mjs'
import { report } from './discord-support.mjs'

export default async function ({ call, users, db }) {
  const ask = asBot(call)
  const bad = '400 VALIDATION_ERROR'
  const file = { name: '', contentType: '', url: 'https://example.invalid/test', sizeBytes: 0 }
  const send = (name, fields, expected = bad) => ask(name, 'reports', { ...report, ...fields }, expected)
  await send('unlinked', {}, '404 DISCORD_LINK_REQUIRED')
  await ask('required', 'reports', {}, bad)
  await send('strict', { unexpected: true, discordUserId: 'a', discordGuildId: 'b' })
  await send('choices', { privacy: 'public', category: 'feature', area: 'game' })
  await send('short', { title: ' abcd ', description: ' 123456789 ' })
  const limits = { title: 120, description: 4000, expectedBehavior: 2000, actualBehavior: 2000, reproductionSteps: 3000,
    screen: 80, appVersion: 80, apiVersion: 80, browser: 160, device: 160, requestId: 64, sentryEventId: 64 }
  const strings = delta => Object.fromEntries(Object.entries(limits).map(([key, max]) => [key, ' ' + 'z'.repeat(max + delta) + ' ']))
  await send('long', strings(1))
  await send('files', { attachments: Array(6).fill(file) })
  await send('metadata', { attachments: [
    { name: 'a'.repeat(161), contentType: 'b'.repeat(121), url: 'not a url', sizeBytes: 10000001, extra: 1 },
    { ...file, sizeBytes: -1 }, { ...file, sizeBytes: 1.5 }, {},
  ] })
  await linked(db, users.a)
  await send('min', { title: ' abcde ', description: ' 0123456789 ', attachments: [], screen: ' ' }, '201')
  await send('max', { ...strings(0), attachments: [
    file, file, file, file, { ...file, name: 'a'.repeat(160), contentType: 'b'.repeat(120), sizeBytes: 10000000 },
  ] }, '201')
  await send('repeat', { title: ' abcde ', description: ' 0123456789 ', attachments: [], screen: ' ' }, '201')
}
