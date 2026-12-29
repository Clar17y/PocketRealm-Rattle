import { asBot } from './discord-link.mjs'

export default async function ({ call }) {
  const ask = asBot(call)
  const bad = '400 VALIDATION_ERROR'
  for (const path of ['wiki/search', 'items/lookup', 'mobs/lookup', 'resources/lookup']) {
    const name = path.split('/')[0]
    const max = name === 'wiki' ? 120 : 64
    await ask(name + '-missing', path, undefined, bad)
    await ask(name + '-blank', path + '?q=%20', undefined, bad)
    await ask(name + '-min', path + '?q=z')
    await ask(name + '-max', path + '?q=%20' + 'a'.repeat(max) + '%20')
    await ask(name + '-long', path + '?q=' + 'a'.repeat(max + 1), undefined, bad)
    await ask(name + '-array', path + '?q=a&q=b', undefined, bad)
    await ask(name + '-extra', path + '?q=a&more=x', undefined, bad)
  }
}
