import assert from 'node:assert/strict'
import { draws, itemFixtures } from '../fixtures.mjs'

// The recorded world is older than the rows that vermin in the cave have of their own.
const NEST = { 'Crawler Chitin': [0.7, 2, 4], 'Rat Tail': [0.7, 3, 5], 'Spider Silk': [0.7, 3, 6], 'Rat Pelt': [0.6, 2, 4], 'Health Potion': [0.4, 1, 1] }

/** The chest at the end of an encounter site pays by the monsters that were beaten there. */
export default async function ({ db, users, call, now }) {
  const { findTemplate } = itemFixtures(db)
  const find = (table, name) => db[table].findFirstOrThrow({ where: { name } })
  const ok = (name, who, route, body, more) => call(name, who, route, body, { expected: '200', ...more })
  const ready = (who, more) => db.player.update({ where: { id: users[who].id }, data: { currentHp: 400, lastHpRegenAt: now, ...more } })

  const vermin = await find('mobFamily', 'Vermin'), cave = await find('zone', 'Cave Entrance')
  for (const chestRarity of ['uncommon', 'rare', 'epic'])
    for (const [name, [dropChance, minQuantity, maxQuantity]] of Object.entries(NEST))
      await db.chestDropTable.create({ data: { mobFamilyId: vermin.id, zoneId: cave.id, chestRarity,
        itemTemplateId: (await findTemplate(name)).id, dropChance, minQuantity, maxQuantity } })
  await db.chestDropTable.deleteMany({ where: { mobFamilyId: (await find('mobFamily', 'Harpies')).id } })

  // Each monster has the role that it has in its family. The rooms hold monsters as [name, status].
  const site = async (who, zoneName, familyName, rooms, totalRooms = rooms.length) => {
    const zone = await find('zone', zoneName), family = await find('mobFamily', familyName)
    const members = await db.mobFamilyMember.findMany({ where: { mobFamilyId: family.id, mobTemplate: { zoneId: zone.id } },
      include: { mobTemplate: true } })
    const mobs = rooms.flatMap((monsters, room) => monsters.map(([name, status = 'alive']) => {
      const { mobTemplateId, role } = members.find(member => member.mobTemplate.name === name)
      return { mobTemplateId, role, status, prefix: null, room: rooms.length > totalRooms ? room : room + 1 }
    })).map((mob, slot) => ({ slot, ...mob }))
    await ready(who, { currentZoneId: zone.id })
    const { id } = await db.encounterSite.create({ data: { playerId: users[who].id, zoneId: zone.id, mobFamilyId: family.id, name: 'Camp',
      size: 'small', discoveredAt: now, currentRoom: 1, totalRooms, mobs: { mobs } } })
    return 'POST /combat/sites/' + id
  }
  const loot = {}
  const keep = (name, { chestReward }) => { loot[name] = chestReward.materials.map(item => item.name) }

  // Nobody is left in the room that the player enters, and somebody in one that lies behind. So the chest opens without a fight.
  const open = async (name, who, zoneName, familyName, totalRooms, beaten, left, more) => {
    const as = status => monster => [monster, status]
    const rooms = [[[left[0]], ...left.map(as('decayed'))], beaten.map(as('defeated')), ...Array(totalRooms - 1).fill([])]
    const reply = await ok(name, who, await site(who, zoneName, familyName, rooms, totalRooms) + '/start-room', undefined, more)
    assert(reply.siteAutoCleared)
    keep(name, reply)
    return reply
  }
  const [rat, beetle, spider, queen] = ['Cave Rat', 'Cavern Beetle', 'Giant Cave Spider', 'Rat Matriarch']
  const nest = (name, ...more) => open(name, 'a', 'Cave Entrance', 'Vermin', ...more)
  await nest('beetles', 2, [beetle, beetle, beetle], [rat, rat])
  await nest('beetles-and-a-spider', 3, [beetle, beetle, spider, spider], [rat])
  const taught = await nest('a-recipe', 4, [rat, beetle, queen], [spider], draws('0000c4e57020'))
  const worn = await nest('a-finished-piece', 4, [rat, beetle, queen], [spider], draws('0000c4e5700b'))
  assert(taught.chestReward.recipe && !worn.chestReward.recipe)
  // A chest with potions alone holds no more than its guaranteed material, which comes from the next better chest.
  await open('bats', 'a', 'Cave Entrance', 'Bats', 1, ['Cave Bat', 'Vampire Bat'], ['Dire Bat'])

  // What a family is known for comes first, but only from who drops it.
  const plains = (name, ...more) => open(name, 'a', 'Whispering Plains', 'Wolves', ...more)
  await plains('coyotes', 1, ['Coyote', 'Coyote'], ['Warg', 'Warg'])
  await plains('wargs', 2, ['Warg', 'Plains Wolf', 'Warg'], ['Coyote'])
  const ruins = (name, family, ...more) => open(name, 'a', 'Sunken Ruins', family, ...more)
  await ruins('knights', 'Undead', 3, ['Skeletal Knight', 'Skeletal Knight'], ['Lich', 'Drowned Sailor'])
  await ruins('a-captain', 'Undead', 3, ['Skeletal Knight', 'Spectral Captain'], ['Lich'])
  // Who leaves nothing of its own can leave anything.
  await ruins('oozes', 'Abominations', 2, ['Ooze', 'Ooze', 'Ooze'], ['Flesh Golem'])
  // No goblin there has a crude gemstone, and no treant a maple log. So these come from all of them.
  await open('goblins', 'a', 'Crystal Caverns', 'Goblins', 4, ['Goblin Gem Hunter', 'Goblin King', 'Goblin Artificer'], ['Goblin Tunneler'])
  await open('treants', 'a', 'Ancient Grove', 'Treants', 3, ['Dark Treant', 'Ancient Treant'], ['Moss Golem'])
  // Nobody was beaten, and a chest without any rows.
  await plains('nobody', 2, [], ['Coyote', 'Coyote'])
  await open('harpies', 'a', 'Whispering Plains', 'Harpies', 3, ['Harpy', 'Harpy Windcaller'], ['Harpy Scout'])

  // A bag with room for one more thing.
  const { id: itemId } = await findTemplate('Iron Longsword')
  const held = await db.item.count({ where: { ownerId: users.c.id, inStash: false, equipment: { none: {} } } })
  await db.item.createMany({ data: Array.from({ length: 23 - held }, () => ({ ownerId: users.c.id, templateId: itemId })) })
  assert((await open('full-bag', 'c', 'Cave Entrance', 'Vermin', 4, [rat, beetle, spider, queen], [beetle])).pendingLootSessionId)

  // The same after fights: three rooms that the template wins alone, and two of which the player fights the last one by hand.
  const blade = await db.item.create({ data: { ownerId: users.b.id, templateId: itemId, rarity: 'common', quantity: 1, currentDurability: 120, maxDurability: 120 } })
  const wear = (slot, itemId) => db.playerEquipment.update({ where: { playerId_slot: { playerId: users.b.id, slot } }, data: { itemId } })
  await wear('main_hand', blade.id)
  await wear('off_hand', null)
  await ready('b', { attributes: { vitality: 60, strength: 40, dexterity: 0, intelligence: 0, luck: 0, evasion: 0 } })
  await db.combatTemplate.create({ data: { playerId: users.b.id, name: 'Plan', isActive: true,
    slots: { create: ['normal_attack', 'heavy_attack', 'light_attack'].map((actionId, sortOrder) => ({ sortOrder, actionId })) } } })
  const pack = await site('b', 'Whispering Plains', 'Wolves', [[['Coyote'], ['Plains Wolf']], [['Coyote'], ['Warg']], [['Pack Alpha']]])
  for (const room of [1, 2, 3]) {
    const reply = await ok('pack-room-' + room, 'b', pack + '/auto-resolve')
    assert.equal(reply.outcome, room === 3 ? 'site_cleared' : 'cleared')
    if (room === 3) keep('pack', reply)
    await ready('b')
  }
  const den = await site('b', 'Cave Entrance', 'Vermin', [[[beetle], [beetle]], [[rat]]])
  await ok('den-room-1', 'b', den + '/auto-resolve')
  await ready('b')
  await ok('den-room-2', 'b', den + '/start-room')
  for (let round = 1, reply = { outcome: 'ongoing' }; reply.outcome === 'ongoing'; round++) {
    reply = await ok('den-round-' + round, 'b', den + '/round', { action: 'normal_attack' })
    if (reply.siteCleared) keep('den', reply)
  }

  const has = (chest, ...names) => names.some(name => loot[chest].includes(name))
  assert(has('beetles', 'Crawler Chitin') && !has('beetles', 'Rat Tail', 'Rat Pelt', 'Spider Silk'))
  assert(has('beetles-and-a-spider', 'Spider Silk') && !has('beetles-and-a-spider', 'Rat Tail', 'Rat Pelt'))
  assert(!has('coyotes', 'Warg Hide') && has('wargs', 'Warg Hide'))
  assert(!has('knights', 'Spectral Silk', 'Lich Dust') && has('a-captain', 'Spectral Silk'))
  assert(has('oozes', 'Eldritch Fragment') && has('goblins', 'Crude Gemstone') && has('treants', 'Maple Log'))
  assert(has('bats', 'Bat Wing') && loot.nobody.length && !loot.harpies.length)
}
