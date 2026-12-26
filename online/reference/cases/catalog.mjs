// A broken catalogue should produce the original errors with its genuine
// transaction boundaries. Preserve SQL constraints by using valid foreign keys.
export default async function ({ db, users, call, now, missing }) {
  const achievementId = 'family_vermin_5000'
  await db.playerAchievement.create({ data: { playerId: users.a.id, achievementId, unlockedAt: now } })
  const gloves = 'achievement_vermin_gloves'
  await db.itemTemplate.update({ where: { id: gloves }, data: { id: 'hidden-gloves' } })
  await call('missing-reward', 'a', 'POST /achievements/' + achievementId + '/claim')
  await db.itemTemplate.update({ where: { id: 'hidden-gloves' }, data: { id: gloves } })
  await call('reward-after-repair', 'a', 'POST /achievements/' + achievementId + '/claim')

  const dates = { startsAt: new Date(+now + 86400000), endsAt: new Date(+now + 5 * 86400000) }
  const target = await db.season.create({ data: { name: 'Upcoming', ...dates } })
  const other = await db.season.create({ data: { name: 'Elsewhere', ...dates } })
  const action = 'POST /admin/seasons/' + target.id + '/bootstrap'
  const foreign = await db.zone.create({ data: { name: 'Other Realm', seasonId: other.id, travelCost: 1 } })
  const mouse = await db.mobTemplate.findFirstOrThrow({ where: { name: 'Field Mouse' } })
  await db.mobTemplate.update({ where: { id: mouse.id }, data: { zoneId: foreign.id } })
  await call('foreign-zone', 'd', action)
  await db.mobTemplate.update({ where: { id: mouse.id }, data: { zoneId: mouse.zoneId } })
  const recipe = await db.craftingRecipe.findFirstOrThrow({ where: { seasonId: null } })
  for (const key of ['templateId', 'itemTemplateId']) {
    await db.craftingRecipe.update({ where: { id: recipe.id }, data: {
      materials: [{ [key]: missing, quantity: 1 }],
    } })
    await call('missing-material-' + key, 'd', action)
  }
}
