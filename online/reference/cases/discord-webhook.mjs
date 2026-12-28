import assert from 'node:assert/strict'
import { asBot, linked } from './discord-link.mjs'
import { report } from './discord-support.mjs'

export default async function ({ answer, call, db, users }) {
  await linked(db, users.a)
  const ask = asBot(call)
  const replies = {
    empty: { status: 204 },
    missing: { status: 200, body: {} },
    text: { status: 200, text: 'received' },
    rejected: { status: 400, body: { message: 'Rejected' } },
    limited: { status: 429, body: { retry_after: 1 } },
    unavailable: { status: 503, text: 'unavailable' },
    broken: {},
  }
  const form = { title: 'A lost map', description: 'The map disappeared.', category: 'bug', area: 'other', privacy: 'private' }
  for (const [name, reply] of Object.entries(replies)) {
    answer('discord', 'POST /api/webhooks/1/local-fixture', reply)
    await ask(name, 'reports', report, '201')
    answer('discord', 'POST /api/webhooks/1/local-fixture', reply)
    await call('web-' + name, 'b', 'POST /support/tickets', form, { expected: '201' })
  }
  assert.equal(await db.supportTicket.count({ where: { discordMessageId: null } }), 2 * Object.keys(replies).length)
}
