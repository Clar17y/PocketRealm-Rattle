// Offline check by default. Regenerate with --write --game ../turns-lab.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision} from '../../inventory/pinned.mjs';

export const table = ['packages/shared/src/constants/npcDialogue.ts',
  'e69779ca6c75dbe0fed97109c269946c5ba03d36a2fa6169555144b4bf507192'];
export const OCCASIONS = ['greeting','idle','buy','sell','farewell'];
export const GAME = fileURLToPath(new URL('../../game/',import.meta.url));
const SCREENS = ['screens/Crafting','screens/Forge','screens/Inventory','screens/Quests','screens/Casino','screens/VexScreen',
  'screens/ZoneMap','screens/Gathering','screens/GuildScreen','guild/NoGuildView','screens/Exploration'];

// What a player can hear there: the lines of every person whose key stands in
// a page, for every occasion that this page brings about. The banner greets,
// talks and says goodbye by itself. A page without a banner names its occasion.
export async function heard(game = GAME) {
  const source = pinned(game,{people:table},{});
  const people = (await import(source.urls.people)).NPC_DIALOGUE;
  source.close();
  const found = new Map();
  for (const screen of SCREENS) {
    const text = execFileSync('git',['-C',game,'show',revision + ':apps/web/src/components/' + screen + '.tsx'],{encoding:'utf8'});
    const banner = text.includes('<NpcDialogueBanner ');
    const occasions = new Set(banner ? ['greeting','idle','farewell'] : []);
    for (const [,name] of text.matchAll(banner ? /triggerDialogueEvent\('(\w+)'\)/g : /getNpcLine\('[\w-]+', '(\w+)'\)/g)) occasions.add(name);
    const keys = Object.keys(people).filter(key => text.includes("'" + key + "'") || text.includes('"' + key + '"'));
    assert.ok(keys.length && occasions.size,screen);
    for (const key of keys) found.set(key,occasions.union(found.get(key) ?? new Set()));
  }
  return {people,found};
}

async function generate() {
  const {values} = parseArgs({options:{game:{type:'string'},write:{type:'boolean'}}});
  const {people,found} = await heard(values.game);
  const words = readFileSync(new URL('../chat/words/src/lib.rt',import.meta.url),'utf8');
  const keys = [...words.matchAll(/Person \{ key: "([\w-]+)"/g)].map(m => m[1]);
  assert.deepEqual(keys.toSorted(),[...found.keys()].toSorted());
  const rows = [];
  let count = 0;
  keys.forEach((key,person) => OCCASIONS.forEach((name,occasion) => {
    if (!found.get(key).has(name)) return;
    const lines = people[key].lines[name];
    count += lines.length;
    rows.push('        (' + person + ', ' + occasion + ') => &[',...lines.map(line => {
      assert.match(line,/^[\x20-\x7e]+$/);
      return '            ' + JSON.stringify(line) + ',';
    }),'        ],');
  }));
  const source = [
    '// Generated from ' + revision + ' by node realm/checks/people_data.mjs --write',
    '',
    '/// What this person of the list says on this occasion.',
    "pub fn lines(person: usize, occasion: u32) -> &'static [&'static str] {",
    '    match (person, occasion) {',
    ...rows,
    '        _ => &[],',
    '    }',
    '}',
    '',
  ].join('\n');
  const path = new URL('../chat/words/src/lines.rt',import.meta.url);
  if (values.write) writeFileSync(path,source);
  assert.ok(readFileSync(path,'utf8').replaceAll('\r\n','\n') === source,
    'The lines of the townspeople differ from the pinned game. Regenerate with --write.');
  console.log(revision,keys.length,'sets,',count,'lines match',createHash('sha256').update(source).digest('hex'));
}

if (import.meta.main) await generate();
