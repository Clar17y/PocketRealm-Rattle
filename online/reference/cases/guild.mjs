import { stateFixtures } from '../fixtures.mjs'

export default async function ({ db, users, call, race, missedRace, now, missing }) {
  const { a, b, c, d } = users;

  const { setTurns, setLevel, setGuildTreasury, setGuildLevel } = stateFixtures(db)

  // ── 1. Guild creation, search, get ───────────────────────────────────────

  await call('guild-get-none', 'a', 'GET /guild');
  await call('guild-create-insufficient-turns-refusal', 'a', 'POST /guild', {
    name: 'Too Poor Guild',
    tag: 'TPG',
    description: 'Not enough turns',
  });

  await setTurns(c, 60000);
  await setLevel(c, 19);
  await call('guild-create-level-too-low-refusal', 'c', 'POST /guild', {
    name: 'Low Level Guild',
    tag: 'LLG',
  });
  await setLevel(c, 20);
  await setTurns(c, 10000);

  await setTurns(a, 60000);
  const created = await call('guild-create-a', 'a', 'POST /guild', {
    name: 'Parity Vanguard',
    tag: 'PVG',
    description: 'Guild parity suite',
  });
  const guildId = created?.id;
  if (!guildId) {
    throw new Error('Expected guild id from POST /guild');
  }

  await call('guild-create-already-in-guild-refusal', 'a', 'POST /guild', {
    name: 'Second Guild',
    tag: 'SEC',
  });

  await setTurns(b, 60000);
  await call('guild-create-name-taken-refusal', 'b', 'POST /guild', {
    name: 'Parity Vanguard',
    tag: 'NEW',
  });
  await call('guild-create-tag-taken-refusal', 'b', 'POST /guild', {
    name: 'Other Guild',
    tag: 'PVG',
  });
  await setTurns(b, 10000);

  await call('guild-get-member-a', 'a', 'GET /guild');
  await call('guild-search-by-name', 'b', 'GET /guild/search?query=Parity&page=1');
  await call('guild-get-by-id', 'b', `GET /guild/${guildId}`);
  await call('guild-get-missing-refusal', 'b', `GET /guild/${missing}`);

  // ── 2. Settings, open join, leave ────────────────────────────────────────

  await call('guild-settings-nonmember-refusal', 'b', `PATCH /guild/${guildId}`, {
    recruitmentMode: 'open',
  });

  // Default recruitmentMode is request_to_join -> direct join fails
  await call('guild-join-request-only-refusal', 'b', `POST /guild/${guildId}/join`);
  await call('guild-join-missing-refusal', 'b', `POST /guild/${missing}/join`);
  await call('guild-join-already-in-guild-refusal', 'a', `POST /guild/${guildId}/join`);

  await call('guild-settings-open-a', 'a', `PATCH /guild/${guildId}`, {
    recruitmentMode: 'open',
    minLevelRequirement: 25,
    taxRate: 10,
    description: 'Open with level gate',
  });
  await call('guild-join-level-too-low-refusal', 'b', `POST /guild/${guildId}/join`);

  await call('guild-settings-lower-level-a', 'a', `PATCH /guild/${guildId}`, {
    minLevelRequirement: 10,
  });
  await call('guild-join-open-b', 'b', `POST /guild/${guildId}/join`);
  await call('guild-settings-member-refusal', 'b', `PATCH /guild/${guildId}`, {
    taxRate: 5,
  });

  await call('guild-leave-leader-refusal', 'a', `POST /guild/${guildId}/leave`);
  await call('guild-leave-nonmember-refusal', 'c', `POST /guild/${guildId}/leave`);
  await call('guild-leave-b', 'b', `POST /guild/${guildId}/leave`);

  // ── 3. Request-to-join flow ──────────────────────────────────────────────

  // While open, request-to-join is refused
  await call('guild-request-while-open-refusal', 'b', `POST /guild/${guildId}/request`);

  await call('guild-settings-request-mode-a', 'a', `PATCH /guild/${guildId}`, {
    recruitmentMode: 'request_to_join',
  });
  await call('guild-request-already-in-guild-refusal', 'a', `POST /guild/${guildId}/request`);
  await call('guild-request-missing-refusal', 'b', `POST /guild/${missing}/request`);

  await call('guild-request-b', 'b', `POST /guild/${guildId}/request`);
  await call('guild-request-duplicate-refusal', 'b', `POST /guild/${guildId}/request`);
  await call('guild-request-c', 'c', `POST /guild/${guildId}/request`);

  await call('guild-requests-list-nonmember-refusal', 'b', `GET /guild/${guildId}/requests`);
  const requestsRes = await call('guild-requests-list-a', 'a', `GET /guild/${guildId}/requests`);
  const reqB = requestsRes?.requests?.find((r) => r.playerId === b.id);
  const reqC = requestsRes?.requests?.find((r) => r.playerId === c.id);
  if (!reqB || !reqC) {
    throw new Error('Expected pending join requests for b and c');
  }

  await call('guild-request-accept-missing-refusal', 'a', `POST /guild/${guildId}/requests/${missing}/accept`);
  await call('guild-request-reject-c', 'a', `POST /guild/${guildId}/requests/${reqC.id}/reject`);
  await call('guild-request-accept-b', 'a', `POST /guild/${guildId}/requests/${reqB.id}/accept`);

  // c re-requests after rejection and is accepted
  await call('guild-request-again-c', 'c', `POST /guild/${guildId}/request`);
  const requestsRes2 = await call('guild-requests-list-a-2', 'a', `GET /guild/${guildId}/requests`);
  const reqC2 = requestsRes2?.requests?.find((r) => r.playerId === c.id);
  if (!reqC2) {
    throw new Error('Expected second join request for c');
  }
  await call('guild-request-accept-c', 'a', `POST /guild/${guildId}/requests/${reqC2.id}/accept`);

  // ── 4. Roles: promote, demote, kick, transfer, log ───────────────────────

  await call('guild-promote-nonleader-refusal', 'b', `POST /guild/${guildId}/promote`, { targetId: c.id });
  await call('guild-promote-nonmember-refusal', 'a', `POST /guild/${guildId}/promote`, { targetId: d.id });
  await call('guild-promote-b', 'a', `POST /guild/${guildId}/promote`, { targetId: b.id });
  await call('guild-promote-already-officer-refusal', 'a', `POST /guild/${guildId}/promote`, { targetId: b.id });
  await call('guild-promote-c', 'a', `POST /guild/${guildId}/promote`, { targetId: c.id });

  await call('guild-kick-self-refusal', 'a', `POST /guild/${guildId}/kick`, { targetId: a.id });
  await call('guild-kick-leader-refusal', 'b', `POST /guild/${guildId}/kick`, { targetId: a.id });
  await call('guild-kick-officer-by-officer-refusal', 'b', `POST /guild/${guildId}/kick`, { targetId: c.id });

  await call('guild-demote-nonleader-refusal', 'b', `POST /guild/${guildId}/demote`, { targetId: c.id });
  await call('guild-demote-c', 'a', `POST /guild/${guildId}/demote`, { targetId: c.id });
  await call('guild-demote-member-refusal', 'a', `POST /guild/${guildId}/demote`, { targetId: c.id });

  await call('guild-kick-c-by-officer-b', 'b', `POST /guild/${guildId}/kick`, { targetId: c.id });
  await call('guild-kick-nonmember-refusal', 'a', `POST /guild/${guildId}/kick`, { targetId: c.id });

  await call('guild-transfer-nonleader-refusal', 'b', `POST /guild/${guildId}/transfer`, { targetId: b.id });
  await call('guild-transfer-nonmember-refusal', 'a', `POST /guild/${guildId}/transfer`, { targetId: d.id });
  await call('guild-transfer-a-to-b', 'a', `POST /guild/${guildId}/transfer`, { targetId: b.id });
  await call('guild-transfer-b-to-a', 'b', `POST /guild/${guildId}/transfer`, { targetId: a.id });

  await call('guild-log-nonmember-refusal', 'c', `GET /guild/${guildId}/log?page=1`);
  await call('guild-log-a', 'a', `GET /guild/${guildId}/log?page=1`);

  // ── 5. Admin treasury & upgrades + treasury concurrency ──────────────────

  await call('guild-admin-treasury-not-in-guild-refusal', 'd', 'POST /admin/guild/treasury', { amount: 5000 });
  await call('guild-admin-treasury-nonadmin-refusal', 'a', 'POST /admin/guild/treasury', { amount: 5000 });

  // Bring d (admin) into the guild as a member
  await call('guild-settings-open-for-d', 'a', `PATCH /guild/${guildId}`, { recruitmentMode: 'open' });
  await call('guild-join-d', 'd', `POST /guild/${guildId}/join`);

  await call('guild-admin-treasury-grant-d', 'd', 'POST /admin/guild/treasury', { amount: 5000 });

  await call('guild-upgrades-nonmember-refusal', 'c', `GET /guild/${guildId}/upgrades`);
  await call('guild-upgrades-get-a', 'a', `GET /guild/${guildId}/upgrades`);

  await call('guild-upgrade-invalid-key-refusal', 'a', `POST /guild/${guildId}/upgrades/activate`, {
    upgradeKey: 'invalid_upgrade',
    tier: 1,
  });
  await call('guild-upgrade-invalid-tier-refusal', 'a', `POST /guild/${guildId}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 99,
  });
  await call('guild-upgrade-member-refusal', 'd', `POST /guild/${guildId}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 1,
  });
  await call('guild-upgrade-level-too-low-refusal', 'a', `POST /guild/${guildId}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 10,
  });

  // Race two distinct upgrades when treasury has exact cost for only 1 (5000)
  await race('guild-upgrade-treasury-race', [
    ['a', `POST /guild/${guildId}/upgrades/activate`, { upgradeKey: 'xp_boost', tier: 1 }],
    ['b', `POST /guild/${guildId}/upgrades/activate`, { upgradeKey: 'gathering_yield', tier: 1 }],
  ]);

  // Refusal when treasury is 0
  await setGuildTreasury(guildId, 0);
  await call('guild-upgrade-insufficient-treasury-refusal', 'a', `POST /guild/${guildId}/upgrades/activate`, {
    upgradeKey: 'crafting_fortune',
    tier: 1,
  });

  // ── 6. Contracts ─────────────────────────────────────────────────────────

  await call('guild-contracts-nonmember-refusal', 'c', `GET /guild/${guildId}/contracts`);
  await call('guild-contracts-get-a', 'a', `GET /guild/${guildId}/contracts`);

  // ── 7. Projects & treasury turns concurrency ─────────────────────────────

  await call('guild-projects-nonmember-refusal', 'c', `GET /guild/${guildId}/projects`);
  await call('guild-projects-get-a', 'a', `GET /guild/${guildId}/projects`);

  await call('guild-project-start-invalid-refusal', 'a', `POST /guild/${guildId}/projects/start`, {
    projectKey: 'no_such_project',
  });
  await call('guild-project-start-member-refusal', 'd', `POST /guild/${guildId}/projects/start`, {
    projectKey: 'war_room',
  });
  await call('guild-project-start-prereq-refusal', 'a', `POST /guild/${guildId}/projects/start`, {
    projectKey: 'advanced_forge',
  });

  const startedProject = await call('guild-project-start-war-room', 'a', `POST /guild/${guildId}/projects/start`, {
    projectKey: 'war_room',
  });
  const projectId = startedProject?.id;
  if (!projectId) {
    throw new Error('Expected project id from POST /guild/:id/projects/start');
  }

  await call('guild-project-start-already-active-refusal', 'a', `POST /guild/${guildId}/projects/start`, {
    projectKey: 'guild_forge',
  });

  // Contribute turns (player & guild treasury) + refusals
  await call('guild-project-turns-nonmember-refusal', 'c', `POST /guild/${guildId}/projects/${projectId}/contribute/turns`, {
    amount: 50,
    source: 'player',
  });
  await call('guild-project-turns-missing-refusal', 'a', `POST /guild/${guildId}/projects/${missing}/contribute/turns`, {
    amount: 50,
    source: 'player',
  });
  await call('guild-project-turns-cap-refusal', 'a', `POST /guild/${guildId}/projects/${projectId}/contribute/turns`, {
    amount: 50001,
    source: 'player',
  });
  await call('guild-project-turns-player-a', 'a', `POST /guild/${guildId}/projects/${projectId}/contribute/turns`, {
    amount: 100,
    source: 'player',
  });

  await setGuildTreasury(guildId, 500);
  await race('guild-project-treasury-turns-race', [
    ['a', `POST /guild/${guildId}/projects/${projectId}/contribute/turns`, { amount: 400, source: 'guild' }],
    ['b', `POST /guild/${guildId}/projects/${projectId}/contribute/turns`, { amount: 400, source: 'guild' }],
  ]);

  await setGuildTreasury(guildId, 0);
  await call('guild-project-turns-insufficient-guild-refusal', 'a', `POST /guild/${guildId}/projects/${projectId}/contribute/turns`, {
    amount: 100,
    source: 'guild',
  });

  // Contribute materials + refusals
  const ratLeather = await db.itemTemplate.findFirst({ where: { name: 'Rat Leather' }, select: { id: true } });
  const copperOre = await db.itemTemplate.findFirst({ where: { name: 'Copper Ore' }, select: { id: true } });
  if (!ratLeather || !copperOre) {
    throw new Error('Expected Rat Leather and Copper Ore item templates in seed data');
  }

  await db.item.create({
    data: {
      templateId: ratLeather.id,
      ownerId: a.id,
      quantity: 10,
      inStash: false,
    },
  });

  await call('guild-project-materials-nonmember-refusal', 'c', `POST /guild/${guildId}/projects/${projectId}/contribute/materials`, {
    templateId: ratLeather.id,
    quantity: 1,
  });
  await call('guild-project-materials-missing-project-refusal', 'a', `POST /guild/${guildId}/projects/${missing}/contribute/materials`, {
    templateId: ratLeather.id,
    quantity: 1,
  });
  await call('guild-project-materials-missing-template-refusal', 'a', `POST /guild/${guildId}/projects/${projectId}/contribute/materials`, {
    templateId: missing,
    quantity: 1,
  });
  await call('guild-project-materials-wrong-category-refusal', 'a', `POST /guild/${guildId}/projects/${projectId}/contribute/materials`, {
    templateId: copperOre.id,
    quantity: 1,
  });
  await call('guild-project-materials-cap-refusal', 'a', `POST /guild/${guildId}/projects/${projectId}/contribute/materials`, {
    templateId: ratLeather.id,
    quantity: 201,
  });
  await call('guild-project-materials-a', 'a', `POST /guild/${guildId}/projects/${projectId}/contribute/materials`, {
    templateId: ratLeather.id,
    quantity: 5,
  });

  // ── 8. Specialization ────────────────────────────────────────────────────

  await call('guild-spec-nonmember-refusal', 'c', `GET /guild/${guildId}/specialization`);
  await call('guild-spec-get-empty-a', 'a', `GET /guild/${guildId}/specialization`);

  await call('guild-spec-select-nonleader-refusal', 'b', `POST /guild/${guildId}/specialization/select`, {
    path: 'warfare',
  });
  await call('guild-spec-select-level-too-low-refusal', 'a', `POST /guild/${guildId}/specialization/select`, {
    path: 'warfare',
  });

  await setGuildLevel(guildId, 10);
  await call('guild-spec-select-a', 'a', `POST /guild/${guildId}/specialization/select`, {
    path: 'warfare',
  });
  await call('guild-spec-select-exists-refusal', 'a', `POST /guild/${guildId}/specialization/select`, {
    path: 'industry',
  });

  await call('guild-spec-respec-nonleader-refusal', 'b', `POST /guild/${guildId}/specialization/respec`, {
    path: 'industry',
  });
  await call('guild-spec-respec-same-refusal', 'a', `POST /guild/${guildId}/specialization/respec`, {
    path: 'warfare',
  });
  await call('guild-spec-respec-insufficient-treasury-refusal', 'a', `POST /guild/${guildId}/specialization/respec`, {
    path: 'industry',
  });

  await setGuildTreasury(guildId, 500000);
  await call('guild-spec-respec-a', 'a', `POST /guild/${guildId}/specialization/respec`, {
    path: 'industry',
  });
  await call('guild-spec-get-active-a', 'a', `GET /guild/${guildId}/specialization`);

  // ── 9. Guild chat history API ────────────────────────────────────────────

  await db.chatMessage.create({
    data: {
      channelType: 'guild',
      channelId: `guild:${guildId}`,
      playerId: a.id,
      username: a.username,
      message: 'Welcome to Parity Vanguard',
      messageType: 'player',
      createdAt: now,
    },
  });

  await call('guild-chat-history-member-a', 'a', `GET /chat/history?channelType=guild&channelId=guild:${guildId}`);
  await call('guild-chat-history-nonmember-refusal', 'c', `GET /chat/history?channelType=guild&channelId=guild:${guildId}`);

  // ── 10. Disband ──────────────────────────────────────────────────────────

  await call('guild-disband-nonleader-refusal', 'b', `DELETE /guild/${guildId}`);
  await call('guild-disband-a', 'a', `DELETE /guild/${guildId}`);

  // Disband cascades to upgrades and logs. Use a new guild and leave the
  // undelayed race last so neither outcome changes another observation.
  const treasury = await db.guild.create({ data: {
    name: 'Treasury Test', tag: 'TRS', leaderId: a.id,
    members: { create: [{ playerId: a.id, role: 'leader' }, { playerId: d.id, role: 'member' }] },
  } })
  // The grant brings the treasury to the exact cost of Crafting Fortune.
  for (const [name, delayMs] of [['guild-grant-before-upgrade', 250], ['guild-admin-treasury-vs-upgrade-race', 0]]) {
    await setGuildTreasury(treasury.id, 3000)
    const [grant, upgrade] = await race(name, [
      ['d', 'POST /admin/guild/treasury', { amount: 5000 }],
      ['a', 'POST /guild/' + treasury.id + '/upgrades/activate', { upgradeKey: 'crafting_fortune', tier: 1 }, delayMs],
    ])
    const activated = upgrade?.upgradeKey === 'crafting_fortune'
    if (delayMs && upgrade?.error?.code === 'INSUFFICIENT_TREASURY')
      missedRace(name + ': the upgrade arrived before the grant')
    if (!grant?.success || grant.treasuryTurns !== 8000 ||
        (!activated && (delayMs || upgrade?.error?.code !== 'INSUFFICIENT_TREASURY')))
      throw Error(name + ': unexpected replies to the treasury grant and upgrade')
    const saved = await db.guild.findUniqueOrThrow({ where: { id: treasury.id } })
    if (saved.treasuryTurns !== (activated ? 0 : 8000))
      throw Error(name + ': treasury does not match the grant and upgrade replies')
    // Replay applies this deletion and the balance reset before the final race.
    if (delayMs) await db.guildUpgrade.delete({ where: { id: upgrade.id } })
  }
}
