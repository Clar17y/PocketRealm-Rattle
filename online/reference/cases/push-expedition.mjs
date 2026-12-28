import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'
import { expeditionMember } from '../fixtures.mjs'

export default async function ({ db, users, call, now }) {
  const { a, b, c } = users
  await db.guild.create({ data: {
    name: 'North Ridge', tag: 'RDGE', leaderId: a.id, treasuryTurns: 100000,
    members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: b.id, role: 'officer' }, { playerId: c.id }] },
  } })
  for (const who of ['a', 'b', 'c', 'd'])
    await call('subscribe-' + who, who, 'POST /notifications/subscribe', subscription(who))
  await call('second', 'b', 'POST /notifications/subscribe', subscription('second'))
  await call('skip-invite', 'b', 'PATCH /player/settings', { notifyExpeditionStarted: false })
  await call('skip-result', 'a', 'PATCH /player/settings', { notifyExpeditionFinished: false })

  for (const outcome of ['victory', 'failure']) {
    const victory = outcome === 'victory'
    const { expedition } = await call('launch-' + outcome, victory ? 'a' : 'b', 'POST /expedition/launch',
      { tier: 1 }, { expected: '201' })
    const id = expedition.id
    const route = '/expedition/' + id
    const { roomDefinitions } = await db.guildExpedition.findUniqueOrThrow({ where: { id } })
    // Skip to the final blow or the third wipe. The officer is down in both cases.
    const currentRoom = victory ? roomDefinitions.length - 1 : 0
    if (victory) for (const mob of roomDefinitions[currentRoom].mobs) mob.hp = 0
    await db.guildExpedition.update({ where: { id }, data: {
      currentRoom, roomDefinitions, status: 'in_progress', wipeCount: victory ? 0 : 2,
      members: { create: [a, b].map(player => ({
        ...expeditionMember(player.id), ...(!victory || player === b ? { isKnockedOut: true, currentHp: 0 } : { roomDamage: 100 }),
      })) },
    } })
    const action = victory ? '/force-round' : '/auto-resolve'
    await call(outcome, 'b', 'POST ' + route + action, undefined, { expected: '200' })
    const saved = await db.guildExpedition.findUniqueOrThrow({ where: { id } })
    assert.equal(saved.status, victory ? 'completed' : 'failed')
    assert.equal(saved.wipeCount, victory ? 0 : 3)
    await call('after-' + outcome, 'c', 'GET /expedition/active')
    if (victory) {
      // Both cooldowns expire exactly at the next launch.
      await db.guildExpedition.update({ where: { id }, data: { completedAt: new Date(now.getTime() - 18 * 3600000) } })
      await db.expeditionCooldown.updateMany({ where: { playerId: b.id }, data: { expiresAt: now } })
    }
  }
}
