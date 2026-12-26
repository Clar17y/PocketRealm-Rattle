export default async function ({ db, users, call, race, now }) {
  const { a, b, c } = users;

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

  // Extra gift fields probe the original text-only endpoint. Check the sender,
  // recipient and inventories as well as the postage and the actual mail rows.

  const blockedFriendship = await db.friendship.create({
    data: {
      senderId: a.accountId,
      receiverId: b.accountId,
      status: 'accepted',
      acceptedAt: now,
    },
    select: { id: true },
  });
  const other = await db.friendship.create({ data: {
    senderId: c.accountId, receiverId: b.accountId, status: 'accepted', acceptedAt: now,
  } })
  const weapon = await db.itemTemplate.findFirstOrThrow({ where: { itemType: 'weapon' } })
  const item = await db.item.create({ data: { ownerId: c.id, templateId: weapon.id } })
  await race('attempted-gold-and-item-gifts', [
    ['a', 'POST /friends/mail', { recipientId: b.id, subject: 'Gold', body: 'A present', giftGold: 100 }],
    ['c', 'POST /friends/mail', { recipientId: b.id, subject: 'Item', body: 'A present', giftItemId: item.id }],
  ])
  await call('recipient-balance', 'b', 'GET /player')
  await call('recipient-inventory', 'b', 'GET /inventory')
  await call('sender-inventory', 'c', 'GET /inventory')
  await db.friendship.delete({ where: { id: other.id } })

  const blockRow = await db.playerBlock.create({
    data: {
      blockerId: a.accountId,
      blockedId: b.accountId,
    },
    select: { id: true },
  });

  try {
    await call('gifts-mail-blocked-by-sender-refusal', 'a', 'POST /friends/mail', {
      recipientId: b.id,
      subject: 'Blocked sender',
      body: 'Sender blocked recipient',
    });
    await call('gifts-mail-blocked-by-recipient-refusal', 'b', 'POST /friends/mail', {
      recipientId: a.id,
      subject: 'Blocked recipient',
      body: 'Recipient blocked sender',
    });
  } finally {
    await db.playerBlock.deleteMany({ where: { id: blockRow.id } });
    await db.friendship.deleteMany({ where: { id: blockedFriendship.id } });
  }

  // ── 2. Accepting friend requests over caps at either side ────────────────

  const reqAB = await call('gifts-request-a-to-b', 'a', 'POST /friends/request', { targetId: b.id });
  const friendshipId = reqAB?.friendshipId;
  if (!friendshipId) {
    throw new Error('Expected friendshipId from POST /friends/request');
  }

  const capAccounts = await createSyntheticAccounts('gifts-cap', 50);
  try {
    // Receiver (b) at MAX_FRIENDS (50)
    await db.friendship.createMany({
      data: capAccounts.map((acc) => ({
        senderId: b.accountId,
        receiverId: acc.id,
        status: 'accepted',
        acceptedAt: now,
      })),
    });
    await call('gifts-accept-max-friends-refusal', 'b', `POST /friends/requests/${friendshipId}/accept`);

    await db.friendship.deleteMany({
      where: { senderId: b.accountId, receiverId: { in: capAccounts.map((acc) => acc.id) } },
    });

    // Sender (a) at TARGET_MAX_FRIENDS (50)
    await db.friendship.createMany({
      data: capAccounts.map((acc) => ({
        senderId: a.accountId,
        receiverId: acc.id,
        status: 'accepted',
        acceptedAt: now,
      })),
    });
    await call('gifts-accept-target-max-friends-refusal', 'b', `POST /friends/requests/${friendshipId}/accept`);
  } finally {
    await cleanupSyntheticAccounts(capAccounts);
    await db.friendship.deleteMany({ where: { id: friendshipId } });
  }
}
