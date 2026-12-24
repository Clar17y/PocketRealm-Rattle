// Node 24, offline. Check by default or regenerate with --write [--game PATH].
import assert from 'node:assert/strict';
import {readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision} from '../../inventory/pinned.mjs';

const {values} = parseArgs({options:{game:{type:'string'}, write:{type:'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {urls, close} = pinned(game, {templates:['packages/shared/src/constants/worldEventTemplates.ts',
  '3c755e696355608aa4e096811b19d5dff8ae4fc8b5e75960ffcb819759dac433']}, {});
const {WORLD_EVENT_TEMPLATES: templates} = await import(urls.templates).finally(close);

const roster = readFileSync(new URL('../roster/src/data.rt', import.meta.url), 'utf8');
function ids(row) {
  const index = new Map([...roster.matchAll(row)].map(([, id, name]) => [name, id]));
  return name => index.get(name) ?? assert.fail('unknown ' + name);
}
const family = ids(/^ +(\d+) => \("families\.\w+", "([^"]+)"/gm);
const item = ids(/^ +(\d+) => \("\w+\.\w+", "([^"]+)", "\w+", \d, (?:true|false)\),$/gm);
const effects = ['damage', 'hp', 'spawn_rate', 'drop_rate', 'yield'].flatMap(e => [e + '_up', e + '_down']);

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
`;
const path = new URL('../worldevents/src/data.rt', import.meta.url);
if (values.write) writeFileSync(path, text);
else assert.equal(readFileSync(path, 'utf8'), text);
console.log(revision, templates.length + ' event templates match');
