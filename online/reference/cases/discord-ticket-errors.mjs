import { asBot, linked, other } from './discord-link.mjs'
import { actor, tickets, triage, thread } from './discord-support.mjs'

export default async function ({ call, db, users, now }) {
  const ask = asBot(call)
  const bad = '400 VALIDATION_ERROR'
  const status = { ...actor, status: 'needs_info' }
  const actions = { 'triage-message': triage, thread, 'action-context': undefined, status, 'archive-thread': actor }
  const absent = '404 SUPPORT_TICKET_NOT_FOUND'
  for (const [name, body] of Object.entries(actions)) {
    await ask(name + '-id', tickets + 'SUP-lower/' + name, body, bad)
    await ask(name + '-absent', tickets + 'SUP-404/' + name, body, absent)
  }
  for (const limit of ['0', '51', '1.5', 'bad', '2&extra=x'])
    await ask('limit-' + limit, tickets + 'unposted?limit=' + limit, undefined, bad)
  const path = tickets + 'SUP-A/'
  await ask('long', tickets + 'SUP-' + 'A'.repeat(17) + '/action-context', undefined, bad)
  await ask('max', tickets + 'SUP-' + 'Z'.repeat(16) + '/action-context', undefined, absent)
  await ask('short', tickets + 'SUP-/action-context', undefined, bad)
  await ask('triage-fields', path + 'triage-message', { guildId: '1', triageMessageId: 1, triageChannelId: '0', extra: 1 }, bad)
  await ask('thread-fields', path + 'thread', { createdByDiscordUserId: 1, threadId: '2', extra: 1 }, bad)
  await ask('archive-fields', path + 'archive-thread', { actorDiscordUserId: '1', extra: 1 }, bad)
  await ask('status-fields', path + 'status', { actorDiscordUserId: '1', status: 'duplicate', extra: 1 }, bad)
  const data = { source: 'in_game', category: 'other', area: 'other', privacy: 'public_candidate', title: 'Spare ticket',
    description: 'A new request', realmLabel: 'Preseason', reporterAccountId: users.a.accountId, reporterDisplayName: users.a.username }
  const { id } = await db.supportTicket.create({ data: { ...data, publicId: 'SUP-A' } })
  for (const name of ['action-context', 'thread', 'archive-thread'])
    await ask(name + '-mapping', path + name, actions[name], '404 SUPPORT_DISCORD_THREAD_NOT_FOUND')
  await ask('before-triage', tickets + '%20SUP-A%20/status', status)
  await db.supportTicket.create({ data: {
    ...data, publicId: 'SUP-B', createdAt: new Date(+now - 1), reporterAccountId: users.b.accountId,
  } })
  await ask('ordered', tickets + 'unposted')
  await ask('oldest', tickets + 'unposted?limit=1')
  await ask('no-link', tickets + 'SUP-B/triage-message', triage)
  await ask('anonymous', tickets + 'SUP-B/action-context?extra=1')
  await linked(db, users.a)
  await ask('fallback', path + 'triage-message', triage)
  await ask('conflict', path + 'triage-message', { ...triage, triageMessageId: other }, '409 SUPPORT_TRIAGE_MESSAGE_CONFLICT')
  await ask('bind', path + 'thread', thread)
  await ask('different', path + 'thread', { ...thread, threadId: triage.triageChannelId }, '409 SUPPORT_DISCORD_THREAD_CONFLICT')
  await db.supportTicket.update({ where: { id }, data: { discordMessageId: null } })
  await ask('rollback', path + 'triage-message', { ...triage, triageMessageId: other }, '409 SUPPORT_TRIAGE_MESSAGE_CONFLICT')
  await ask('still-unposted', tickets + 'unposted')
  await ask('close', path + 'status', { ...actor, status: 'closed' })
  await ask('no-closed', tickets + 'unposted')
}
