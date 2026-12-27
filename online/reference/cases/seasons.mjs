export default async function ({ db, users, call, now, missing }) {
  const { a, b } = users;

  // ── 1. Public & auth baseline before any season ─────────────────────────

  await call('seasons-active-none', 'a', 'GET /seasons/active');
  await call('seasons-archives-empty', 'a', 'GET /seasons/archives');
  await call('seasons-hof-empty', 'a', `GET /seasons/${missing}/hall-of-fame`);
  await call('join-season-no-active-refusal', 'a', 'POST /auth/join-season', {
    username: 'SeasonAlpha',
  });

  // ── 2. Admin season creation, bootstrap & activation lifecycle ──────────

  await call('admin-seasons-non-admin-forbidden', 'a', 'GET /admin/seasons');
  await call('admin-seasons-list-empty', 'd', 'GET /admin/seasons');

  const startsAt = new Date(now.getTime() - 24 * 60 * 60 * 1000).toISOString();
  const endsAt = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000).toISOString();

  const created1 = await call('admin-seasons-create-1', 'd', 'POST /admin/seasons', {
    name: 'Parity Season 1',
    startsAt,
    endsAt,
    constantOverrides: { xp: { multiplier: 1.5 } },
    features: ['double_xp'],
  });
  const s1Id = created1?.season?.id;
  if (!s1Id) {
    throw new Error('Expected season id from POST /admin/seasons');
  }

  await call('admin-seasons-activate-not-bootstrapped-refusal', 'd', `POST /admin/seasons/${s1Id}/activate`);
  await call('admin-seasons-end-upcoming-refusal', 'd', `POST /admin/seasons/${s1Id}/end`);
  await call('admin-seasons-evaluate-upcoming-refusal', 'd', `POST /admin/seasons/${s1Id}/evaluate-rewards`);
  await call('admin-seasons-list-unbootstrapped', 'd', 'GET /admin/seasons');

  await call('admin-seasons-bootstrap-1', 'd', `POST /admin/seasons/${s1Id}/bootstrap`);
  await call('admin-seasons-bootstrap-duplicate-refusal', 'd', `POST /admin/seasons/${s1Id}/bootstrap`);
  await call('admin-seasons-list-bootstrapped', 'd', 'GET /admin/seasons');

  await call('admin-seasons-activate-1', 'd', `POST /admin/seasons/${s1Id}/activate`);
  await call('admin-seasons-bootstrap-active-refusal', 'd', `POST /admin/seasons/${s1Id}/bootstrap`);
  await call('admin-seasons-activate-already-active-refusal', 'd', `POST /admin/seasons/${s1Id}/activate`);

  // Second season cannot be activated while first is active
  const created2 = await call('admin-seasons-create-2', 'd', 'POST /admin/seasons', {
    name: 'Parity Season 2',
    startsAt: new Date(now.getTime() + 31 * 24 * 60 * 60 * 1000).toISOString(),
    endsAt: new Date(now.getTime() + 60 * 24 * 60 * 60 * 1000).toISOString(),
  });
  const s2Id = created2?.season?.id;
  if (!s2Id) {
    throw new Error('Expected second season id from POST /admin/seasons');
  }
  await call('admin-seasons-bootstrap-2', 'd', `POST /admin/seasons/${s2Id}/bootstrap`);
  await call('admin-seasons-activate-conflict-refusal', 'd', `POST /admin/seasons/${s2Id}/activate`);

  // ── 3. Public active season, join-season & character switching ──────────

  await call('seasons-active-present', 'a', 'GET /seasons/active');

  // Reusing permanent-realm username in a season is allowed
  const joinA = await call(
    'join-season-a',
    'a',
    'POST /auth/join-season',
    { username: a.username },
    { bind: 'aSeason' },
  );
  const aSeasonId = joinA?.player?.id;
  if (!aSeasonId) {
    throw new Error('Expected seasonal player id from POST /auth/join-season for a');
  }

  await call('join-season-already-exists-refusal', 'a', 'POST /auth/join-season', {
    username: 'AnotherSeasonName',
  });
  await call('join-season-username-taken-refusal', 'b', 'POST /auth/join-season', {
    username: a.username,
  });

  const joinB = await call(
    'join-season-b',
    'b',
    'POST /auth/join-season',
    { username: 'SeasonBeta' },
    { bind: 'bSeason' },
  );
  if (!joinB?.player?.id) {
    throw new Error('Expected seasonal player id from POST /auth/join-season for b');
  }

  await call('auth-characters-a', 'a', 'GET /auth/characters');
  await call('switch-player-missing-refusal', 'a', 'POST /auth/switch-player', {
    playerId: missing,
  });
  await call('switch-player-other-account-refusal', 'a', 'POST /auth/switch-player', {
    playerId: b.id,
  });

  // Switch back to permanent character, then back to seasonal character
  await call(
    'switch-player-to-permanent',
    'aSeason',
    'POST /auth/switch-player',
    { playerId: a.id },
    { bind: 'aPerm' },
  );
  await call(
    'switch-player-to-seasonal',
    'aPerm',
    'POST /auth/switch-player',
    { playerId: aSeasonId },
    { bind: 'aSeason2' },
  );

  // ── 4. End season, evaluate rewards, merge & archives ───────────────────

  const seasonalZone = await db.zone.findFirst({
    where: { seasonId: s1Id },
    select: { id: true },
  });
  if (!seasonalZone) {
    throw new Error('Expected at least one bootstrapped seasonal zone');
  }
  await db.worldEvent.create({
    data: {
      type: 'resource',
      zoneId: seasonalZone.id,
      title: 'Seasonal Harvest',
      description: 'Active seasonal event to be cancelled on season end.',
      effectType: 'yield_up',
      effectValue: 0.25,
      status: 'active',
      createdBy: 'system',
      expiresAt: new Date(now.getTime() + 2 * 60 * 60 * 1000),
    },
  });

  await call('admin-seasons-end-1', 'd', `POST /admin/seasons/${s1Id}/end`);
  await call('admin-seasons-end-already-ended-refusal', 'd', `POST /admin/seasons/${s1Id}/end`);
  await call('switch-player-ended-season-refusal', 'a', 'POST /auth/switch-player', {
    playerId: aSeasonId,
  });

  await call('seasons-archives-ended', 'a', 'GET /seasons/archives');

  // Synthetic prior winner before the reward evaluation.
  await db.hallOfFameEntry.create({
    data: {
      seasonId: s1Id,
      accountId: a.accountId,
      category: 'character_level',
      rank: 1,
      username: a.username,
      value: 20,
    },
  });

  await call('admin-seasons-evaluate-rewards-1', 'd', `POST /admin/seasons/${s1Id}/evaluate-rewards`);
  await call('admin-seasons-merge-1', 'd', `POST /admin/seasons/${s1Id}/merge`);

  await call('auth-season-archives-a', 'a', 'GET /auth/season-archives');
  await call('seasons-archives-merged', 'a', 'GET /seasons/archives');
  await call('seasons-hof-populated', 'a', `GET /seasons/${s1Id}/hall-of-fame`);
}
