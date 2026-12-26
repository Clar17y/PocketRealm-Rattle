export default async function ({ db, users, call, now }) {
  const { a, b } = users
  const team = ['a', 'b']
  const guild = await db.guild.create({ data: {
    name: 'Hill Watch', tag: 'HILL', leaderId: a.id, treasuryTurns: 200000, renown: 17,
    members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: b.id }] },
  } })
  // Synthetic attribute budget and one-HP enemies isolate room rewards.
  await db.player.updateMany({ where: { id: { in: [a.id, b.id] } }, data: {
    attributes: { vitality: 80, strength: 40, dexterity: 20, intelligence: 0, luck: 0, evasion: 20 },
  } })
  const launch = await call('launch', 'a', 'POST /expedition/launch', { tier: 1 })
  const id = launch?.expedition?.id
  if (!id) throw Error('The guild could not launch its expedition')
  const route = 'POST /expedition/' + id
  const read = () => db.guildExpedition.findUniqueOrThrow({ where: { id }, include: { members: true } })
  const { roomDefinitions, totalRooms, themeId } = await read()
  if (!themeId || totalRooms < 2 || roomDefinitions.length !== totalRooms)
    throw Error('The expedition needs multiple rooms and a theme')
  for (const room of roomDefinitions) {
    if (!room.mobs.length) throw Error('A generated expedition room has no enemies')
    for (const mob of room.mobs) {
      mob.hp = 1
      mob.stats.hp = 1
    }
  }
  await db.guildExpedition.update({ where: { id }, data: { roomDefinitions } })
  for (const who of team) {
    const signup = await call('join-' + who, who, route + '/signup')
    if (!signup?.member) throw Error('Expedition signup failed for ' + who)
  }
  const start = await call('start-expedition', 'a', route + '/force-start')
  if (!start?.success) throw Error('The two members could not start the expedition')

  const base = { trash: 5, elite: 8, mini_boss: 12, event: 8, final_boss: 20 }
  let roomTokens = 0
  let balance = 0
  for (const [i, room] of roomDefinitions.entries()) {
    const result = await call('clear-room-' + (i + 1), 'a', route + '/auto-resolve')
    const row = await read()
    const last = i + 1 === totalRooms
    const amount = base[room.roomType]
    if (result?.outcome !== 'cleared' || result.tokensAwarded !== amount + Math.floor(amount / 4) ||
        row.roomDefinitions[i].mobs.some(mob => mob.hp > 0) || row.wipeCount !== 0)
      throw Error('Room ' + (i + 1) + ' was not cleared and rewarded')
    if (last ? row.status !== 'completed' || !row.completedAt || row.nextRoundAt :
        row.status !== 'in_progress' || row.currentRoom !== i + 1 || row.roundNumber !== 0)
      throw Error('The expedition did not advance after room ' + (i + 1))

    // Auto-resolve bonuses go to the player only. Completion doubles base tokens.
    roomTokens += amount
    balance += result.tokensAwarded + (last ? roomTokens : 0)
    if (row.members.length !== 2 || row.members.some(m => m.tokensEarned !== roomTokens * (last ? 2 : 1)) ||
        await db.player.count({ where: { id: { in: [a.id, b.id] }, expeditionTokens: balance } }) !== 2)
      throw Error('The expedition token totals disagree after room ' + (i + 1))
    const updated = await db.guild.findUniqueOrThrow({ where: { id: guild.id } })
    if (updated.xp !== guild.xp + BigInt((i + 1) * 25 + (last ? 100 : 0)) || updated.renown !== guild.renown)
      throw Error('Unexpected guild XP or renown after room ' + (i + 1))
  }

  const history = await call('completed-history', 'a', 'GET /expedition/history')
  const summary = await call('guild-after-conquest', 'a', 'GET /guild')
  if (!history?.expeditions?.some(e => e.id === id && e.status === 'completed') ||
      summary?.guild?.renown !== guild.renown) throw Error('Missing completion history or guild renown')
  for (const who of team) {
    const playerId = users[who].id
    const cooldown = await call('cooldowns-' + who, who, 'GET /expedition/cooldowns')
    const shop = await call('tokens-' + who, who, 'GET /expedition/shop')
    if (!cooldown?.weeklyCooldowns?.[1] || !cooldown.betweenCooldown || cooldown.hasActiveExpedition ||
        !await db.expeditionCooldown.count({ where: { playerId, tier: 1, expiresAt: { gt: now } } }) ||
        shop?.tokens !== balance) throw Error('Missing cooldown or token balance for ' + who)
    const book = await call('bestiary-' + who, who, 'GET /bestiary/expeditions')
    const kills = await db.playerExpeditionBestiary.findMany({ where: { playerId, theme: themeId } })
    if (!book?.themes?.some(t => t.theme === themeId && t.attempted) ||
        kills.reduce((sum, entry) => sum + entry.killCount, 0) !== roomDefinitions.flatMap(r => r.mobs).length)
      throw Error('The expedition bestiary did not record every room for ' + who)
  }
}
