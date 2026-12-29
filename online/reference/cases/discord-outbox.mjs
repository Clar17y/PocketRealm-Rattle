import assert from 'node:assert/strict'
import { asBot, member } from './discord-link.mjs'
import { pending, ack } from './discord-notices.mjs'

export default async function ({ call, db, now }) {
  const ask = asBot(call)
  const events = Array.from({ length: 51 }, (_, i) => ({
    ...member, type: 'turns_capped', payload: { currentTurns: 64800, bankCap: 64800, username: 'Oak' },
    createdAt: new Date(+now - 1000 + i), attempts: i === 1 ? 2147483647 : 0,
  }))
  await db.discordNotificationEvent.createMany({ data: events })
  const batch = await ask('default', pending)
  assert.equal(batch.events.length, 50)
  const [first, second] = batch.events
  const receipt = { deliveredIds: [first.id], failedIds: [second.id] }
  await ask('partial', ack, receipt, '500 INTERNAL_ERROR')
  const { events: left } = await ask('next', pending + '?limit=1')
  assert.equal(left[0].id, second.id)
  await db.discordNotificationEvent.update({ where: { id: second.id }, data: { attempts: 4 } })
  await ask('retry', ack, receipt)
  await ask('remainder', pending + '?limit=50')
}
