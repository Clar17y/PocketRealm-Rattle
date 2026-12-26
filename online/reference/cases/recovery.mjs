import { starterMaxHp, stateFixtures } from '../fixtures.mjs'

export default async function ({ call, race, db, users, now }) {
  const { a, b, c } = users
  const player = (p, data) => db.player.update({ where: { id: p.id }, data })
  const potion = await db.itemTemplate.findFirstOrThrow({ where: { name: 'Minor Health Potion' } })
  const item = await db.item.create({ data: { ownerId: a.id, templateId: potion.id } })
  await player(a, { currentHp: starterMaxHp, lastHpRegenAt: now })
  await call('already-full', 'a', 'POST /inventory/use', { itemId: item.id })
  const copper = await db.resourceNode.findFirstOrThrow({
    where: { zoneId: a.currentZoneId, resourceType: 'Copper Ore' },
  })
  const node = await db.playerResourceNode.create({ data: {
    playerId: a.id, resourceNodeId: copper.id, remainingCapacity: 1,
    discoveredAt: new Date(now.getTime() - 10 * 3600 * 1000),
  } })
  await call('decayed', 'a', 'POST /gathering/mine', { playerNodeId: node.id, turns: 30 })
  await call('cleaned-up', 'a', 'POST /gathering/mine', { playerNodeId: node.id, turns: 30 })
  await player(b, { currentHp: 10, lastHpRegenAt: now })
  await race('rest-twice', [['b', 'POST /hp/rest', { turns: 10 }], ['b', 'POST /hp/rest', { turns: 10 }]], '409 HP_STATE_CHANGED')
  await stateFixtures(db).setRecovering(c, true)
  await race('recover-twice', [['c', 'POST /hp/recover', {}], ['c', 'POST /hp/recover', {}]], '409 RECOVERY_STATE_CHANGED')
  await db.item.updateMany({ where: { ownerId: b.id }, data: { currentDurability: 1 } })
  await race('repair-outfit-twice', [
    ['b', 'POST /inventory/repair-equipped', {}], ['b', 'POST /inventory/repair-equipped', {}],
  ], '409 ITEM_STATE_CHANGED')
  const site = await db.encounterSite.findFirstOrThrow({ where: { playerId: a.id } })
  const turns = async () => (await db.turnBank.findUniqueOrThrow({ where: { playerId: a.id } })).currentTurns
  const before = await turns()
  await race('resolve-twice', [
    ['a', 'POST /combat/sites/' + site.id + '/auto-resolve'],
    ['a', 'POST /combat/sites/' + site.id + '/auto-resolve'],
  ], '500 INTERNAL_ERROR')
  const spent = before - await turns()
  if (spent !== 50) throw Error('Expected one 50-turn room debit, got ' + spent)
}
