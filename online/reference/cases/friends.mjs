export default async function ({ db, users, call, race, missing }) {
  const { a, b, c, d } = users;

  async function setGold(player, gold) {
    await db.player.update({ where: { id: player.id }, data: { gold } });
  }

  async function setTurns(player, currentTurns) {
    await db.turnBank.update({ where: { playerId: player.id }, data: { currentTurns } });
  }

  async function setRecovering(player, isRecovering) {
    await db.player.update({ where: { id: player.id }, data: { isRecovering } });
  }

  async function createSyntheticAccounts(prefix, count) {
    const accounts = [];
    for (let i = 0; i < count; i += 1) {
      const account = await db.account.create({
        data: {
          email: `${prefix}-${i}@parity.local`,
          passwordHash: 'synthetic-parity-hash',
          emailVerified: true,
        },
        select: { id: true },
      });
      accounts.push(account);
    }
    return accounts;
  }

  async function cleanupSyntheticAccounts(accounts) {
    if (accounts.length === 0) return;
    await db.account.deleteMany({
      where: { id: { in: accounts.map((acc) => acc.id) } },
    });
  }

  // ── 1. Friend requests, search, accept/decline, caps ─────────────────────

  await call('friends-request-self-refusal', 'a', 'POST /friends/request', { targetId: a.id });
  await call('friends-request-missing-refusal', 'a', 'POST /friends/request', { targetId: missing });

  // Mutual concurrent friend request race between a and c
  await race('friends-request-mutual-race', [
    ['a', 'POST /friends/request', { targetId: c.id }],
    ['c', 'POST /friends/request', { targetId: a.id }],
  ]);

  const mutualPending = await db.friendship.findFirst({
    where: {
      status: 'pending',
      OR: [
        { senderId: a.accountId, receiverId: c.accountId },
        { senderId: c.accountId, receiverId: a.accountId },
      ],
    },
    select: { id: true, senderId: true, receiverId: true },
  });
  if (!mutualPending) {
    throw new Error('Expected a pending friendship between a and c after mutual request race');
  }

  // Unrelated player d cannot decline a<->c request; missing id fails
  await call('friends-decline-unrelated-refusal', 'd', `POST /friends/requests/${mutualPending.id}/decline`);
  await call('friends-decline-missing-refusal', 'a', `POST /friends/requests/${missing}/decline`);

  // Receiver (or sender) declines/cancels the mutual pending request
  const decliner = mutualPending.receiverId === c.accountId ? 'c' : 'a';
  await call('friends-decline-pending', decliner, `POST /friends/requests/${mutualPending.id}/decline`);

  // Normal request flow: a -> b
  const reqAB = await call('friends-request-a-to-b', 'a', 'POST /friends/request', { targetId: b.id });
  if (!reqAB?.friendshipId) {
    throw new Error('Expected friendshipId from POST /friends/request');
  }
  const abFriendshipId = reqAB.friendshipId;

  await call('friends-request-already-pending-refusal', 'a', 'POST /friends/request', { targetId: b.id });
  await call('friends-request-reverse-pending-refusal', 'b', 'POST /friends/request', { targetId: a.id });

  await call('friends-search-by-username', 'a', 'POST /friends/request/search', { username: b.username });
  await call('friends-search-unknown', 'a', 'POST /friends/request/search', { username: 'no-such-player-xyz' });

  await call('friends-requests-incoming-b', 'b', 'GET /friends/requests/incoming');
  await call('friends-requests-outgoing-a', 'a', 'GET /friends/requests/outgoing');

  // Sender cannot accept own outgoing request; missing id fails
  await call('friends-accept-sender-refusal', 'a', `POST /friends/requests/${abFriendshipId}/accept`);
  await call('friends-accept-missing-refusal', 'b', `POST /friends/requests/${missing}/accept`);

  await call('friends-accept-b', 'b', `POST /friends/requests/${abFriendshipId}/accept`);
  await call('friends-request-already-friends-refusal', 'a', 'POST /friends/request', { targetId: b.id });

  // List friends & view profile
  await call('friends-list-a', 'a', 'GET /friends');
  await call('friends-profile-a-views-b', 'a', `GET /friends/${abFriendshipId}/profile`);
  await call('friends-profile-nonmember-refusal', 'c', `GET /friends/${abFriendshipId}/profile`);
  await call('friends-profile-missing-refusal', 'a', `GET /friends/${missing}/profile`);

  // Pending cap (MAX_PENDING_REQUESTS = 20) and friend cap (MAX_FRIENDS = 50)
  const capAccounts = await createSyntheticAccounts('cap-friend', 50);
  try {
    await db.friendship.createMany({
      data: capAccounts.slice(0, 20).map((acc) => ({
        senderId: d.accountId,
        receiverId: acc.id,
        status: 'pending',
      })),
    });
    await call('friends-request-max-pending-refusal', 'd', 'POST /friends/request', { targetId: c.id });
    await db.friendship.deleteMany({
      where: { senderId: d.accountId, receiverId: { in: capAccounts.slice(0, 20).map((acc) => acc.id) } },
    });

    await db.friendship.createMany({
      data: capAccounts.map((acc) => ({
        senderId: d.accountId,
        receiverId: acc.id,
        status: 'accepted',
      })),
    });
    await call('friends-request-max-friends-refusal', 'd', 'POST /friends/request', { targetId: c.id });
    await call('friends-request-target-max-friends-refusal', 'c', 'POST /friends/request', { targetId: d.id });
  } finally {
    await cleanupSyntheticAccounts(capAccounts);
  }

  // ── 2. Sparring ──────────────────────────────────────────────────────────

  await call('friends-spar-missing-refusal', 'a', `POST /friends/${missing}/spar`);
  await call('friends-spar-nonmember-refusal', 'c', `POST /friends/${abFriendshipId}/spar`);

  await setRecovering(a, true);
  await call('friends-spar-recovering-refusal', 'a', `POST /friends/${abFriendshipId}/spar`);
  await setRecovering(a, false);

  await setTurns(a, 50);
  await call('friends-spar-insufficient-turns-refusal', 'a', `POST /friends/${abFriendshipId}/spar`);
  await setTurns(a, 10000);

  await call('friends-spar-distinct-account-and-player-ids', 'a', `POST /friends/${abFriendshipId}/spar`);

  // ── 3. Mail & concurrent gift/gold-spend races ───────────────────────────

  // Make c and b friends too so both a and c can mail b concurrently
  const reqCB = await call('friends-request-c-to-b', 'c', 'POST /friends/request', { targetId: b.id });
  if (!reqCB?.friendshipId) {
    throw new Error('Expected friendshipId from c -> b request');
  }
  const cbFriendshipId = reqCB.friendshipId;
  await call('friends-accept-c-to-b', 'b', `POST /friends/requests/${cbFriendshipId}/accept`);

  await call('friends-mail-self-refusal', 'a', 'POST /friends/mail', {
    recipientId: a.id,
    subject: 'Self',
    body: 'Nope',
  });
  await call('friends-mail-missing-refusal', 'a', 'POST /friends/mail', {
    recipientId: missing,
    subject: 'Missing',
    body: 'Nope',
  });
  await call('friends-mail-not-friends-refusal', 'a', 'POST /friends/mail', {
    recipientId: c.id,
    subject: 'Not friends',
    body: 'Nope',
  });

  await setGold(a, 10);
  await call('friends-mail-insufficient-gold-refusal', 'a', 'POST /friends/mail', {
    recipientId: b.id,
    subject: 'Broke',
    body: 'Not enough gold',
  });
  await setGold(a, 20000);

  const sentMailRes = await call('friends-mail-send-a-to-b', 'a', 'POST /friends/mail', {
    recipientId: b.id,
    subject: 'Hello friend',
    body: 'Greetings from Forest Edge!',
  });
  const mailId = sentMailRes?.mail?.id;
  if (!mailId) {
    throw new Error('Expected mail.id from POST /friends/mail');
  }

  await call('friends-mail-unread-count-b', 'b', 'GET /friends/mail/unread-count');
  await call('friends-mail-inbox-b', 'b', 'GET /friends/mail/inbox?page=1');
  await call('friends-mail-sent-a', 'a', 'GET /friends/mail/sent?page=1');

  await call('friends-mail-read-nonmember-refusal', 'c', `GET /friends/mail/${mailId}`);
  await call('friends-mail-read-missing-refusal', 'b', `GET /friends/mail/${missing}`);
  await call('friends-mail-read-b', 'b', `GET /friends/mail/${mailId}`);
  await call('friends-mail-unread-count-after-read-b', 'b', 'GET /friends/mail/unread-count');

  await call('friends-mail-delete-nonmember-refusal', 'c', `DELETE /friends/mail/${mailId}`);
  await call('friends-mail-delete-missing-refusal', 'a', `DELETE /friends/mail/${missing}`);
  await call('friends-mail-delete-sender-a', 'a', `DELETE /friends/mail/${mailId}`);
  await call('friends-mail-delete-recipient-b', 'b', `DELETE /friends/mail/${mailId}`);

  // Two distinct accounts mailing the same recipient.
  await setGold(a, 500);
  await setGold(c, 500);
  await race('friends-mail-concurrent-distinct-accounts', [
    ['a', 'POST /friends/mail', { recipientId: b.id, subject: 'Gift A', body: 'Concurrent mail from A' }],
    ['c', 'POST /friends/mail', { recipientId: b.id, subject: 'Gift C', body: 'Concurrent mail from C' }],
  ]);

  // Exactly one postage fee remains for two sends.
  await setGold(a, 25);
  await race('friends-mail-last-postage', [
    ['a', 'POST /friends/mail', { recipientId: b.id, subject: 'Double 1', body: 'First attempt' }],
    ['a', 'POST /friends/mail', { recipientId: b.id, subject: 'Double 2', body: 'Second attempt' }],
  ]);
  await setGold(a, 20000);

  // ── 4. Blocking & Unfriending ────────────────────────────────────────────

  await call('friends-block-self-refusal', 'a', 'POST /friends/block', { targetId: a.id });
  await call('friends-block-missing-refusal', 'a', 'POST /friends/block', { targetId: missing });

  // c blocks a -> search hides c, and a cannot request c
  await call('friends-block-c-blocks-a', 'c', 'POST /friends/block', { targetId: a.id });
  await call('friends-search-blocked-hidden', 'a', 'POST /friends/request/search', { username: c.username });
  await call('friends-request-blocked-by-target-refusal', 'a', 'POST /friends/request', { targetId: c.id });
  await call('friends-request-blocker-to-blocked-refusal', 'c', 'POST /friends/request', { targetId: a.id });

  const blockListRes = await call('friends-block-list-c', 'c', 'GET /friends/block');
  const blockId = blockListRes?.blocks?.find((entry) => entry.playerId === a.id)?.blockId;
  if (!blockId) {
    throw new Error('Expected blockId for blocked player a in GET /friends/block');
  }

  await call('friends-unblock-other-player-refusal', 'a', `DELETE /friends/block/${blockId}`);
  await call('friends-unblock-missing-refusal', 'c', `DELETE /friends/block/${missing}`);
  await call('friends-unblock-c', 'c', `DELETE /friends/block/${blockId}`);

  // Unfriend refusals & valid unfriend
  await call('friends-unfriend-nonmember-refusal', 'c', `DELETE /friends/${abFriendshipId}`);
  await call('friends-unfriend-missing-refusal', 'a', `DELETE /friends/${missing}`);
  await call('friends-unfriend-a-and-b', 'a', `DELETE /friends/${abFriendshipId}`);
  await call('friends-unfriend-c-and-b', 'c', `DELETE /friends/${cbFriendshipId}`);
}
