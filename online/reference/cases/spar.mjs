// Same-account/player-ID fixtures specifically exercise the older spar path.
export default async function ({ db, users, call, refuse, now }) {
  const { a, b } = users
  const relation = await db.friendship.create({
    data: { senderId: a.id, receiverId: b.id, status: 'accepted', acceptedAt: now },
  })
  const spar = name => call(name, 'a', 'POST /friends/' + relation.id + '/spar')
  await db.player.update({ where: { id: a.id }, data: { isRecovering: true, currentHp: 0 } })
  await spar('recovering')
  await db.player.update({ where: { id: a.id }, data: { isRecovering: false, currentHp: 100 } })
  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 0 } })
  await spar('too-few-turns')
  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 10000 } })
  await refuse(409, 'TURN_STATE_CHANGED', 'contended-spar', 'a', 'POST /friends/' + relation.id + '/spar', undefined, { contend: true })
  await spar('fight')
  // Defensive state: a normal block removes the friendship in the same transaction.
  await db.playerBlock.create({ data: { blockerId: b.id, blockedId: a.id } })
  await spar('blocked')
}
