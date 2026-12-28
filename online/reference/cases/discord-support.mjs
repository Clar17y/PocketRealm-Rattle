import { asBot, channelId, guildId, linked, member, messageId, other } from './discord-link.mjs'

export const report = {
  ...member, privacy: 'public_candidate', category: 'bug', area: 'combat',
  title: '  Message to mail@example.invalid ' + 'lost '.repeat(16),
  description: 'Bearer example sessionId=test 00000000-0000-4000-8000-000000000000 ' + 'detail '.repeat(32),
  screen: ' Arena ', attachments: [{ name: 'screenshot', url: 'https://example.invalid/one', sizeBytes: 0 }],
}
export const tickets = 'support/tickets/'
export const triage = { guildId, triageChannelId: channelId, triageMessageId: messageId }
export const thread = { threadId: other, createdByDiscordUserId: other }
export const actor = { actorDiscordUserId: other }

export default async function ({ call, db, users }) {
  const ask = asBot(call)
  await linked(db, users.a)
  const { ticket } = await ask('report', 'reports', report, '201')
  const path = tickets + ticket.publicId + '/'
  await ask('unposted', tickets + 'unposted')
  await ask('triage', path + 'triage-message', triage)
  await ask('triage-again', path + 'triage-message', triage)
  await ask('before-thread', path + 'action-context')
  await ask('thread', path + 'thread', thread)
  await ask('thread-again', path + 'thread', thread)
  await ask('move', path + 'triage-message', { ...triage, triageChannelId: other, guildId: channelId })
  await ask('context', path + 'action-context')
  const set = (name, status = name) => ask(name, path + 'status', { ...actor, status })
  await set('needs_info')
  await set('accepted')
  await set('rejected')
  await set('closed')
  await set('closed-again', 'closed')
  await set('security')
  await ask('archive', path + 'archive-thread', actor)
  await ask('archive-again', path + 'archive-thread', actor)
  await ask('reuse', path + 'thread', { ...thread, createdByDiscordUserId: member.discordUserId })
  await ask('after-reuse', path + 'archive-thread', { actorDiscordUserId: member.discordUserId })
  await ask('posted', tickets + 'unposted')
  await db.account.update({ where: { id: users.a.accountId }, data: { activePlayerId: null } })
  const second = await ask('private', 'reports', { ...report, privacy: 'private' }, '201')
  await ask('withheld', tickets + 'unposted?limit=1')
  const next = tickets + second.ticket.publicId + '/'
  await ask('private-triage', next + 'triage-message', triage)
  await ask('archive-before-thread', next + 'archive-thread', actor)
  await ask('unsure', 'reports', { ...report, privacy: 'not_sure' }, '201')
  await ask('also-withheld', tickets + 'unposted?limit=50')
}
