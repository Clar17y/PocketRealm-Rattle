import { levelXp } from '../fixtures.mjs'

export default async function ({ db, users, call, now }) {
  const created = await call('create-season', 'd', 'POST /admin/seasons', {
    name: 'Harvest Cup', startsAt: new Date(now.getTime() - 86400000).toISOString(),
    endsAt: new Date(now.getTime() + 30 * 86400000).toISOString(),
  })
  const seasonId = created?.season?.id
  if (!seasonId) throw Error('Could not create the reward season')
  const admin = action => call(action, 'd', 'POST /admin/seasons/' + seasonId + '/' + action)
  const season = () => db.season.findUniqueOrThrow({ where: { id: seasonId } })
  await admin('bootstrap')
  await admin('activate')
  if ((await season()).status !== 'active') throw Error('The reward season did not open')
  const town = await db.zone.findFirstOrThrow({ where: { seasonId, zoneType: 'town' } })
  const category = 'character_level'
  const entrants = []
  for (const [index, who] of ['a', 'b', 'c'].entries()) {
    const rank = index + 1
    const username = 'Harvest' + users[who].username
    const joined = await call('join-' + who, who, 'POST /auth/join-season', { username }, { bind: who + 'Season' })
    if (joined?.seasonId !== seasonId || !joined.player?.id) throw Error('Could not join the season as ' + who)
    const id = joined.player.id
    const characterLevel = 31 - rank
    // The archive includes every board. Redis breaks score ties by opaque player ID.
    await db.player.update({ where: { id }, data: {
      characterXp: levelXp(characterLevel),
      skills: { updateMany: { where: {}, data: { level: 4 - rank, xp: levelXp(4 - rank) } } },
      characterLevel, currentZoneId: town.id, currentHp: who === 'a' ? 1 : 100, lastHpRegenAt: now,
      gold: 500, tutorialStep: -1, turnBank: { update: { currentTurns: 10000 } },
    } })
    const achievementId = 'harvest_rank_' + rank
    await db.seasonRewardTier.create({ data: {
      seasonId, category, minRank: rank, maxRank: rank, rewards: { achievementId },
    } })
    entrants.push({ who, id, username, rank, characterLevel, achievementId })
  }

  // Leave one entrant free of both match and bet references for a clean merge.
  const [fighter, bettor] = entrants
  await call('season-arena', 'aSeason', 'POST /pvp/challenge', { targetId: users.d.id })
  await call('season-roulette', 'bSeason', 'POST /casino/roulette/bet', {
    betType: 'red', betValue: 'red', amount: 50,
  })
  if (!await db.pvpMatch.count({ where: { attackerId: fighter.id, defenderId: users.d.id } }) ||
      !await db.rouletteBet.count({ where: { playerId: bettor.id, amount: 50 } }))
    throw Error('The seasonal match or roulette bet was not committed')

  // The first standings read populates Redis only for active seasons.
  const board = await call('rank-entrants', 'aSeason', 'GET /leaderboard/character_level?seasonId=' + seasonId)
  for (const { rank, username, characterLevel } of entrants) {
    if (!board?.entries?.some(e => e.username === username && e.rank === rank && e.score === characterLevel))
      throw Error('Missing seasonal rank for ' + username)
  }
  await admin('end')
  if ((await season()).status !== 'ended') throw Error('The season did not end')
  const evaluation = await admin('evaluate-rewards')
  const hall = await call('hall-of-fame', 'a', 'GET /seasons/' + seasonId + '/hall-of-fame')
  if (evaluation?.hallOfFameEntries !== entrants.length) throw Error('Reward evaluation missed a tier')
  for (const { who, username, rank, achievementId } of entrants) {
    if (!hall?.entries?.some(e => e.username === username && e.category === category && e.rank === rank) ||
        !await db.playerAchievement.count({ where: { playerId: users[who].id, achievementId } }))
      throw Error('Missing hall of fame entry or permanent reward for ' + username)
  }

  const merge = await admin('merge')
  if (!Array.isArray(merge?.errors) || merge.merged + merge.errors.length !== entrants.length)
    throw Error('The merge did not account for all seasonal players')
  for (const { who, id, rank } of entrants) {
    const failed = merge.errors.some(error => error.includes(id))
    const archive = await db.seasonArchive.findFirst({ where: { seasonId, accountId: users[who].accountId } })
    const remaining = await db.player.findUnique({ where: { id } })
    if (failed ? who === 'c' || archive || !remaining : remaining || archive?.leaderboardRanks?.[category] !== rank)
      throw Error('Archive and player rows disagree with the merge for ' + who)
    const view = await call('archives-' + who, who, 'GET /auth/season-archives')
    if (!Array.isArray(view?.archives) || view.archives.length !== (failed ? 0 : 1))
      throw Error('The account archive does not reflect the merge for ' + who)
  }
  await call('season-after-merge', 'd', 'GET /admin/seasons')
  if ((await season()).status !== (merge.errors.length ? 'ended' : 'archived'))
    throw Error('Season status does not reflect the merge result')
}
