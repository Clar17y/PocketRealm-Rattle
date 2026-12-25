// Node 24, offline. node realm/checks/event_effects.mjs (PROBE | --reference-only)
// What zone events change: how often a turn meets enemies, which ones, what
// lives at a site, health and damage in the wild and in rooms, and gathering.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {revision} from '../../inventory/pinned.mjs';
import {warriors} from './arena-reference.mjs';
import {fixture, source_sha256} from './event-reference.mjs';
import {compare, encode, hash} from './event_replay.mjs';
import {gather, resources} from './harvest-reference.mjs';
import {meeting, mobs, roll, unlocked, zones} from './land-reference.mjs';
import {discover, families} from './places-reference.mjs';

const start = 1_800_000_000_000, day = 86_400_000;

async function corpus() {
  const f = await fixture();
  const inputs = [], outputs = [], coverage = {rolls:0, ambushes:0, sites:0, warriors:0, deposits:0,
    otherAmbush:0, otherSite:0, moreEncounters:0, fewerEncounters:0, stronger:0, weaker:0,
    beyondNode:0, exhausted:0, costlier:0, unaffordable:0};
  let word = 1;
  const choose = n => { word = (Math.imul(word, 1664525)+1013904223) >>> 0; return Math.floor(word/2**32*n); };
  const pick = list => list[choose(list.length)];
  function ask(verb, fields, expected) {
    inputs.push([verb, ...fields].join('\t'));
    assert.ok(typeof expected === 'string' || expected.every(Number.isSafeInteger), verb);
    outputs.push(typeof expected === 'string' ? 'ERR\t'+expected : expected.join('\t'));
  }

  const number = new Map(f.near.flatMap(([, near]) => near.items).map(id => [f.names.resource(id), id]));

  // Up to two events of a zone with different effects and one everywhere.
  const kinds = {zone:() => [0], family:near => near.families, resource:near => near.items};
  const every = {families:families.map((_, i) => i), items:[...number.values()]};
  const marks = (scope, near) => f.templates.flatMap((t, i) => t.scope !== scope ? [] : kinds[t.targeting](near)
    .filter(id => !t.fixedTarget || f.names[t.targeting](id) === t.fixedTarget).map(id => [i, id]));
  const own = new Map(f.near.map(([zone, near]) => [zone, marks('zone', near)])), wide = marks('world', every);
  const effect = ([i]) => f.templates[i].effectType;
  function events(zone, about = () => true) {
    const list = [], first = own.get(zone).filter(about), everywhere = wide.filter(about);
    if (choose(4)) list.push(pick(first));
    const second = pick(own.get(zone));
    if (list.length && choose(2) && effect(second) !== effect(list[0])) list.push(second);
    if (!list.length || choose(2)) list.push(pick(everywhere));
    return list;
  }
  const flat = list => [list.length, ...list.flat()];
  // The families and the creatures of the other references. The original takes
  // a family without an ID for none, so the first one must not be number 0.
  const kin = families.map(x => x.id);
  const home = known => ({spawnMods:{global:known.general, byFamily:new Map(kin.map((id, i) => [id, known.own(i)]))},
    cachedZoneEvents:[], cachedWorldEvents:[]});
  const zoneFamilies = kin.map((mobFamilyId, i) => ({mobFamilyId,
    mobFamily:{members:mobs.flatMap((m, k) => f.kin[k] === i ? [{mobTemplate:{id:m.id}}] : [])}}));
  const mobToFamilyMap = new Map(mobs.map((m, k) => [m.id, kin[f.kin[k]]]));
  const wilds = known => ({...home(known), zoneFamilies, mobToFamilyMap,
    computeZoneModifiers:(a, b, {mobFamilyId}) => known.enemy(kin.indexOf(mobFamilyId))});

  const about = (...types) => m => types.includes(effect(m));
  const spawning = about('spawn_rate_up', 'spawn_rate_down');
  for (const zone of f.wild) {
    const {turnsToExplore:full} = zones[zone];
    for (let i = 0; i < 60; i++) {
      const list = events(zone, spawning), known = f.under(list), rate = known.rate(zone);
      // Every zone is known. Events never change the chance to find another.
      const request = [zone, pick([0, full/4, full/2, full]), 2047, choose(2), 100+choose(300), choose(2**32)];
      ask('ROLL', [...request, ...flat(list)], roll(...request, rate));
      coverage.rolls++;
      coverage[rate > 1 ? 'moreEncounters' : 'fewerEncounters'] += Number(rate !== 1);
    }
    for (let i = 0; i < 400; i++) {
      const list = events(zone, about('spawn_rate_up', 'spawn_rate_down', 'hp_up', 'hp_down', 'damage_up', 'damage_down'));
      const progress = pick([0, full/4, full/2, full]), tier = 1+choose(unlocked(zone, progress)), seed = choose(2**32);
      const met = meeting(zone, progress, tier, seed, wilds(f.under(list)));
      ask('AMBUSH', [zone, progress, tier, seed, ...flat(list)], [...met.row, ...met.stats]);
      coverage.ambushes++;
      coverage.otherAmbush += Number(meeting(zone, progress, tier, seed).row[0] !== met.row[0]);
    }
    for (let i = 0; i < 150; i++) {
      const list = events(zone, spawning), tier = 1+choose(4), seed = choose(2**32);
      const site = await discover(zone, tier, seed, home(f.under(list)));
      ask('SITE', [zone, tier, seed, ...flat(list)], [site.family, site.size, site.slots.length, site.seed, ...site.slots.flat()]);
      coverage.sites++;
      coverage.otherSite += Number((await discover(zone, tier, seed)).family !== site.family);
    }
  }

  // Every creature with every prefix and role, alone and under four sets.
  for (const [mob, family] of f.kin.entries()) {
    const zone = f.wild.find(z => zones[z].id === mobs[mob].zoneId);
    const mine = m => about('hp_up', 'hp_down', 'damage_up', 'damage_down')(m) && (f.templates[m[0]].targeting === 'zone' || m[1] === family);
    for (const list of [[], ...Array.from({length:4}, () => events(zone, mine))]) {
      const known = f.under(list).enemy(family), rows = await warriors(mob, known);
      rows.forEach((row, i) => ask('ROOM', [mob, Math.floor(i/3), i % 3, ...flat(list)], row));
      coverage.warriors += rows.length;
      coverage[known.mobHpMultiplier > 1 ? 'stronger' : 'weaker'] += Number(known.mobHpMultiplier !== 1);
    }
  }

  for (const [id, node] of resources.entries()) {
    const zone = zones.findIndex(z => z.id === node.zoneId), item = f.near.find(([z]) => z === zone)[1].items;
    for (let i = 0; i < 120; i++) {
      const target = pick(item), list = events(zone, m => about('yield_up', 'yield_down')(m)
        && (f.templates[m[0]].targeting === 'zone' || m[1] === target));
      const factor = f.under(list).node(number.get(node.resourceType));
      const remaining = 1+choose(node.maxCapacity), offer = pick([29, 30, 40, 100, 1000, 9000]), level = node.levelRequired+choose(20);
      const time = start+choose(day), champion = choose(2), seed = choose(2**32), luck = choose(9);
      const request = [id, remaining, 0, start, time, zone, offer, Math.min(level, 100), champion, seed, luck];
      const [here, ...rest] = [await gather(...request, factor), await gather(...request)];
      for (const verb of zone === 1 ? ['NODE', 'FIELD'] : ['NODE']) ask(verb, [...request, ...flat(list)], here);
      coverage.deposits++;
      if (here === 'INSUFFICIENT_TURNS') coverage.unaffordable++;
      if (typeof here === 'string') continue;
      coverage.exhausted += Number(factor > 1 && here[0] === 0 && rest[0][0] !== 0);
      coverage.beyondNode += Number(here[4] > remaining);
      coverage.costlier += Number(here[3]/here[2] > 30);
    }
  }
  return {inputs, outputs, coverage};
}

