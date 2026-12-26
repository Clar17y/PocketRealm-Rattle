// Reuse the exact inputs and preconditions of the main suites. The only
// additional clients are four PostgreSQL writers changing regeneration progress.
// These plans are used only during recording. Replay needs no original handlers.
import { applyRows, delta, load } from '../storage.mjs'

const sources = {
  admin: ['admin-turns-grant'],
  boss: ['boss-signup-concurrent-ab'],
  casino: ['exchange-success-a'],
  combat: ['start-melee-victory', 'auto-resolve-room-1'],
  crafting: ['craft-no-turns', 'forge-upgrade-no-turns', 'forge-reroll-no-turns',
    'salvage-no-turns', 'salvage-batch-no-turns'],
  expedition: ['expedition-recover-ko-success', 'expedition-signup-2-b'],
  forage: ['mine-partial', 'hp-rest-success', 'hp-recover-success', 'resources-rest-stamina'],
  guild: ['guild-create-a', 'guild-project-turns-player-a'],
  inventory: ['repair-damaged', 'repair-equipped-damaged'],
  player: ['skillpoints-respec-success'],
  pvp: ['scout-b', 'challenge-a-vs-b'],
  quests: ['ach-claim-turns'],
  travel: ['wild-travel', 'explore'],
}

export default context => withTurnBank(context, 'competing')

export async function withTurnBank({ store, users, call, refuse }, mode) {
  const base = await store.snapshot()
  for (const [suite, cases] of Object.entries(sources)) {
    const { steps } = load(suite + '.json.gz')
    const state = structuredClone(base)
    const pending = new Set(cases)
    for (const step of steps) {
      applyRows(state, store.tables, step.setup)
      if (pending.delete(step.name)) {
        const { method, url, who, body } = step.requests[0]
        const actor = users[who].id
        const key = JSON.stringify([actor])
        const original = state.turn_banks[key]
        // Restore ample funds for the insufficient-balance examples.
        const bank = { ...original, current_turns: Math.max(10000, original.current_turns) }
        const target = { ...state, turn_banks: { ...state.turn_banks, [key]: bank } }
        const route = method + ' ' + url.slice('/api/v1'.length)
        const label = suite + '-' + step.name
        // A write can get through between competing commits. Keep those replies
        // and restore the same preconditions before asking for the conflict again.
        for (let attempt = 1; ; attempt++) {
          await store.apply(delta(await store.snapshot(), target))
          if (mode === 'missing') await store.db.turnBank.delete({ where: { playerId: actor } })
          const name = attempt === 1 ? label : label + '-retry-' + attempt
          const result = mode === 'missing'
            ? await refuse(404, 'NOT_FOUND', name, who, route, body)
            : await call(name, who, route, body, { contend: true })
          if (mode === 'missing' || result?.error?.code === 'TURN_STATE_CHANGED') break
          if (result?.error || attempt === 12) throw Error('Missing turn conflict for ' + name)
        }
      }
      applyRows(state, store.tables, step.rows)
      if (!pending.size) break
    }
    if (pending.size) throw Error('Missing source steps in ' + suite + ': ' + [...pending])
  }
}
