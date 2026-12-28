import { asBot, guildId, linked, member, other } from './discord-link.mjs'

export default async function ({ call, db, users }) {
  const ask = asBot(call)
  const bad = '400 VALIDATION_ERROR'
  const path = 'users/' + member.discordUserId + '/'
  const query = '?guildId=' + guildId
  const pages = ['profile', 'skills', 'turns', 'rank/character_level']
  for (const page of pages) {
    const name = page.split('/')[0]
    await ask(name + '-user', 'users/0/' + page + query, undefined, bad)
    await ask(name + '-guild', path + page + '?guildId=1&extra=2', undefined, bad)
    await ask(name + '-link', path + page + query, undefined, '404 DISCORD_LINK_REQUIRED')
  }
  await linked(db, users.a)
  await ask('other-guild', path + 'profile?guildId=' + other, undefined, '404 DISCORD_LINK_REQUIRED')
  await ask('unsafe', path + 'rank/Bad-name' + query, undefined, bad)
  await ask('long', path + 'rank/' + 'a'.repeat(65) + query, undefined, bad)
  await ask('max', path + 'rank/' + 'a'.repeat(64) + query, undefined, '400 INVALID_CATEGORY')
  await ask('min', path + 'rank/0' + query, undefined, '400 INVALID_CATEGORY')
  const { a } = users
  await db.turnBank.update({ where: { playerId: a.id }, data: { currentTurns: 64800 } })
  await ask('full', path + 'turns' + query)
  await db.turnBank.delete({ where: { playerId: a.id } })
  await ask('no-bank', path + 'turns' + query, undefined, '404 NOT_FOUND')
  await db.playerSkill.deleteMany({ where: { playerId: a.id } })
  await ask('no-skills', path + 'skills' + query)
  await db.account.update({ where: { id: a.accountId }, data: { activePlayerId: null } })
  for (const page of pages)
    await ask(page.split('/')[0] + '-player', path + page + query, undefined, '404 DISCORD_PLAYER_NOT_FOUND')
  const season = await db.season.create({ data: {
    name: 'Old realm', status: 'ended', startsAt: new Date('2026-01-01'), endsAt: new Date('2026-03-01'),
  } })
  const player = await db.player.create({ data: {
    username: 'OldBranch', accountId: a.accountId, seasonId: season.id, activeTitle: 'retired',
  } })
  await db.account.update({ where: { id: a.accountId }, data: { activePlayerId: player.id } })
  await ask('ended', path + 'profile' + query)
  await ask('ended-rank', path + 'rank/character_level' + query)
  await call('ended-unlink', 'a', 'DELETE /discord/link', undefined, { expected: '200' })
}
