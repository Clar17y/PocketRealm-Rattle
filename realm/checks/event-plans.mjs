// Node 24, offline. The original scheduler tells what a campaign must hold.
// Read {seed, zones, at, until} as JSON on stdin and write both records, the
// cards of the last one, newest first, and the texts of the events that a
// journey can find. The argument is the pinned game.
import {readFileSync} from 'node:fs';
import {fixture} from './event-reference.mjs';

const {seed, zones, at, until} = JSON.parse(readFileSync(0, 'utf8'));
const life = await fixture(process.argv[2]);
await life.open(seed, zones, at);
const first = life.world();
if (until > at) await life.settle(until);
const last = life.world();
const cards = [];
for (let i = 3; i < last.length; i += 4) {
  const [template, zone, target, start] = last.slice(i, i+4);
  const t = life.templates[template], name = life.names[t.targeting]?.(target);
  const [, hours, minutes] = await life.left(template, start, until);
  cards.unshift({zone, title:t.title.replace('{target}', name), text:t.description.replaceAll('{target}', name),
    share:(t.effectType.endsWith('_up') ? '+' : '-')+Math.round(t.effectValue*100)+'%',
    time:hours ? hours+'h'+(minutes ? ` ${minutes}m` : '') : minutes+'m'});
}
const found = life.templates.flatMap((t, i) => t.scope === 'zone' && t.targeting === 'zone' ? [[i, t.title, t.description]] : []);
console.log(JSON.stringify({first, last, cards, found}));
