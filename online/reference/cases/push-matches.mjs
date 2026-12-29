import assert from 'node:assert/strict'
import { subscription } from '../services.mjs'
import { stateFixtures } from '../fixtures.mjs'

export default async function ({ db, users, call, refuse, now }) {
  const { a, b, c, d } = users
  const { setZone, setTurns } = stateFixtures(db)
  const challenge = 'POST /pvp/challenge'
  for (const who of ['a', 'b', 'c', 'd']) {
    await call('device-' + who, who, 'POST /notifications/subscribe', subscription(who))
    await setZone(users[who], users[who].homeTownId)
  }

  // Two defending templates run out the round limit without a winner.
  for (const player of [a, b]) {
    await db.combatTemplate.updateMany({ where: { playerId: player.id }, data: { isActive: false } })
    await db.combatTemplate.create({ data: {
      playerId: player.id, name: 'Hold', isActive: true, slots: { create: { sortOrder: 0, actionId: 'defend' } },
    } })
  }
  const draw = await call('draw', 'a', challenge, { targetId: b.id }, { expected: '200' })
  assert.equal(draw.isDraw, true)
  await setTurns(b, 249, { lastRegenAt: now, regenProgress: 0 })
  await refuse(400, 'INSUFFICIENT_TURNS', 'revenge-short', 'b', challenge, { targetId: a.id })
  await setTurns(b, 250)
  const revenge = await call('revenge', 'b', challenge, { targetId: a.id }, { expected: '200' })
  assert.equal(revenge.isRevenge, true)
  assert.equal(revenge.turnsSpent, 250)

  // A winning attacker fails during achievement tracking after the match commits.
  // 160 points are all that a hero can have earned.
  await db.player.update({ where: { id: c.id }, data: { attributes: { strength: 100, dexterity: 60 } } })
  await db.playerSkill.updateMany({ where: { playerId: c.id, skillType: 'melee' }, data: { level: 90 } })
  const target = { targetId: d.id }
  await refuse(500, 'INTERNAL_ERROR', 'winner', 'c', challenge, target)
  const win = await db.pvpMatch.findFirstOrThrow({ where: { attackerId: c.id, defenderId: d.id } })
  assert.equal(win.winnerId, c.id)
  await refuse(400, 'ON_COOLDOWN', 'winner-repeat', 'c', challenge, target)

  // A bot skips that achievement update, so a winning attack can reach delivery.
  await db.player.update({ where: { id: d.id }, data: { isBot: true } })
  await db.pvpCooldown.updateMany({ where: { attackerId: c.id }, data: { expiresAt: now } })
  const bot = await call('beat-bot', 'c', challenge, target, { expected: '200' })
  assert.equal(bot.winnerId, c.id)
}
