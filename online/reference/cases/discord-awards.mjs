import assert from 'node:assert/strict'
import { asBot, channelId, member, other } from './discord-link.mjs'
import { message } from './discord-xp.mjs'

export default async function ({ call, db }) {
  const ask = asBot(call)
  // These step names fix the two endpoint draws in the request stream.
  const grant = (name, fields) => ask(name, 'xp/messages', { ...message, ...fields })
  const low = await grant('minimum-3', {})
  assert.equal(low.result.xpGranted, 5)
  const high = await grant('maximum-1', { messageId: other, messageFingerprint: 'f'.repeat(64) })
  assert.equal(high.result.xpGranted, 12)
  const id = high.result.profileId
  await db.discordCommunityProfile.update({ where: { id }, data: { xp: 2147483647 } })
  await ask('too-much', 'xp/messages', { ...message, messageId: channelId, messageFingerprint: '0'.repeat(64) },
    '500 INTERNAL_ERROR')
  await db.discordCommunityProfile.update({ where: { id }, data: { xp: 0 } })
  await grant('retry', { messageId: channelId, messageFingerprint: '0'.repeat(64) })
  await grant('second-user', { discordUserId: other, messageId: member.discordUserId })
}
