import assert from 'node:assert/strict'
import { asBot, member, other } from './discord-link.mjs'
import { botRoutes } from './discord-guards.mjs'

export default async function ({ race, db, users, call }) {
  // The batch helper has no header option. Check the guard in both concurrent requests.
  for (const route of botRoutes()) {
    const request = [null, route, route.startsWith('POST') ? {} : undefined]
    const replies = await race(route, [request, request])
    for (const reply of replies) assert.equal(reply.error.code, 'BOT_UNAUTHORIZED')
  }
  // Existing titles keep two independent claims from racing to announce in the same zone.
  const ask = asBot(call)
  const first = await ask('first', 'link-codes', member, '201')
  const second = await ask('second', 'link-codes', { ...member, discordUserId: other }, '201')
  await db.playerAchievement.createMany({ data: [users.a, users.b].map(player => ({
    playerId: player.id, achievementId: 'discord_linked', rewardClaimed: true,
  })) })
  const claim = (who, code) => [who, 'POST /discord/link', { code }]
  const results = await race('claim', [claim('a', first.code), claim('b', second.code)])
  assert.equal(results[0].link.discordUserId, member.discordUserId)
  assert.equal(results[1].link.discordUserId, other)
  await race('used', [claim('a', first.code), claim('b', first.code)])
  await race('read', [['a', 'GET /discord/link'], ['a', 'GET /discord/link']])
  await race('unlink', [['a', 'DELETE /discord/link'], ['b', 'DELETE /discord/link']])
  await race('gone', [['a', 'DELETE /discord/link'], ['a', 'DELETE /discord/link']])
}
