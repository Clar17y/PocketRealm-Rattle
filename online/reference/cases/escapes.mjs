export default async function ({ db, users, call, now }) {
  const playerId = users.a.id
  const mob = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Crystal Golem', level: 17 } })
  const target = { zoneId: mob.zoneId, mobTemplateId: mob.id }
  const wound = () => db.persistedMob.findFirst({ where: { playerId, ...target } })

  // The first log entry shows starting monster HP if the player opens with defence.
  const rotation = await call('prepare-guard', 'a', 'POST /templates', {
    name: 'Guard then strike',
    slots: ['defend', 'light_attack', 'light_attack', 'light_attack'].map((actionId, sortOrder) => ({ actionId, sortOrder })),
  })
  if (!rotation?.id) throw Error('Could not prepare a guarded opening')
  const missing = new Set(['clean_escape', 'wounded_escape', 'knockout'])
  async function fight(name) {
    const evasion = missing.has('clean_escape') ? 31 : missing.has('wounded_escape') ? 19 : 0
    await db.player.update({ where: { id: playerId }, data: {
      currentZoneId: mob.zoneId, currentHp: 18, lastHpRegenAt: now, currentStamina: 100,
      gold: 20000, isRecovering: false, recoveryCost: null,
      attributes: { evasion, vitality: 0, strength: 0, dexterity: 0, intelligence: 0, luck: 0 },
    } })
    const result = await call(name, 'a', 'POST /combat/start', target)
    const combat = result?.combat
    if (!combat?.log?.length || combat.mobTemplateId !== mob.id) throw Error(name + ' did not fight the golem')
    if (combat.outcome === 'defeat') {
      if (!combat.fleeResult?.outcome) throw Error(name + ' did not resolve the flight')
      missing.delete(combat.fleeResult.outcome)
    }
    return combat
  }

  let metAgain = false
  for (let i = 1; i <= 40; i++) {
    const before = await wound()
    const combat = await fight('flee-golem-' + i)
    if (before && before.currentHp > 0 && before.currentHp < before.maxHp &&
        combat.mobMaxHp === before.maxHp && combat.log[0].combatantBHpAfter === before.currentHp) {
      metAgain = true
    }
    const after = await wound()
    if (!missing.size && metAgain && after && after.currentHp > 0 && after.currentHp < after.maxHp) {
      await db.persistedMob.update({ where: { id: after.id }, data: {
        damagedAt: new Date(now.getTime() - 120 * 60000),
      } })
      const healed = await fight('meet-healed-golem')
      if (healed.log[0].combatantBHpAfter !== healed.mobMaxHp ||
          await db.persistedMob.findUnique({ where: { id: after.id } }))
        throw Error('The aged wound was not cleared before the next fight')
      return
    }
  }
  throw Error('Incomplete flights or wounds. Missing outcomes ' + [...missing].join(', ') +
    ', wounded reencounter ' + metAgain + ', no wound ready to age')
}
