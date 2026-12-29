import { asBot } from './discord-link.mjs'

export default async function ({ call, db }) {
  const ask = asBot(call)
  for (const [area, queries] of Object.entries({
    wiki: ['turns', '  TuRNs  ', 'combat', 'skill points', 'pvp', 'zzzzzzz'],
    items: ['Copper Ingot', '  coPPER   ingot ', 'Copper Ore', 'sword', 'Coper Ore', 'zzzzzzz'],
    mobs: ['Field Mouse', ' field   MOUSE ', 'Rat King', 'rat', 'Field Mous', 'zzzzzzz'],
    resources: ['Iron Ore', '  IRON   ore ', 'ore', 'wood', 'Coper Ore', 'zzzzzzz'],
  })) {
    const path = area === 'wiki' ? 'wiki/search' : area + '/lookup'
    for (const [i, q] of queries.entries()) await ask(area + '-' + i, path + '?q=' + encodeURIComponent(q))
    await ask(area + '-repeat', path + '?q=' + encodeURIComponent(queries[0]))
  }

  const lookup = (name, route, q) => ask(name, route + '?q=' + encodeURIComponent(q))
  await lookup('equipment', 'items/lookup', 'Wooden\ufeffSword')
  await lookup('satchel', 'items/lookup', 'Cloth Satchel')
  await lookup('distance', 'items/lookup', 'Copper Ore\u{1f600}\u{1f600}')
  await lookup('arena', 'wiki/search', 'arena')
  await lookup('treant', 'mobs/lookup', 'Dark Treant')
  await db.zone.update({ where: { id: '49b2bb4e-0000-4000-8000-000000000004' }, data: { difficulty: 3 } })
  await lookup('tin', 'resources/lookup', 'Tin Ore')
}
