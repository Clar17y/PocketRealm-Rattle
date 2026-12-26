export default async function ({ db, users, call, now, missing }) {
  const { a } = users

  // --- Initial Empty State & Default Active Fallback ---
  await call('list-initial', 'a', 'GET /templates')
  await call('active-default-fallback', 'a', 'GET /templates/active')

  // --- Validation & Domain Refusals on Create ---
  await call('create-empty-slots', 'a', 'POST /templates', { name: 'Empty', slots: [] })
  await call('create-missing-then-action', 'a', 'POST /templates', {
    name: 'Bad Slot',
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      condition: { type: 'resource_below', resource: 'hp', threshold: 50 },
    }],
  })
  await call('create-missing-resource', 'a', 'POST /templates', {
    name: 'Bad Cond',
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      condition: { type: 'resource_below' },
      thenActionId: 'use_hp_potion',
    }],
  })
  await call('create-missing-effect-name', 'a', 'POST /templates', {
    name: 'Bad Buff Cond',
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      condition: { type: 'has_buff' },
      thenActionId: 'defend',
    }],
  })
  await call('create-unknown-action', 'a', 'POST /templates', {
    name: 'Unknown Action',
    slots: [{ sortOrder: 0, actionId: 'meteor_swarm' }],
  })
  await call('create-unavailable-action', 'a', 'POST /templates', {
    name: 'Locked Action',
    slots: [{ sortOrder: 0, actionId: 'power_strike' }],
  })
  await call('create-unknown-then-action', 'a', 'POST /templates', {
    name: 'Unknown Then',
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      condition: { type: 'any_debuff' },
      thenActionId: 'meteor_swarm',
    }],
  })
  await call('create-unavailable-then-action', 'a', 'POST /templates', {
    name: 'Locked Then',
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      condition: { type: 'any_debuff' },
      thenActionId: 'power_strike',
    }],
  })

  // --- Lifecycle: Create (first auto-activates), Unlock Talent, Update, Activate, Delete ---
  const t1 = await call('create-first-auto-active', 'a', 'POST /templates', {
    name: 'Starter Rotation',
    slots: [
      {
        sortOrder: 0,
        actionId: 'normal_attack',
        condition: { type: 'resource_below', resource: 'hp', threshold: 40 },
        thenActionId: 'use_hp_potion',
      },
      {
        sortOrder: 1,
        actionId: 'light_attack',
        condition: { type: 'any_debuff' },
        thenActionId: 'use_cleanse_potion',
      },
    ],
  })
  if (!t1?.id) throw new Error('Expected first template id')

  await call('active-after-first', 'a', 'GET /templates/active')
  for (const actionId of ['meteor_swarm', 'power_strike']) {
    await call('update-' + actionId, 'a', 'PATCH /templates/' + t1.id,
      { slots: [{ actionId, sortOrder: 0 }] })
  }

  await call('unlock-power-strike', 'a', 'POST /skillpoints/allocate', { nodeId: 'melee_power_strike' })
  const t2 = await call('create-second-with-unlocked', 'a', 'POST /templates', {
    name: 'Power Rotation',
    slots: [
      {
        sortOrder: 0,
        actionId: 'power_strike',
        condition: { type: 'has_buff', effectName: 'berserk' },
        thenActionId: 'heavy_attack',
      },
      { sortOrder: 1, actionId: 'defend' },
    ],
  })
  if (!t2?.id) throw new Error('Expected second template id')

  // --- Update ---
  await call('update-not-found', 'a', `PATCH /templates/${missing}`, { name: 'Ghost' })
  await call('update-other-player-forbidden', 'b', `PATCH /templates/${t1.id}`, { name: 'Stolen' })
  await call('update-name-only', 'a', `PATCH /templates/${t2.id}`, { name: 'Power Rotation v2' })
  await call('update-slots', 'a', `PATCH /templates/${t2.id}`, {
    slots: [{ sortOrder: 0, actionId: 'power_strike' }],
  })

  // --- Activate ---
  await call('activate-not-found', 'a', `POST /templates/${missing}/activate`)
  await call('activate-other-player-forbidden', 'b', `POST /templates/${t2.id}/activate`)
  await call('activate-second', 'a', `POST /templates/${t2.id}/activate`)
  await call('active-after-switch', 'a', 'GET /templates/active')

  // --- Delete ---
  await call('delete-not-found', 'a', `DELETE /templates/${missing}`)
  await call('delete-other-player-forbidden', 'b', `DELETE /templates/${t1.id}`)
  await call('delete-active-refused', 'a', `DELETE /templates/${t2.id}`)
  await call('delete-inactive-success', 'a', `DELETE /templates/${t1.id}`)
  await call('list-after-delete', 'a', 'GET /templates')

  // --- Template Limit (Free = 5, Champion = 20) ---
  for (let i = 2; i <= 5; i++) {
    await call(`create-fill-limit-${i}`, 'a', 'POST /templates', {
      name: `Template ${i}`,
      slots: [{ sortOrder: 0, actionId: 'light_attack' }],
    })
  }
  await call('create-over-free-limit', 'a', 'POST /templates', {
    name: 'Over Limit',
    slots: [{ sortOrder: 0, actionId: 'light_attack' }],
  })

  await db.account.update({
    where: { id: a.accountId },
    data: { isPremium: true, premiumExpiresAt: new Date(now.getTime() + 30 * 86400_000) },
  })
  await call('create-sixth-with-champion', 'a', 'POST /templates', {
    name: 'Champion Template 6',
    slots: [{ sortOrder: 0, actionId: 'light_attack' }],
  })
}
