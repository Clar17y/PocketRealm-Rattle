import { expeditionMember, tierOneRooms } from '../fixtures.mjs'

export default async function ({ users, db, call, refuse, race, missedRace }) {
  const { a, b, c } = users
  await db.player.update({ where: { id: a.id }, data: { currentZoneId: a.homeTownId } })
  await db.pvpRating.createMany({ data: [a, b].map(user => ({ playerId: user.id })) })
  await refuse(409, 'OUT_OF_BRACKET', 'opponent-moved', 'a', 'POST /pvp/challenge', { targetId: b.id }, {
    interleave: { kind: 'bracket', lock: a.id, defender: b.id },
  })

  const guild = await db.guild.create({ data: { leaderId: a.id, name: 'Night Watch', tag: 'NITE' } })
  await db.guildMember.create({ data: { guildId: guild.id, playerId: a.id, role: 'leader' } })
  // Simulate a competing round advance without playing the intervening combat.
  const expedition = await db.guildExpedition.create({ data: {
    status: 'in_progress', guildId: guild.id, launchedBy: a.id, ...await tierOneRooms(db),
    members: { create: expeditionMember(a.id) },
  } })
  await refuse(409, 'CONCURRENT_MODIFICATION', 'round-advanced', 'a', 'POST /expedition/' + expedition.id + '/auto-resolve', {}, {
    interleave: { kind: 'expedition', lock: expedition.id },
  })
  // Defensive check for a project key removed from the catalogue.
  const project = await db.guildProject.create({ data: { guildId: guild.id, projectKey: 'retired' } })
  const ore = await db.itemTemplate.findFirstOrThrow({ where: { name: 'Copper Ore' } })
  await call('retired-project', 'a', 'POST /guild/' + guild.id + '/projects/' + project.id +
    '/contribute/materials', { templateId: ore.id, quantity: 1 })

  // Let auto-resolution read the site before its owner abandons it.
  const site = await db.encounterSite.findFirstOrThrow({ where: { playerId: c.id } })
  const path = 'POST /combat/sites/' + site.id
  const [resolution] = await race('abandon-in-progress', [
    ['c', path + '/auto-resolve'], ['c', path + '/abandon', {}, 25],
  ], '409 ENCOUNTER_SITE_UNAVAILABLE')
  if (resolution?.error?.code !== 'ENCOUNTER_SITE_UNAVAILABLE')
    missedRace('Abandonment must land between the two site reads')
}
