import { lockInExpedition, stateFixtures } from '../fixtures.mjs'

export default async function ({ db, users, missing, now, call }) {
  const { a, b, c } = users
  const zoneId = a.currentZoneId
  const town = a.homeTownId
  const update = (data, id = a.id) => db.player.update({ where: { id }, data })
  const travel = (name, dest = town, who = 'a') => call(name, who, 'POST /zones/travel', { zoneId: dest })
  const explore = (name, params = {}, who = 'a') =>
    call(name, who, 'POST /exploration/start', { zoneId, turns: 100, ...params })
  const estimate = (name, turns, zone) =>
    call(name, 'a', 'GET /exploration/estimate?turns=' + turns + (zone ? '&zoneId=' + zone : ''))

  await estimate('estimate', 100)
  await estimate('estimate-zone', 2500, zoneId)
  await estimate('estimate-small', 10)
  await estimate('estimate-unknown', 100, missing)
  await explore('wrong-zone', { zoneId: town })
  await explore('over-maximum', { turns: 2501 })
  await explore('locked-tier', { tier: 4 })
  await explore('unknown-track', { trackingFamilyId: missing })
  await explore('unknown-node', { prospectingResourceNodeId: missing })
  await explore('incompatible', { trackingFamilyId: missing, prospectingResourceNodeId: missing })
  // Synthetic missing zone and zero HP outside recovery exercise distinct guards.
  await update({ currentZoneId: null })
  await travel('nowhere')
  await update({ currentZoneId: zoneId, currentHp: 0, lastHpRegenAt: now })
  await travel('zero-hp')
  await explore('zero-hp-explore')
  await stateFixtures(db).setRecovering(a, true)
  await travel('recovering')
  await explore('recovering-explore')

  const site = await db.encounterSite.findFirstOrThrow({ where: { playerId: a.id } })
  await update({ currentHp: 100, isRecovering: false, recoveryCost: null, activeEncounterSiteId: site.id })
  await travel('site')
  await explore('site-explore')
  await update({ activeEncounterSiteId: null })
  const other = await db.zone.findFirstOrThrow({ where: { name: 'Crystal Caverns' } })
  await db.playerZoneDiscovery.create({ data: { playerId: a.id, zoneId: other.id } })
  await travel('no-path', other.id)

  const pack = await db.itemTemplate.findFirstOrThrow({ where: { stackable: false } })
  await db.item.createMany({ data: Array.from({ length: 25 }, () => ({ ownerId: b.id, templateId: pack.id })) })
  await travel('heavy', town, 'b')
  await explore('heavy-explore', {}, 'b')

  await lockInExpedition(db, c.id, 'Voyagers', 'VOY')
  await travel('away', town, 'c')
  await explore('away-explore', {}, 'c')

  const { setTurns } = stateFixtures(db)
  await update({ lastTravelledFromZoneId: null })
  await setTurns(a, 0)
  await travel('no-turns')
  await explore('no-turns-explore')
  await setTurns(a, 10000)
  await travel('wild-travel')
  await update({ lastTravelledFromZoneId: null })
  await travel('town-departure', zoneId)
  const node = await db.resourceNode.findFirstOrThrow({ where: { zoneId } })
  await explore('prospect', { turns: 300, prospectingResourceNodeId: node.id })
  await explore('explore', { turns: 500 })
}
