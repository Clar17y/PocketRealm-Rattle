export default async function ({ call, refuse, users, db }) {
  const patch = 'PATCH /player/settings'
  for (const [name, route, body] of [['settings', patch, {}], ['profile', 'GET /player'], ['bootstrap', 'GET /game/bootstrap']]) {
    await refuse(401, 'UNAUTHORIZED', name + '-missing', null, route, body)
    await refuse(401, 'INVALID_TOKEN', name + '-invalid', 'invalid', route, body)
    if (!body) await refuse(404, 'NOT_FOUND', name + '-gone', 'gone', route)
  }
  const bad = (name, body) => refuse(400, 'VALIDATION_ERROR', name, 'a', patch, body)
  await bad('empty', {})
  await bad('unknown', { notify: false })
  await bad('wrong-types', {
    notifyPvpAttack: 'false', notifyPvpScout: 1, notifyBossAppeared: null, notifyBossKilled: [],
    notifyTurnBankFull: 0, notifyExpeditionStarted: {}, notifyExpeditionFinished: 'true',
  })
  const change = { notifyBossKilled: false }
  await bad('mixed', { ...change, notifyBossAppeared: 0 })
  await bad('switches', { ...change, autoSkipKnownCombat: 0, defaultRefiningMax: 1, lowHpWarning: null,
    showNpcDialogue: [], showItemFlavourText: {}, showBestiaryLore: 'no' })
  await bad('rarity', { ...change, confirmRarity: 'old', lootRevealRarity: '', forgeConfirmRarity: 0, homeTownId: 'bad' })
  const levels = (speed, turns, heal) => ({ ...change, combatLogSpeedMs: speed, explorationSpeedMs: speed,
    defaultExploreTurns: turns, quickRestHealPercent: heal })
  await bad('below', levels(99, 99, 24))
  await bad('above', levels(1001, 2501, 101))
  await bad('step', levels(101, 101, 26))
  await bad('fraction', levels(100.5, 100.5, 25.5))
  await refuse(500, 'INTERNAL_ERROR', 'gone', 'gone', patch, change)
  const town = { ...change, homeTownId: users.a.homeTownId }
  await refuse(500, 'INTERNAL_ERROR', 'gone-town', 'gone', patch, town)
  await refuse(400, 'NOT_IN_ZONE', 'away', 'a', patch, town)
  await refuse(400, 'NOT_A_TOWN', 'wild', 'a', patch, { ...change, homeTownId: users.a.currentZoneId })
  await call('unchanged', 'a', 'GET /player')
  await db.player.update({ where: { id: users.a.id }, data: { currentZoneId: town.homeTownId } })
  await call('lower', 'a', patch, { ...town, ...levels(100, 100, 25), confirmRarity: 'none',
    lootRevealRarity: 'common', forgeConfirmRarity: 'uncommon' }, { expected: '200' })
  await call('upper', 'a', patch, { ...levels(1000, 2500, 100), confirmRarity: 'rare',
    lootRevealRarity: 'epic', forgeConfirmRarity: 'legendary' }, { expected: '200' })
}
