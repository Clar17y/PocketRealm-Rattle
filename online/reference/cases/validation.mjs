import { password } from '../session.mjs'

export default async function ({ db, users, call, refuse, missing }) {
  const { a, b, c, d } = users

  // ── 1. /auth nonempty malformed Zod rejections ──────────────────────────
  await refuse(400, 'VALIDATION_ERROR', 'auth-register-short-username', null, 'POST /auth/register', {
    username: 'ab',
    email: 'valid-short@example.invalid',
    password,
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-register-bad-username-chars', null, 'POST /auth/register', {
    username: 'bad-name!',
    email: 'valid-chars@example.invalid',
    password,
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-register-bad-email', null, 'POST /auth/register', {
    username: 'ValidUser1',
    email: 'not-an-email',
    password,
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-register-short-password', null, 'POST /auth/register', {
    username: 'ValidUser2',
    email: 'valid-pw@example.invalid',
    password: 'short',
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-login-bad-email', null, 'POST /auth/login', {
    email: 'not-an-email',
    password,
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-forgot-bad-email', null, 'POST /auth/forgot-password', {
    email: 'not-an-email',
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-reset-short-password', null, 'POST /auth/reset-password', {
    token: 'some-token',
    password: 'short',
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-change-email-bad-format', 'a', 'POST /auth/change-email', {
    email: 'not-an-email',
    password,
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-change-password-short', 'a', 'POST /auth/change-password', {
    currentPassword: password,
    newPassword: 'short',
  })
  await refuse(400, 'VALIDATION_ERROR', 'auth-join-season-bad-username', 'a', 'POST /auth/join-season', {
    username: 'bad-name!',
  })

  // ── 2. /player nonempty malformed Zod rejections ────────────────────────
  await refuse(400, 'VALIDATION_ERROR', 'player-attributes-float-points', 'a', 'POST /player/attributes', {
    attribute: 'strength',
    points: 1.5,
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-attributes-negative-points', 'a', 'POST /player/attributes', {
    attribute: 'strength',
    points: -2,
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-settings-combat-speed-over-max', 'a', 'PATCH /player/settings', {
    combatLogSpeedMs: 1200,
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-settings-explore-turns-below-min', 'a', 'PATCH /player/settings', {
    defaultExploreTurns: 5,
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-settings-bad-rarity', 'a', 'PATCH /player/settings', {
    confirmRarity: 'mythic',
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-settings-bad-hometown-uuid', 'a', 'PATCH /player/settings', {
    homeTownId: 'not-a-uuid',
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-tutorial-step-too-high', 'a', 'PATCH /player/tutorial', {
    step: 99,
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-tutorial-step-too-low', 'a', 'PATCH /player/tutorial', {
    step: -2,
  })
  await refuse(400, 'VALIDATION_ERROR', 'player-starter-weapon-invalid-type', 'a', 'POST /player/starter-weapon', {
    weaponType: 'axe',
  })

  // ── 3. /templates nonempty malformed Zod rejections ─────────────────────
  await refuse(400, 'VALIDATION_ERROR', 'templates-create-long-name', 'a', 'POST /templates', {
    name: 'x'.repeat(65),
    slots: [{ sortOrder: 0, actionId: 'normal_attack' }],
  })
  await refuse(400, 'VALIDATION_ERROR', 'templates-create-threshold-over-100', 'a', 'POST /templates', {
    name: 'Bad Threshold',
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      condition: { type: 'resource_below', resource: 'hp', threshold: 101 },
      thenActionId: 'defend',
    }],
  })
  await refuse(400, 'VALIDATION_ERROR', 'templates-create-then-without-condition', 'a', 'POST /templates', {
    name: 'Orphan Then',
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      thenActionId: 'defend',
    }],
  })
  const tpl = await call('templates-create-valid', 'a', 'POST /templates', {
    name: 'Valid For Patch',
    slots: [{ sortOrder: 0, actionId: 'normal_attack' }],
  })
  if (!tpl?.id) {
    throw new Error('Expected template id from POST /templates')
  }
  await refuse(400, 'VALIDATION_ERROR', 'templates-patch-empty-slots', 'a', `PATCH /templates/${tpl.id}`, {
    slots: [],
  })
  await refuse(400, 'UNKNOWN_ACTION', 'templates-patch-unknown-then', 'a', `PATCH /templates/${tpl.id}`, {
    slots: [{
      sortOrder: 0,
      actionId: 'normal_attack',
      condition: { type: 'any_debuff' },
      thenActionId: 'meteor_swarm',
    }],
  })

  // ── 4. /casino & /combat/start validation boundaries ────────────────────
  await refuse(400, 'VALIDATION_ERROR', 'casino-exchange-zero', 'a', 'POST /casino/exchange', { turns: 0 })
  await refuse(400, 'VALIDATION_ERROR', 'casino-exchange-negative', 'a', 'POST /casino/exchange', { turns: -5 })
  await refuse(400, 'VALIDATION_ERROR', 'casino-exchange-float', 'a', 'POST /casino/exchange', { turns: 1.5 })
  await refuse(400, 'VALIDATION_ERROR', 'casino-bet-zero-amount', 'a', 'POST /casino/roulette/bet', {
    betType: 'red',
    betValue: 'red',
    amount: 0,
  })
  await refuse(400, 'VALIDATION_ERROR', 'casino-bet-invalid-type', 'a', 'POST /casino/roulette/bet', {
    betType: 'green',
    betValue: '0',
    amount: 10,
  })
  await refuse(400, 'VALIDATION_ERROR', 'combat-start-bad-zone-uuid', 'a', 'POST /combat/start', {
    zoneId: 'not-a-uuid',
    attackSkill: 'melee',
  })
  await refuse(400, 'VALIDATION_ERROR', 'combat-start-bad-attack-skill', 'a', 'POST /combat/start', {
    zoneId: a.currentZoneId,
    attackSkill: 'unarmed',
  })

  // ── 5. Guild creation, settings, specialization, project validation ─────
  await db.turnBank.updateMany({
    where: { playerId: { in: [a.id, d.id] } },
    data: { currentTurns: 100000 },
  })

  await refuse(400, 'INVALID_NAME', 'guild-create-blank-name', 'a', 'POST /guild', {
    name: '   ',
    tag: 'VAL',
  })
  await refuse(400, 'INVALID_TAG', 'guild-create-blank-tag', 'a', 'POST /guild', {
    name: 'Valid Guild Name',
    tag: '  ',
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-create-short-name', 'a', 'POST /guild', {
    name: 'ab',
    tag: 'VAL',
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-create-long-tag', 'a', 'POST /guild', {
    name: 'Valid Guild Name',
    tag: 'TOOLONG',
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-create-long-description', 'a', 'POST /guild', {
    name: 'Valid Guild Name',
    tag: 'VAL',
    description: 'x'.repeat(201),
  })

  const g1 = await call('guild-create-g1', 'a', 'POST /guild', {
    name: 'Validation Guild',
    tag: 'VALG',
    description: 'Validation suite guild',
  })
  if (!g1?.id) {
    throw new Error('Expected guild id for g1')
  }
  const g2 = await call('guild-create-g2', 'd', 'POST /guild', {
    name: 'Rival Validation Guild',
    tag: 'RVLG',
  })
  if (!g2?.id) {
    throw new Error('Expected guild id for g2')
  }

  await refuse(400, 'VALIDATION_ERROR', 'guild-settings-tax-over-max', 'a', `PATCH /guild/${g1.id}`, {
    taxRate: 21,
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-settings-tax-negative', 'a', `PATCH /guild/${g1.id}`, {
    taxRate: -1,
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-settings-long-description', 'a', `PATCH /guild/${g1.id}`, {
    description: 'x'.repeat(201),
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-settings-bad-mode', 'a', `PATCH /guild/${g1.id}`, {
    recruitmentMode: 'invite_only',
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-settings-level-over-max', 'a', `PATCH /guild/${g1.id}`, {
    minLevelRequirement: 101,
  })

  await refuse(400, 'VALIDATION_ERROR', 'guild-spec-select-invalid', 'a', `POST /guild/${g1.id}/specialization/select`, {
    path: 'alchemy',
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-spec-respec-invalid', 'a', `POST /guild/${g1.id}/specialization/respec`, {
    path: 'alchemy',
  })

  await refuse(400, 'VALIDATION_ERROR', 'guild-project-turns-zero', 'a', `POST /guild/${g1.id}/projects/${missing}/contribute/turns`, {
    amount: 0,
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-project-turns-negative', 'a', `POST /guild/${g1.id}/projects/${missing}/contribute/turns`, {
    amount: -5,
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-project-turns-bad-source', 'a', `POST /guild/${g1.id}/projects/${missing}/contribute/turns`, {
    amount: 10,
    source: 'bank',
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-project-materials-bad-uuid', 'a', `POST /guild/${g1.id}/projects/${missing}/contribute/materials`, {
    templateId: 'not-a-uuid',
    quantity: 1,
  })
  await refuse(400, 'VALIDATION_ERROR', 'guild-project-materials-zero-qty', 'a', `POST /guild/${g1.id}/projects/${missing}/contribute/materials`, {
    templateId: missing,
    quantity: 0,
  })

  // ── 6. Guild role boundaries (member, officer, cross-guild officer) ─────
  await call('guild-open-g1', 'a', `PATCH /guild/${g1.id}`, {
    recruitmentMode: 'open',
    minLevelRequirement: 1,
  })
  await call('guild-join-b', 'b', `POST /guild/${g1.id}/join`)
  await call('guild-join-c', 'c', `POST /guild/${g1.id}/join`)

  await refuse(400, 'INVALID_PROJECT', 'guild-invalid-project', 'b', `POST /guild/${g1.id}/projects/start`, {
    projectKey: 'guild_hall',
  })

  // Member b calling leader-only endpoints -> 403 NOT_LEADER
  await refuse(403, 'NOT_LEADER', 'guild-member-disband-not-leader', 'b', `DELETE /guild/${g1.id}`)
  await refuse(403, 'NOT_LEADER', 'guild-member-promote-not-leader', 'b', `POST /guild/${g1.id}/promote`, { targetId: c.id })
  await refuse(403, 'NOT_LEADER', 'guild-member-demote-not-leader', 'b', `POST /guild/${g1.id}/demote`, { targetId: c.id })
  await refuse(403, 'NOT_LEADER', 'guild-member-transfer-not-leader', 'b', `POST /guild/${g1.id}/transfer`, { targetId: c.id })
  await refuse(403, 'NOT_LEADER', 'guild-member-spec-select-not-leader', 'b', `POST /guild/${g1.id}/specialization/select`, {
    path: 'warfare',
  })
  await refuse(403, 'NOT_LEADER', 'guild-member-spec-respec-not-leader', 'b', `POST /guild/${g1.id}/specialization/respec`, {
    path: 'industry',
  })

  // A member needs at least officer rank for these actions.
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-member-project-start-insufficient-role', 'b', `POST /guild/${g1.id}/projects/start`, {
    projectKey: 'war_room',
  })
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-member-upgrade-insufficient-role', 'b', `POST /guild/${g1.id}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 1,
  })
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-member-requests-insufficient-role', 'b', `GET /guild/${g1.id}/requests`)
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-member-accept-insufficient-role', 'b', `POST /guild/${g1.id}/requests/${missing}/accept`)
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-member-reject-insufficient-role', 'b', `POST /guild/${g1.id}/requests/${missing}/reject`)
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-member-kick-insufficient-role', 'b', `POST /guild/${g1.id}/kick`, { targetId: c.id })

  // Promote b & c to officer: officer cannot kick officer (403 INSUFFICIENT_ROLE), officer cannot demote (403 NOT_LEADER)
  await call('guild-promote-b', 'a', `POST /guild/${g1.id}/promote`, { targetId: b.id })
  await call('guild-promote-c', 'a', `POST /guild/${g1.id}/promote`, { targetId: c.id })
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-officer-kick-officer-insufficient-role', 'b', `POST /guild/${g1.id}/kick`, { targetId: c.id })
  await refuse(403, 'NOT_LEADER', 'guild-officer-demote-not-leader', 'b', `POST /guild/${g1.id}/demote`, { targetId: c.id })

  // Leader d of g2 calling officer-only endpoint on g1 -> 403 INSUFFICIENT_ROLE
  await refuse(403, 'INSUFFICIENT_ROLE', 'guild-other-guild-requests-insufficient-role', 'd', `GET /guild/${g1.id}/requests`)
}
