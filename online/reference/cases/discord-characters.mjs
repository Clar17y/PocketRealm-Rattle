import { asBot, guildId, linked, member } from './discord-link.mjs'

export default async function ({ call, db, users, now }) {
  const ask = asBot(call)
  const { a } = users
  await linked(db, a)
  const read = (name, page) => ask(name, 'users/' + member.discordUserId + '/' + page + '?guildId=' + guildId)
  await read('profile', 'profile')
  await read('turns', 'turns')
  await read('skills', 'skills')
  await read('rank', 'rank/character_level')
  await read('cached', 'rank/character_level')
  await read('unranked', 'rank/boss_damage')
  await db.player.update({ where: { id: a.id }, data: { activeTitle: 'discord_linked' } })
  await read('title', 'profile')
  await db.playerSkill.updateMany({ where: { playerId: a.id, skillType: 'mining' }, data: { level: 21, xp: 1 } })
  await db.playerSkill.updateMany({ where: { playerId: a.id, skillType: 'magic' }, data: { xp: 9007199254740993n } })
  await read('ordered', 'skills')
  await db.turnBank.update({ where: { playerId: a.id }, data: {
    currentTurns: 1, lastRegenAt: new Date(+now - 123456), regenProgress: 50,
  } })
  await read('accruing', 'turns')
  const premium = premiumExpiresAt => db.account.update({ where: { id: a.accountId }, data: { isPremium: true, premiumExpiresAt } })
  await premium(new Date(+now + 1))
  await read('champion', 'turns')
  await premium(now)
  await read('expired', 'turns')
}