function controls(inputs, outputs, expected) {
  const labels = [];
  function change(name, verb, place, value) {
    const line = inputs.findIndex((row, i) => row.startsWith(verb+'\t') && !outputs[i].startsWith('ERR'));
    const fields = outputs[line].split('\t');
    assert.notEqual(fields[place], String(value(Number(fields[place]))), name);
    const changed = encode(outputs.with(line, fields.with(place, value(Number(fields[place]))).join('\t')));
    assert.throws(() => compare(inputs, expected, changed), new RegExp('Probe mismatch at line '+(line+1)+' '));
    labels.push(name);
  }
  change('otherTurn', 'ROLL', 2, n => n ^ 1);
  change('otherCreature', 'AMBUSH', 0, n => n+1);
  change('oneMoreHealth', 'AMBUSH', 4, n => n+1);
  change('otherFamily', 'SITE', 0, n => n+1);
  change('oneLessDamage', 'ROOM', 2, n => n-1);
  change('otherCost', 'NODE', 3, n => n+1);
  change('otherYield', 'FIELD', 4, n => n+1);
  assert.throws(() => compare(inputs, expected, encode(outputs.slice(0, -1))), /Probe mismatch/);
  return [...labels, 'omittedLine'];
}

const [probe, ...more] = process.argv.slice(2);
if (!probe || more.length) throw Error('Usage: node realm/checks/event_effects.mjs PROBE|--reference-only');
const {inputs, outputs, coverage} = await corpus();
assert.equal(inputs.length, outputs.length);
for (const [name, count] of Object.entries(coverage)) assert.ok(count > 0, name);
const requests = encode(inputs), expected = encode(outputs);
const negativeControls = controls(inputs, outputs, expected), compared = probe !== '--reference-only';
// Freeze both streams before the independent probe runs.
assert.equal(hash(requests), '6df37de6f69658493005062ed5becad20ae33ed23d0022ceb3b8ceea764fad0a');
assert.equal(hash(expected), '3a0a270f5c261dc15f29eb49eda36885daf7cf29a01320e23e67a148e8a55e20');
if (compared) {
  const result = spawnSync(probe, [], {env:{}, input:requests, timeout:90_000, maxBuffer:expected.length+65_536});
  if (result.error) throw result.error;
  assert.equal(result.status, 0, 'Probe failed: '+(result.signal ?? result.status));
  assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
  compare(inputs, expected, result.stdout);
}
console.log(JSON.stringify({revision, compared, rows:inputs.length, ...coverage, negativeControls,
  source_sha256, input_sha256:hash(requests), output_sha256:hash(expected),
  observed:'Pinned event service, exploration, ambush and site choice, room setup and gathering route.',
  supplied:'Events, places, progress, random words and deposits.'}));
