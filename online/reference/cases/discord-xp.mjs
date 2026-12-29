import { asBot, channelId, guildId, member, messageId, other } from './discord-link.mjs'

export const message = { ...member, channelId, messageId, messageFingerprint: 'a0'.repeat(32) }
export const adjustment = {
  discordGuildId: guildId, actorDiscordUserId: other, targetDiscordUserId: member.discordUserId,
  amount: 100, reason: '  Weekly event  ',
}
export const role = { ...member, roleId: channelId, level: 1 }

export default async function ({ call, db, now }) {
  const ask = asBot(call)
  const adjust = (name, amount) => ask(name, 'xp/adjustments', { ...adjustment, amount })
  await adjust('absent-zero', 0)
  await adjust('absent-negative', -1)
  const { result } = await ask('grant', 'xp/messages', message)
  const receipt = { ...role, profileId: result.profileId }
  await ask('sync', 'xp/role-sync', receipt)
  await ask('sync-again', 'xp/role-sync', receipt)
  await ask('sync-explicit', 'xp/role-sync', { ...receipt, level: 99, syncedAt: '2026-06-16T23:59:59.999Z' })
  await adjust('top-up', 99 - result.xpGranted)
  const change = data => db.discordCommunityProfile.update({ where: { id: result.profileId }, data })
  await change({ dailyXp: 499 })
  const last = { ...message, messageId: other, messageFingerprint: 'b'.repeat(64) }
  await ask('last-point', 'xp/messages', last)
  await adjust('raise', 300)
  await adjust('raise-again', 300)
  await adjust('unchanged', 0)
  await adjust('demote', -301)
  await adjust('clamp', -500)
  await adjust('zero', -1)
  await change({ dailyXpDate: new Date(+now - 86400000) })
  await ask('new-day', 'xp/messages', { ...message, messageId: channelId, messageFingerprint: 'c'.repeat(64) })
  await ask('create', 'xp/adjustments', { ...adjustment, targetDiscordUserId: other })
}
