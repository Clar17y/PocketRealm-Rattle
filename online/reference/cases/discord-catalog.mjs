import { asBot } from './discord-link.mjs'

export default async function ({ call, db, missing, now }) {
  const ask = asBot(call)
  const season = (name, age) => db.season.create({ data: {
    name, startsAt: new Date(+now - age), endsAt: new Date(+now - 1), status: 'ended',
  } })
  const old = await season('First', 200000)
  const recent = await season('Second', 100000)
  const add = async (name, seasonId, tier) => {
    const zone = await db.zone.create({ data: { name, seasonId, travelCost: 1 } })
    const item = await db.itemTemplate.create({ data: { name: 'Blue Quartz', seasonId, tier, itemType: 'resource',
      baseStats: { armor: 5, luck: '1', dodge: 0, attack: -1, unknown: 2 } } })
    const mob = await db.mobTemplate.create({ data: {
      name: 'Quartz Bat', seasonId, zoneId: zone.id, hp: 10, accuracy: 1, defence: 1, evasion: 1,
      damageMin: 1, damageMax: 2, xpReward: 2, isExpeditionMob: true, flavorAppearance: name,
    } })
    await db.dropTable.create({ data: { mobTemplateId: mob.id, itemTemplateId: item.id, dropChance: '0.1234' } })
    await db.resourceNode.create({ data: { zoneId: zone.id, resourceType: item.name, baseYield: tier,
      skillRequired: 'mining', discoveryChance: '0.2534' } })
    return { zone, item, mob }
  }
  const look = async name => {
    await ask(name + '-item', 'items/lookup?q=Blue%20Quartz')
    await ask(name + '-mob', 'mobs/lookup?q=Quartz%20Bat')
    await ask(name + '-node', 'resources/lookup?q=Quartz')
  }
  const first = await add('Old Mine', old.id, 1)
  const second = await add('New Mine', recent.id, 2)
  await look('recent')
  const base = await add('Base Mine', null, 3)
  await look('base')
  await db.season.update({ where: { id: recent.id }, data: { status: 'active', endsAt: new Date(+now + 100000) } })
  await db.dropTable.create({ data: { mobTemplateId: second.mob.id, itemTemplateId: first.item.id, dropChance: '0.5555' } })
  await db.dropTable.create({ data: { mobTemplateId: base.mob.id, itemTemplateId: second.item.id, dropChance: '0.9001' } })
  const recipe = { resultTemplateId: second.item.id, skillType: 'refining', requiredLevel: 2, turnCost: 10,
    xpReward: 25, materials: [{ templateId: missing, quantity: 2 }, { templateId: base.item.id, quantity: 1 }] }
  await db.craftingRecipe.create({ data: { ...recipe, isAdvanced: true, requiredLevel: 8 } })
  const normal = await db.craftingRecipe.create({ data: recipe })
  await look('active')
  await db.craftingRecipe.update({ where: { id: normal.id }, data: { materials: {} } })
  await ask('legacy-recipe', 'items/lookup?q=Blue%20Quartz')
  await db.itemTemplate.update({ where: { id: second.item.id }, data: { itemType: 'other' } })
  await db.resourceNode.create({ data: { zoneId: first.zone.id, resourceType: 'Quartz Shard',
    skillRequired: 'mining', baseYield: 1, discoveryChance: '0.1' } })
  await ask('mixed-scopes', 'resources/lookup?q=quartz')
}
