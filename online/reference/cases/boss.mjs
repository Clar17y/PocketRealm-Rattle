import { stateFixtures } from '../fixtures.mjs'

export default async function ({ db, users, call, refuse, race, now, missing }) {
  const { a, c } = users;

  const { setTurns, setZone, setRecovering } = stateFixtures(db)

  // ── 1. Empty / missing baseline ──────────────────────────────────────────

  await call('boss-active-empty', 'a', 'GET /boss/active');
  await call('boss-history-empty', 'a', 'GET /boss/history?page=1&pageSize=10');
  await call('boss-get-missing-refusal', 'a', `GET /boss/${missing}`);
  await call('boss-round-missing-refusal', 'a', `GET /boss/${missing}/round/1`);
  await call('boss-signup-missing-refusal', 'a', `POST /boss/${missing}/signup`, {});

  // ── 2. Spawn world boss via admin route & signup refusals ────────────────

  const bossMob =
    (await db.mobTemplate.findFirst({ where: { bossBaseHp: { not: null } }, orderBy: { level: 'asc' } })) ??
    (await db.mobTemplate.findFirst({ orderBy: { level: 'asc' } }));
  if (!bossMob) {
    throw new Error('Expected at least one MobTemplate in seeded database');
  }

  const spawnRes = await call('boss-admin-spawn', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: bossMob.id,
    zoneId: a.currentZoneId,
  });
  const encounterId = spawnRes?.encounter?.id;
  if (!encounterId) {
    throw new Error(`Expected encounter.id from POST /admin/boss/spawn, got: ${JSON.stringify(spawnRes)}`);
  }

  await call('boss-active-waiting', 'a', 'GET /boss/active');
  await call('boss-get-waiting-nonparticipant', 'a', `GET /boss/${encounterId}`);
  await call('boss-round-before-signup-refusal', 'a', `GET /boss/${encounterId}/round/1`);

  // Wrong zone refusal
  await setZone(c, c.homeTownId);
  await call('boss-signup-wrong-zone-refusal', 'c', `POST /boss/${encounterId}/signup`, {});
  await setZone(c, a.currentZoneId);

  // Recovering refusal
  await setRecovering(c, true);
  await call('boss-signup-recovering-refusal', 'c', `POST /boss/${encounterId}/signup`, {});
  await setRecovering(c, false);

  // Insufficient turns refusal
  await setTurns(c, 0);
  await call('boss-signup-insufficient-turns-refusal', 'c', `POST /boss/${encounterId}/signup`, {});
  await setTurns(c, 10000);

  // ── 3. Concurrent signup race & state visibility ─────────────────────────

  await race('boss-signup-concurrent-ab', [
    ['a', `POST /boss/${encounterId}/signup`, { autoSignUp: true }],
    ['b', `POST /boss/${encounterId}/signup`, { autoSignUp: false }],
  ]);

  // Toggle autoSignUp on existing participant without spending extra turns
  await call('boss-signup-update-autosignup-a', 'a', `POST /boss/${encounterId}/signup`, { autoSignUp: false });

  // Participant, non-participant (sanitized), and admin views
  await call('boss-get-participant-a', 'a', `GET /boss/${encounterId}`);
  await call('boss-get-nonparticipant-c', 'c', `GET /boss/${encounterId}`);
  await call('boss-get-admin-d', 'd', `GET /boss/${encounterId}`);

  await call('boss-round-1-participant-a', 'a', `GET /boss/${encounterId}/round/1`);
  await call('boss-round-1-nonparticipant-c', 'c', `GET /boss/${encounterId}/round/1`);
  await call('boss-round-1-admin-d', 'd', `GET /boss/${encounterId}/round/1`);

  // ── 4. Due round resolution, ended states, and history ───────────────────

  // Force round 1 due so GET triggers checkAndResolveDueBossRounds
  await db.bossEncounter.update({
    where: { id: encounterId },
    data: { currentHp: 1, nextRoundAt: new Date(now.getTime() - 60_000) },
  });
  await call('boss-get-triggers-round-resolution', 'a', `GET /boss/${encounterId}`);
  await call('boss-history-after-round-a', 'a', 'GET /boss/history?page=1&pageSize=10');

  const killed = await db.bossEncounter.findUniqueOrThrow({ where: { id: encounterId } })
  const event = await db.worldEvent.findUniqueOrThrow({ where: { id: killed.eventId } })
  if (killed.status !== 'defeated' || killed.currentHp !== 0 || !killed.killedBy ||
      killed.nextRoundAt || !killed.rewardsByPlayer || event.status !== 'completed')
    throw Error('The due round must kill the boss and complete the event')
  await refuse(410, 'ENCOUNTER_ENDED', 'boss-signup-defeated-refusal', 'c', `POST /boss/${encounterId}/signup`, {});
  const active = await call('boss-active-after-defeat', 'c', 'GET /boss/active');
  if (active?.encounters?.length !== 0) throw Error('A killed boss must leave the active list')
  await call('boss-get-defeated-nonparticipant-c', 'c', `GET /boss/${encounterId}`);
  await call('boss-get-defeated-participant-a', 'a', `GET /boss/${encounterId}`);

  // Expire a separate live encounter through the admin cancellation route.
  const second = await call('boss-admin-spawn-again', 'd', 'POST /admin/boss/spawn', {
    mobTemplateId: bossMob.id, zoneId: a.currentZoneId,
  });
  await call('boss-admin-cancel', 'd', `POST /admin/events/${second.event.id}/cancel`);
  await refuse(410, 'ENCOUNTER_ENDED', 'boss-signup-expired-refusal', 'c', `POST /boss/${second.encounter.id}/signup`, {});
  await call('boss-active-after-expired', 'a', 'GET /boss/active');
}
