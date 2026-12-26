export default async function ({ db, users, call, now, missing }) {
  const { a, b, c, d } = users;

  async function setTurns(player, currentTurns) {
    await db.turnBank.update({ where: { playerId: player.id }, data: { currentTurns } });
  }

  async function setLevel(player, characterLevel) {
    await db.player.update({ where: { id: player.id }, data: { characterLevel } });
  }

  async function setGuildTreasury(guildId, treasuryTurns) {
    await db.guild.update({ where: { id: guildId }, data: { treasuryTurns } });
  }

  async function setGuildLevel(guildId, level) {
    await db.guild.update({ where: { id: guildId }, data: { level } });
  }

  // ── Setup: Guild 1 (a leader, b member) & Guild 2 (c leader); d has no guild ──

  await setTurns(a, 100000);
  await setTurns(c, 100000);

  const guild1 = await call('membership-create-g1-a', 'a', 'POST /guild', {
    name: 'Parity Alpha',
    tag: 'PAL',
    description: 'Primary guild for membership refusals',
  });
  const g1 = guild1?.id;
  if (!g1) throw new Error('Expected guild1 id from POST /guild');

  const guild2 = await call('membership-create-g2-c', 'c', 'POST /guild', {
    name: 'Parity Beta',
    tag: 'PBT',
    description: 'Secondary guild for cross-guild refusals',
  });
  const g2 = guild2?.id;
  if (!g2) throw new Error('Expected guild2 id from POST /guild');

  await call('membership-g1-open-a', 'a', `PATCH /guild/${g1}`, { recruitmentMode: 'open' });
  await call('membership-g1-join-b', 'b', `POST /guild/${g1}/join`);

  // ── 1. Not-in-guild refusals (d is not in any guild) ─────────────────────

  await call('membership-accept-not-in-guild-refusal', 'd', `POST /guild/${g1}/requests/${missing}/accept`);
  await call('membership-reject-not-in-guild-refusal', 'd', `POST /guild/${g1}/requests/${missing}/reject`);
  await call('membership-kick-not-in-guild-refusal', 'd', `POST /guild/${g1}/kick`, { targetId: b.id });
  await call('membership-promote-not-in-guild-refusal', 'd', `POST /guild/${g1}/promote`, { targetId: b.id });
  await call('membership-demote-not-in-guild-refusal', 'd', `POST /guild/${g1}/demote`, { targetId: b.id });
  await call('membership-transfer-not-in-guild-refusal', 'd', `POST /guild/${g1}/transfer`, { targetId: b.id });
  await call('membership-upgrade-not-in-guild-refusal', 'd', `POST /guild/${g1}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 1,
  });
  await call('membership-project-start-not-in-guild-refusal', 'd', `POST /guild/${g1}/projects/start`, {
    projectKey: 'war_room',
  });
  await call('membership-spec-select-not-in-guild-refusal', 'd', `POST /guild/${g1}/specialization/select`, {
    path: 'warfare',
  });
  await call('membership-spec-respec-not-in-guild-refusal', 'd', `POST /guild/${g1}/specialization/respec`, {
    path: 'industry',
  });
  await call('membership-disband-not-in-guild-refusal', 'd', `DELETE /guild/${g1}`);

  // ── 2. Denied role refusals (b is a regular member of g1) ─────────────────

  await call('membership-requests-list-member-refusal', 'b', `GET /guild/${g1}/requests`);
  await call('membership-accept-member-refusal', 'b', `POST /guild/${g1}/requests/${missing}/accept`);
  await call('membership-reject-member-refusal', 'b', `POST /guild/${g1}/requests/${missing}/reject`);
  await call('membership-kick-member-refusal', 'b', `POST /guild/${g1}/kick`, { targetId: a.id });
  await call('membership-promote-member-refusal', 'b', `POST /guild/${g1}/promote`, { targetId: b.id });
  await call('membership-demote-member-refusal', 'b', `POST /guild/${g1}/demote`, { targetId: b.id });
  await call('membership-transfer-member-refusal', 'b', `POST /guild/${g1}/transfer`, { targetId: b.id });
  await call('membership-spec-select-member-refusal', 'b', `POST /guild/${g1}/specialization/select`, {
    path: 'warfare',
  });
  await call('membership-spec-respec-member-refusal', 'b', `POST /guild/${g1}/specialization/respec`, {
    path: 'industry',
  });
  await call('membership-disband-member-refusal', 'b', `DELETE /guild/${g1}`);

  // ── 3. Wrong-guild refusals (c is leader of g2 acting on g1) ──────────────

  await call('membership-settings-wrong-guild-refusal', 'c', `PATCH /guild/${g1}`, { taxRate: 10 });
  await call('membership-disband-wrong-guild-refusal', 'c', `DELETE /guild/${g1}`);
  await call('membership-requests-wrong-guild-refusal', 'c', `GET /guild/${g1}/requests`);
  await call('membership-upgrade-wrong-guild-refusal', 'c', `POST /guild/${g1}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 1,
  });
  await call('membership-project-start-wrong-guild-refusal', 'c', `POST /guild/${g1}/projects/start`, {
    projectKey: 'war_room',
  });
  await call('membership-spec-select-wrong-guild-refusal', 'c', `POST /guild/${g1}/specialization/select`, {
    path: 'warfare',
  });
  await call('membership-spec-respec-wrong-guild-refusal', 'c', `POST /guild/${g1}/specialization/respec`, {
    path: 'industry',
  });
  await call('membership-log-wrong-guild-refusal', 'c', `GET /guild/${g1}/log?page=1`);
  await call('membership-upgrades-wrong-guild-refusal', 'c', `GET /guild/${g1}/upgrades`);
  await call('membership-contracts-wrong-guild-refusal', 'c', `GET /guild/${g1}/contracts`);
  await call('membership-projects-wrong-guild-refusal', 'c', `GET /guild/${g1}/projects`);
  await call('membership-spec-wrong-guild-refusal', 'c', `GET /guild/${g1}/specialization`);

  // Target in another guild (a targets g2's leader c)
  await call('membership-kick-other-guild-target-refusal', 'a', `POST /guild/${g1}/kick`, { targetId: c.id });
  await call('membership-promote-other-guild-target-refusal', 'a', `POST /guild/${g1}/promote`, { targetId: c.id });
  await call('membership-demote-other-guild-target-refusal', 'a', `POST /guild/${g1}/demote`, { targetId: c.id });
  await call('membership-transfer-other-guild-target-refusal', 'a', `POST /guild/${g1}/transfer`, { targetId: c.id });

  // ── 4. Join & request refusals: min level, wrong approvals, rejected/full/already-member ──

  await setLevel(d, 9);
  await call('membership-join-global-min-level-refusal', 'd', `POST /guild/${g1}/join`);

  await call('membership-g1-request-mode-a', 'a', `PATCH /guild/${g1}`, { recruitmentMode: 'request_to_join' });
  await call('membership-request-global-min-level-refusal', 'd', `POST /guild/${g1}/request`);

  await setLevel(d, 20);
  await call('membership-g1-min-level-25-a', 'a', `PATCH /guild/${g1}`, { minLevelRequirement: 25 });
  await call('membership-request-guild-min-level-refusal', 'd', `POST /guild/${g1}/request`);
  await call('membership-g1-min-level-0-a', 'a', `PATCH /guild/${g1}`, { minLevelRequirement: 0 });

  await call('membership-request-d', 'd', `POST /guild/${g1}/request`);
  const reqList1 = await call('membership-requests-list-a-1', 'a', `GET /guild/${g1}/requests`);
  const reqD1 = reqList1?.requests?.find((r) => r.playerId === d.id);
  if (!reqD1) throw new Error('Expected pending join request for d');

  // Wrong-guild officer (c from g2) cannot accept/reject g1's request
  await call('membership-accept-wrong-guild-refusal', 'c', `POST /guild/${g1}/requests/${reqD1.id}/accept`);
  await call('membership-reject-wrong-guild-refusal', 'c', `POST /guild/${g1}/requests/${reqD1.id}/reject`);

  // Reject and attempt to act on already-rejected request
  await call('membership-reject-d-a', 'a', `POST /guild/${g1}/requests/${reqD1.id}/reject`);
  await call('membership-accept-already-rejected-refusal', 'a', `POST /guild/${g1}/requests/${reqD1.id}/accept`);
  await call('membership-reject-already-rejected-refusal', 'a', `POST /guild/${g1}/requests/${reqD1.id}/reject`);

  // Re-request, then simulate d joining g2 before a accepts
  await call('membership-request-d-again', 'd', `POST /guild/${g1}/request`);
  const reqList2 = await call('membership-requests-list-a-2', 'a', `GET /guild/${g1}/requests`);
  const reqD2 = reqList2?.requests?.find((r) => r.playerId === d.id);
  if (!reqD2) throw new Error('Expected second pending join request for d');

  await db.guildMember.create({ data: { guildId: g2, playerId: d.id, role: 'member' } });
  await call('membership-accept-already-in-guild-refusal', 'a', `POST /guild/${g1}/requests/${reqD2.id}/accept`);
  await db.guildMember.delete({ where: { guildId_playerId: { guildId: g2, playerId: d.id } } });

  // Reset reqD2 to pending so we can test GUILD_FULL on accept
  await db.guildJoinRequest.update({ where: { id: reqD2.id }, data: { status: 'pending' } });

  // Fill g1 to maxMembers (level 1 => 10 members; currently has a + b = 2, need 8 more)
  const fillerAccounts = [];
  const fillerPlayers = [];
  try {
    for (let i = 0; i < 8; i += 1) {
      const acc = await db.account.create({
        data: {
          email: `guild-fill-${i}@parity.local`,
          passwordHash: 'synthetic-parity-hash',
          emailVerified: true,
        },
        select: { id: true },
      });
      fillerAccounts.push(acc);
      const pl = await db.player.create({
        data: {
          username: `GuildFill${i}`,
          accountId: acc.id,
          characterLevel: 20,
          tutorialStep: -1,
        },
        select: { id: true },
      });
      fillerPlayers.push(pl);
      await db.guildMember.create({
        data: { guildId: g1, playerId: pl.id, role: 'member' },
      });
    }

    await call('membership-accept-guild-full-refusal', 'a', `POST /guild/${g1}/requests/${reqD2.id}/accept`);
    await call('membership-request-guild-full-refusal', 'd', `POST /guild/${g1}/request`);

    await call('membership-g1-open-for-full-test-a', 'a', `PATCH /guild/${g1}`, { recruitmentMode: 'open' });
    await call('membership-join-guild-full-refusal', 'd', `POST /guild/${g1}/join`);
  } finally {
    if (fillerPlayers.length > 0) {
      await db.guildMember.deleteMany({ where: { playerId: { in: fillerPlayers.map((p) => p.id) } } });
      await db.player.deleteMany({ where: { id: { in: fillerPlayers.map((p) => p.id) } } });
    }
    if (fillerAccounts.length > 0) {
      await db.account.deleteMany({ where: { id: { in: fillerAccounts.map((acc) => acc.id) } } });
    }
  }

  // ── 5. Specialization respec when none ───────────────────────────────────

  await setGuildLevel(g1, 10);
  await setGuildTreasury(g1, 500000);
  await call('membership-spec-respec-none-refusal', 'a', `POST /guild/${g1}/specialization/respec`, {
    path: 'industry',
  });

  // ── 6. Upgrades: already active ──────────────────────────────────────────

  await call('membership-upgrade-activate-a', 'a', `POST /guild/${g1}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 1,
  });
  await call('membership-upgrade-already-active-refusal', 'a', `POST /guild/${g1}/upgrades/activate`, {
    upgradeKey: 'xp_boost',
    tier: 1,
  });

  // ── 7. Projects: completed, prereqs, turn/material refusals ──────────────

  const copperOre = await db.itemTemplate.findFirst({ where: { name: 'Copper Ore' }, select: { id: true } });
  const ratLeather = await db.itemTemplate.findFirst({ where: { name: 'Rat Leather' }, select: { id: true } });
  if (!copperOre || !ratLeather) {
    throw new Error('Expected Copper Ore and Rat Leather item templates in seed data');
  }

  const completedWarRoom = await db.guildProject.create({
    data: {
      guildId: g1,
      projectKey: 'war_room',
      turnsContributed: 150000,
      materialsProgress: { leather: 750, plank: 500 },
      status: 'completed',
      completedAt: now,
    },
    select: { id: true },
  });

  await call('membership-project-start-already-completed-refusal', 'a', `POST /guild/${g1}/projects/start`, {
    projectKey: 'war_room',
  });
  await call('membership-project-start-prereq-refusal', 'a', `POST /guild/${g1}/projects/start`, {
    projectKey: 'advanced_forge',
  });

  // Contributing to a completed (inactive) project
  await call('membership-project-turns-inactive-refusal', 'a', `POST /guild/${g1}/projects/${completedWarRoom.id}/contribute/turns`, {
    amount: 10,
    source: 'player',
  });
  await call('membership-project-materials-inactive-refusal', 'a', `POST /guild/${g1}/projects/${completedWarRoom.id}/contribute/materials`, {
    templateId: ratLeather.id,
    quantity: 1,
  });

  // Start guild_forge to test active project turn & material refusals
  const forge = await call('membership-project-start-guild-forge-a', 'a', `POST /guild/${g1}/projects/start`, {
    projectKey: 'guild_forge',
  });
  const forgeId = forge?.id;
  if (!forgeId) throw new Error('Expected project id from POST /guild/:id/projects/start');

  // Wrong guild member contributing to g1's active project
  await call('membership-project-turns-wrong-guild-refusal', 'c', `POST /guild/${g1}/projects/${forgeId}/contribute/turns`, {
    amount: 10,
    source: 'player',
  });
  await call('membership-project-materials-wrong-guild-refusal', 'c', `POST /guild/${g1}/projects/${forgeId}/contribute/materials`, {
    templateId: copperOre.id,
    quantity: 1,
  });

  // Guild turn bank cannot fund non-war_room project
  await call('membership-project-turns-invalid-source-refusal', 'a', `POST /guild/${g1}/projects/${forgeId}/contribute/turns`, {
    amount: 50,
    source: 'guild',
  });

  // Insufficient player turns
  await setTurns(a, 10);
  await call('membership-project-turns-insufficient-player-refusal', 'a', `POST /guild/${g1}/projects/${forgeId}/contribute/turns`, {
    amount: 50,
    source: 'player',
  });
  await setTurns(a, 10000);

  // Turn goal already complete
  await db.guildProject.update({ where: { id: forgeId }, data: { turnsContributed: 150000 } });
  await call('membership-project-turns-goal-complete-refusal', 'a', `POST /guild/${g1}/projects/${forgeId}/contribute/turns`, {
    amount: 50,
    source: 'player',
  });

  // Insufficient items (a has 0 Copper Ore)
  await call('membership-project-materials-insufficient-items-refusal', 'a', `POST /guild/${g1}/projects/${forgeId}/contribute/materials`, {
    templateId: copperOre.id,
    quantity: 5,
  });

  // Category complete (ore goal for guild_forge is 1000)
  await db.guildProject.update({ where: { id: forgeId }, data: { materialsProgress: { ore: 1000 } } });
  await call('membership-project-materials-category-complete-refusal', 'a', `POST /guild/${g1}/projects/${forgeId}/contribute/materials`, {
    templateId: copperOre.id,
    quantity: 1,
  });
}
