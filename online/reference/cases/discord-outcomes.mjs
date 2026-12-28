import assert from 'node:assert/strict'
import { asBot, linked, other } from './discord-link.mjs'
import { challenge, accept } from './discord-duels.mjs'

export default async function ({ call, db, users }) {
  const ask = asBot(call)
  const { a, b } = users
  await linked(db, a)
  await linked(db, b, other)
  const defend = async player => {
    await db.combatTemplate.updateMany({ where: { playerId: player.id }, data: { isActive: false } })
    await db.combatTemplate.create({ data: {
      playerId: player.id, name: 'Wait', isActive: true, slots: { create: [{ sortOrder: 0, actionId: 'defend' }] },
    } })
  }
  const fight = async name => {
    const { duel } = await ask('start-' + name, 'duels', challenge, '201')
    const path = 'duels/' + duel.id + '/'
    const result = await ask(name, path + 'resolve', accept)
    assert.equal(result.duel.summary.outcome, name)
    await ask(name + '-page', path + 'replay?page=2')
  }
  await defend(b)
  await fight('victory')
  await defend(a)
  await fight('draw')
}
