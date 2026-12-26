export default async function ({ db, users, call }) {
  const a = users.a
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { zoneId: a.currentZoneId, name: 'Field Mouse' } })
  const gear = await db.itemTemplate.findFirstOrThrow({ where: { stackable: false, itemType: 'weapon' } })
  // A full bag and a guaranteed drop create the Redis session through the API.
  await db.item.createMany({ data: Array.from({ length: 24 }, () => ({ ownerId: a.id, templateId: gear.id })) })
  await db.dropTable.create({ data: { mobTemplateId: mouse.id, itemTemplateId: gear.id, dropChance: 1 } })
  const result = await call('overflow', 'a', 'POST /combat/start', {
    zoneId: a.currentZoneId, mobTemplateId: mouse.id,
  })
  const sessionId = result.pendingLootSessionId
  if (!sessionId) throw Error('no overflow session on full inventory')
  const get = 'GET /inventory/loot/' + sessionId
  await call('other-player', 'b', get)
  await call('pending', 'a', get)
  const item = await db.item.findFirstOrThrow({ where: { ownerId: a.id, templateId: gear.id } })
  await call('free-slot', 'a', 'DELETE /inventory/' + item.id)
  const claim = { sessionId, selectedIndices: [999, 0, 0] }
  await call('claim', 'a', 'POST /inventory/loot/claim', claim)
  await call('consumed', 'a', get)
  await call('double-claim', 'a', 'POST /inventory/loot/claim', claim)
}
