import { asBot } from './discord-link.mjs'

export default async function ({ call }) {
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
}
