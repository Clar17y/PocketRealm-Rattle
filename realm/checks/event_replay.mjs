// Node 24, offline. node realm/checks/event_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, source_sha256} from './event-reference.mjs';

export const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const encode = lines => Buffer.from(lines.join('\n')+'\n');
const minute = 60_000, hour = 60*minute, day = 24*hour;

// Cases come from their own stream, so that they never disturb the events.
function chooser(word) {
  return n => {
    word ^= word << 13;
    word ^= word >>> 17;
    word ^= word << 5;
    return (word >>> 0) % n;
  };
}

export async function corpus(game) {
  const f = await fixture(game);
  const inputs = [], outputs = [], marks = {};
  const coverage = {minutes:0, events:0, templates:0, families:0, resources:0, most:0, shared:0,
    finds:0, fullLand:0, fullZone:0, sameEffect:0, hosts:0, noHost:0, effects:0, cards:0};
  function ask(verb, fields, expected) {
    inputs.push([verb, ...fields].join('\t'));
    outputs.push(expected.join('\t'));
  }

  const starts = new Set(), templates = new Set(), targets = {family:new Set(), resource:new Set()};
  function observe(world) {
    coverage.most = Math.max(coverage.most, world[2]);
    const zones = [];
    for (let i = 3; i < world.length; i += 4) {
      const [template, zone, target, start] = world.slice(i, i+4);
      starts.add([zone, start].join());
      templates.add(template);
      targets[f.templates[template].targeting]?.add(target);
      if (zone && zones.includes(zone)) coverage.shared++;
      zones.push(zone);
    }
  }

  // Everybody in town, one character who stays, one who travels and explores,
  // a group with bosses and a crowd that is everywhere at once. Then many first
  // mornings, because later the land is mostly full. One in this many finds is
  // kept, and a boss appears after one in that many visits.
  const steps = [minute, hour, 6*hour, 30*hour];
  const lives = [
    {days:30, members:0, steps}, {days:90, members:1, steps}, {days:90, members:1, finds:60, steps},
    {days:200, members:3, finds:60, bosses:6, steps}, {days:40, members:20, finds:0, bosses:6, steps},
    ...Array.from({length:120}, (_, i) => ({days:0.25, members:1+i % 3, finds:5, bosses:2+i % 5, steps:[hour]})),
  ];
  let now = 1_700_000_000_123;
  for (const [i, life] of lives.entries()) {
    const choose = chooser(i+1), seed = [0, 99, 4_294_967_295, 7, 2_147_483_648][i] ?? i*7919;
    const places = () => Array.from({length:life.members}, () => i === 1 ? 10 : choose(11));
    const end = (now += day)+life.days*day;
    await f.open(seed, places(), now);
    const first = f.world(), alone = f.facts();
    ask('OPEN', [seed, ...alone, now], first);
    let boss = false;
    while (now < end) {
      const before = f.world(), facts = f.facts();
      now += choose(life.steps[choose(life.steps.length)]);
      await f.settle(now);
      const world = f.world(), [, fight] = facts;
      ask('SETTLE', [...before, ...facts, now], world);
      ask('VALID', [...world, now], [1]);
      observe(world);
      const zone = f.wild[choose(9)];
      ask('HERE', [...world, zone], await f.here(zone));
      ask('HOST', [...world, zone], [await f.hosts(zone)]);
      if (fight !== zone) coverage[outputs.at(-1) === '1' ? 'hosts' : 'noHost']++;
      else { inputs.pop(); outputs.pop(); } // The clock brings no second boss.
      // Look for all ten finds in one zone, up to one that is kept.
      const taken = world.filter((x, k) => k % 4 === 0 && k > 3 && x === zone).length+(fight === zone);
      const reason = world[2] === 4 ? 'fullLand' : taken > 1 ? 'fullZone' : 'sameEffect';
      for (let code = 0; code < 10; code++) {
        const keep = life.finds > 0 && choose(life.finds) === 0;
        const found = await f.find(zone, code, choose(2) ? 0.01 : 0.05, keep);
        ask('FIND', [...world, zone, code, fight, now], found ?? ['REFUSED']);
        coverage[found ? 'finds' : reason]++;
        if (keep && found) {
          ask('VALID', [...found, now], [1]);
          observe(found);
          break;
        }
      }
      if ('finds' in life && choose(2)) f.move(places());
      if (boss && choose(3) === 0) { f.beat(); boss = false; }
      else if (life.bosses && !boss && choose(life.bosses) === 0) { await f.meet(f.wild[choose(9)]); boss = true; }
    }
    coverage.minutes += life.days*day/minute;
    // Nothing changed for this one, so a single visit at the end sees the same.
    if (i < 2) ask('SETTLE', [...first, ...alone, now], f.world());
    if (i === 1) marks.months = inputs.length-1;
  }
  Object.assign(coverage, {events:starts.size, templates:templates.size, families:targets.family.size,
    resources:targets.resource.size});
  assert.deepEqual([coverage.templates, coverage.families, coverage.resources, coverage.most], [68, 19, 24, 4]);

  // Every event of a zone, alone and with each second one that it allows, both
  // without and with one that is everywhere. Then all of those alone.
  marks.effects = inputs.length;
  const spread = (i, families, items) => ({zone:() => [[i, 0]], family:() => families.map(id => [i, id]),
    resource:() => [...new Set(items)].map(id => [i, id])})[f.templates[i].targeting]();
  const every = {families:[...targets.family], items:[...targets.resource]};
  const wide = f.templates.flatMap((t, i) => t.scope !== 'world' ? []
    : spread(i, every.families, every.items).filter(([, id]) => !t.fixedTarget || f.names[t.targeting](id) === t.fixedTarget));
  let turn = 0;
  function effects(list, zone, near) {
    for (let k = 0; k < 3; k++) {
      const [family, item] = [near.families[k], near.items[k % near.items.length]];
      ask('EFFECTS', [list.length, ...list.flat(), zone, family, item], [1, ...f.effects(list, zone, family, item)]);
      coverage.effects++;
    }
  }
  for (const [zone, near] of f.near) {
    const own = f.templates.flatMap((t, i) => t.scope === 'zone' ? spread(i, near.families, near.items) : []);
    const kind = ([i]) => f.templates[i].effectType;
    const lists = [[], ...own.map(m => [m]), ...own.flatMap(a => own.filter(b => kind(a) !== kind(b)).map(b => [a, b]))];
    for (const list of lists) {
      effects(list, zone, near);
      effects([...list, wide[turn++ % wide.length]], zone, near);
    }
    for (const m of wide) {
      const about = f.templates[m[0]].targeting;
      effects([m], zone, {...near, ...(about === 'family' ? {families:[m[1], ...near.families]} : {items:[m[1], ...near.items]})});
    }
  }

  // The time on a card, around every change of a digit and at the end.
  marks.cards = inputs.length;
  const start = 1_800_000_000_000;
  for (const [template, length] of [[0, 6*hour], [6, 6*hour], [15, 4*hour], [58, 4*hour]]) {
    const passed = [0, 1, length+1, length+day];
    for (let t = minute; t <= length; t += minute) passed.push(t-1, t);
    for (const t of passed) {
      ask('LEFT', [template, start, start+t], await f.left(template, start, start+t));
      coverage.cards++;
    }
  }
  return {inputs, outputs, marks, coverage};
}

