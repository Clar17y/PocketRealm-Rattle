// Node 24, offline. Check by default or regenerate with --write [--game PATH].
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {compileFunction} from 'node:vm';
import {pinned, revision} from '../../inventory/pinned.mjs';

const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {urls, close} = pinned(game, {templates:['packages/shared/src/constants/worldEventTemplates.ts',
  '3c755e696355608aa4e096811b19d5dff8ae4fc8b5e75960ffcb819759dac433']}, {});
const {WORLD_EVENT_TEMPLATES: templates} = await import(urls.templates).finally(close);

// The names that the screens give to an effect.
function screen(name, sha256, end, names) {
  const source = execFileSync('git', ['-C', game, 'show', revision+':apps/web/src/components/'+name]);
  assert.equal(createHash('sha256').update(source).digest('hex'), sha256);
  const text = source.toString(), start = text.search(/^function /m), stop = text.indexOf(end);
  assert.ok(start > 0 && stop > start);
  return compileFunction(stripTypeScriptTypes(text.slice(start, stop))+'\nreturn {'+names+'};')();
}
const page = screen('screens/WorldEvents.tsx',
  '187ad013f9a43fae928b933cd31cfc34115017a9eb87d90dffbadbcb8d174c1c', 'function eventTypeColor', 'effectLabel');
const badge = screen('common/EventBadge.tsx',
  'e0dbeb777cd0d0bd6709723282934e39cfaff5ee989beb7220c6d647945763ba', 'export function EventBadge(',
  'effectLabel, isPlayerBuff');

const roster = readFileSync(new URL('../roster/src/data.rt', import.meta.url), 'utf8');
function ids(row) {
  const index = new Map([...roster.matchAll(row)].map(([, id, name]) => [name, id]));
  return name => index.get(name) ?? assert.fail('unknown ' + name);
}
const family = ids(/^ +(\d+) => \("families\.\w+", "([^"]+)"/gm);
const item = ids(/^ +(\d+) => \("\w+\.\w+", "([^"]+)", "\w+", \d, (?:true|false)\),$/gm);
const effects = ['damage', 'hp', 'spawn_rate', 'drop_rate', 'yield'].flatMap(e => [e + '_up', e + '_down']);

const labels = effects.map((e, i) => {
  const name = page.effectLabel(e, 0).slice(0, -4);
  assert.equal(page.effectLabel(e, 0.25), name+(i % 2 ? ' -25%' : ' +25%'));
  return `        ${i+1} => (${JSON.stringify(name)}, ${JSON.stringify(badge.effectLabel(e))}, ${badge.isPlayerBuff(e)}),`;
});

const rules = [], texts = [];
for (const [i, t] of templates.entries()) {
  const effect = effects.indexOf(t.effectType) + 1;
  const percent = Math.round(t.effectValue * 100);
  const aim = ['zone', 'family', 'resource'].indexOf(t.targeting);
  // What the kernel derives instead of storing it.
  assert.equal(t.scope, i < 15 ? 'zone' : 'world');
  assert.equal(t.type, effect < 7 ? 'mob' : 'resource');
  assert.equal(percent / 100, t.effectValue);
  assert.ok(effect > 0 && aim >= 0 && Number.isInteger(t.weight));
  assert.ok(aim === 0 || t.targeting === (t.type === 'mob' ? 'family' : 'resource'));
  assert.equal(t.fixedTarget !== undefined, i >= 15 && i < 58);
  assert.ok(t.title.split('{target}').length <= 2);
  const target = t.fixedTarget === undefined ? 'None' : `Some(${(aim === 1 ? family : item)(t.fixedTarget)})`;
  rules.push(`        ${i} => (${effect}, ${percent}, ${t.weight}, ${aim}, ${target}),`);
  texts.push(`        ${i} => (${JSON.stringify(t.title)}, ${JSON.stringify(t.description)}),`);
}
const text = `//! WORLD_EVENT_TEMPLATES at 49b2bb4, in the original order. Regenerate with
//! node realm/checks/event_data.mjs --write

pub const COUNT: u32 = ${templates.length};

// Effect, percentage, weight, aim and fixed target.
#[total]
pub fn numbers(template: u32) -> (u32, u32, u32, u32, Option<u32>)
    ensures effect { result.0 ≡ specs.effect template }
    ensures percent { result.1 ≡ specs.percent template }
    ensures weight { result.2 ≤ 20 }
    ensures aim { result.3 ≡ specs.aim template }
{
    match template {
${rules.join('\n')}
        _ => (0, 0, 0, 0, None),
    }
}

/// Title and description. Both call the target {target}.
#[total]
pub fn text(template: u32) -> (&'static str, &'static str) {
    match template {
${texts.join('\n')}
        _ => ("", ""),
    }
}

/// What a page and a badge call an effect and whether it helps the player.
#[total]
pub fn label(effect: u32) -> (&'static str, &'static str, bool) {
    match effect {
${labels.join('\n')}
        _ => ("", "", false),
    }
}
`;
const path = new URL('../worldevents/src/data.rt', import.meta.url);
if (values.write) writeFileSync(path, text);
else assert.equal(readFileSync(path, 'utf8'), text);
console.log(revision, templates.length + ' event templates match');
