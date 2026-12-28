import assert from 'node:assert/strict'

export default async function ({ call, users }) {
  const flags = ['notifyPvpAttack', 'notifyPvpScout', 'notifyBossAppeared', 'notifyBossKilled',
    'notifyTurnBankFull', 'notifyExpeditionStarted', 'notifyExpeditionFinished']
  const state = Object.fromEntries(flags.map(flag => [flag, true]))
  function check(settings) {
    for (const flag of flags) assert.equal(settings[flag], state[flag], flag)
  }
  check((await call('defaults', 'a', 'GET /player')).player)
  for (const enabled of [false, true]) {
    for (const flag of flags) {
      state[flag] = enabled
      check(await call((enabled ? 'on-' : 'off-') + flag, 'a', 'PATCH /player/settings', {
        [flag]: enabled, playerId: users.b.id,
      }))
    }
    const suffix = enabled ? 'on' : 'off'
    check((await call('profile-' + suffix, 'a', 'GET /player')).player)
    check((await call('bootstrap-' + suffix, 'a', 'GET /game/bootstrap')).player.player)
    const other = await call('other-' + suffix, 'b', 'GET /player')
    for (const flag of flags) assert.equal(other.player[flag], true)
  }
  check(await call('repeat', 'a', 'PATCH /player/settings', state))
}