// Compare the bytes and name the first line that differs.
export function compare(inputs, expected, actual) {
  if (expected.equals(actual)) return;
  const [a, b] = [expected, actual].map(bytes => bytes.toString().split('\n'));
  const line = a.findIndex((text, i) => text !== b[i]);
  throw Error('Probe mismatch at line '+((line < 0 ? a.length-1 : line)+1)+
    ' ['+(inputs[line] ?? 'EOF')+'], expected '+a[line]+', received '+(b[line] ?? 'EOF'));
}

function controls(inputs, outputs, expected, {months, effects, cards}) {
  const labels = [];
  compare(inputs, expected, encode(outputs));
  function reject(name, line, bytes) {
    assert.throws(() => compare(inputs, expected, bytes), new RegExp('Probe mismatch at line '+(line+1)+' '));
    labels.push(name);
  }
  function change(name, line, place, value) {
    const fields = outputs[line].split('\t');
    assert.ok(place < fields.length && fields[place] !== String(value), name);
    reject(name, line, encode(outputs.with(line, fields.with(place, value).join('\t'))));
  }
  const world = outputs[months].split('\t');
  change('lateCheck', months, 0, Number(world[0])+minute);
  change('extraDraw', months, 1, Number(world[1])+1);
  change('otherEvent', months, 3, 0);
  change('otherZone', months, 4, 7);
  change('otherTarget', months, 5, 99);
  change('otherMinute', months, 6, Number(world[6])-minute);
  reject('lostEvent', months, encode(outputs.with(months, world.slice(0, -4).with(2, world[2]-1).join('\t'))));
  const refused = outputs.indexOf('REFUSED');
  reject('acceptedFind', refused, encode(outputs.with(refused, outputs[months])));
  // The last bit of the encounter rate.
  const varied = effects+outputs.slice(effects).findIndex(row => row.split('\t')[1] % 4 !== 0);
  change('lastBit', varied, 1, BigInt(outputs[varied].split('\t')[1])^1n);
  change('minuteLeft', cards, 2, 1);
  reject('omittedLine', outputs.length-1, encode(outputs.slice(0, -1)));
  reject('extraLine', outputs.length, encode([...outputs, '']));
  return labels;
}

async function replay() {
  const {values, positionals} = parseArgs({allowPositionals:true, options:{
    game:{type:'string'}, 'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/event_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs, outputs, marks, coverage} = await corpus(values.game);
  assert.equal(inputs.length, outputs.length);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs, outputs, expected, marks);
  const hashes = {source_sha256, input_sha256:hash(requests), output_sha256:hash(expected)};
  // Freeze both streams before the independent probe runs.
  assert.equal(hashes.input_sha256, 'b38d36f8c9eddf01fe940da4a263ebc093f551c7555d05310314cb149617db90');
  assert.equal(hashes.output_sha256, '09a63d8828763f8648a6d28948ae54dfbc6926fcb16605718306274c85b2240a');
  if (positionals.length) {
    const result = spawnSync(positionals[0], [], {
      env:{}, input:requests, timeout:90_000, maxBuffer:expected.length+65_536,
    });
    if (result.error) throw result.error;
    assert.equal(result.status, 0, 'Probe failed: '+(result.signal ?? result.status));
    assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
    compare(inputs, expected, result.stdout);
  }
  console.log(JSON.stringify({revision, compared:!!positionals.length, rows:inputs.length, ...coverage,
    negativeControls, ...hashes,
    observed:'Pinned scheduler once a minute, event service, discovery, encounter rate and card time.',
    supplied:'Tables in memory, clock, random words, positions, boss fights and requests.'}));
}

if (import.meta.main) await replay();
