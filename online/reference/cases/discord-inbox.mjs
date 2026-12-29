import assert from 'node:assert/strict'
import { asBot, linked, member, other } from './discord-link.mjs'
import { tickets, triage } from './discord-support.mjs'

export default async function ({ call, users, db, now }) {
  const ask = asBot(call)
  await linked(db, users.a, other)
  const data = Array.from({ length: 51 }, (_, i) => ({
    publicId: 'SUP-Q' + i, category: 'other', area: 'other', privacy: 'public_candidate',
    reporterAccountId: users.a.accountId, reporterDisplayName: users.a.username, realmLabel: 'Preseason',
    source: 'discord', discordReporterGuildId: member.discordGuildId, discordReporterUserId: member.discordUserId,
    createdAt: new Date(+now - 1000 + i), status: i % 2 ? 'new' : 'needs_info',
    sensitivityFlags: ['personal_data'], title: 'T'.repeat(i === 0 ? 80 : 81), description: 'D'.repeat(i === 0 ? 240 : 241),
  }))
  await db.supportTicket.createMany({ data })
  const poll = tickets + 'unposted'
  assert.equal((await ask('default', poll)).tickets.length, 10)
  assert.equal((await ask('max', poll + '?limit=50')).tickets.length, 50)
  const path = tickets + 'SUP-Q0/'
  await ask('original-reporter', path + 'triage-message', triage)
  const { ticket } = await ask('context', path + 'action-context')
  assert.equal(ticket.reporterDiscordUserId, member.discordUserId)
  await ask('next', poll + '?limit=1')
}
