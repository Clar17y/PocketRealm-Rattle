// Node 24. Answers bestiary_restart.py, one JSON line for each question. A
// question holds supplied victories, marks, explored turns and survived rounds.
// Only the pinned route and screen decide what comes back.
import {createInterface} from 'node:readline';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, source_sha256} from './bestiary-reference.mjs';

const {values: {game}} = parseArgs({options: {game: {type: 'string'}}});
const f = await fixture(game);
const answers = {
  about: () => ({revision, source_sha256, prefixes: f.prefixes, creatures: f.wild.map(m => [m.name, f.zones.indexOf(m.zone)]),
    explore: Object.fromEntries(f.zones.flatMap((z, i) => z.turnsToExplore ? [[i, z.turnsToExplore]] : []))}),
  async show(player) {
    const answer = await f.ask({...player, plain: true}), {heading, tiles} = f.list(answer);
    const open = tiles.filter(t => t.picture).map(t => t.id);
    return {heading, tiles, variants: f.variants(answer), pages: Object.fromEntries(open.map(id => [id, f.page(answer, id, false)]))};
  },
};

for await (const line of createInterface({input: process.stdin})) {
  const {ask, ...question} = JSON.parse(line);
  console.log(JSON.stringify(await answers[ask](question)));
}
