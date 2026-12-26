// Node 24, offline. node realm/checks/focus_replay.mjs (PROBE | --reference-only)
// What a player can look for, what that does to every draw of a journey, the
// numbers on the screens before a journey, a harvest and a rest, the way to
// every zone, and the pages of both lists.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './event-reference.mjs';
import {compare, encode, hash} from './event_replay.mjs';
import * as focus from './focus-reference.mjs';
import {all, meeting, node, resources, roll, zones} from './land-reference.mjs';
import {discover, families} from './places-reference.mjs';

const {bits, creatures, native} = focus;
const track = family => family+1, seek = resource => resource+32;
const hour = 3_600_000, noon = 1_800_000_000_000;

// The word before the one that a draw needs, for both sides of each limit.
function edges(slot, cuts) {
  const back = w => { for (let i = 0; i < slot; i++) w = Math.imul(w-1013904223, 4276115653) >>> 0; return w; };
  return cuts.flatMap(cut => [-1, 0, 1].map(d => Math.ceil(cut*2**32)+d).filter(w => w >= 0 && w < 2**32).map(back));
}

async function corpus() {
  const f = await fixture();
  const inputs = [], outputs = [], coverage = {choices:0, unknownFamily:0, otherZone:0, dropped:0, paused:0,
    offers:0, strangers:0, shares:0, outlooks:0, harvests:0, dearer:0, richer:0, exhausted:0, rests:0, breaks:0,
    ways:0, maps:0, lists:0, ties:0, beyondEnd:0, sizes:0, rolls:0, fewerAmbushes:0, fewerSites:0, morePlaces:0,
    ambushes:0, otherAmbush:0, familyAbsent:0, sites:0, otherSite:0, places:0, otherPlace:0, underEvents:0};
  let word = 1;
  const choose = n => { word = (Math.imul(word, 1664525)+1013904223) >>> 0; return Math.floor(word/2**32*n); };
  const pick = list => list[choose(list.length)];
  const sample = (list, share) => list.filter(() => choose(100) < share);
  function ask(verb, fields, expected) {
    inputs.push([verb, ...fields].join('\t'));
    outputs.push(typeof expected === 'string' ? 'ERR\t'+expected : expected.join('\t'));
  }

  // Which families a player may track after which victories, and in which tier.
  const ordinary = creatures.flatMap((c, i) => c.permanent ? [i] : []);
  const beaten = id => ordinary.map(i => [i]).concat([[]], Array.from({length:12}, () => sample(ordinary, 20)),
    [ordinary, ordinary.filter(i => creatures[i].zone !== id)]);
  for (const id of f.wild) {
    const items = await focus.prospectable(id);
    for (const killed of beaten(id)) {
      ask('OFFER', [id, killed.length, ...killed], ['OK', ...(await focus.offered(id, killed)).flat(), ...items]);
      coverage.offers++;
    }
    // Expedition creatures are not in this port. Say what they would do.
    const guests = creatures.flatMap((c, i) => !c.permanent && c.zone === id ? [i] : []);
    coverage.strangers += (await focus.offered(id, guests)).filter(([family]) => !native[id].includes(family)).length;
    for (const tier of [1, 2, 3, 4]) {
      for (const killed of [ordinary, ...Array.from({length:4}, () => sample(ordinary, 30))]) {
        for (const family of families.keys()) {
          const choice = await focus.choice(id, tier, {family, killed});
          const expected = typeof choice === 'string' ? choice : [choice.tracked ? track(family) : 0, choice.tier];
          ask('CHOOSE', [track(family), id, tier, killed.length, ...killed], expected);
          coverage.choices++;
          coverage.unknownFamily += Number(choice === 'INVALID_TRACKING_FAMILY');
          coverage.dropped += Number(choice.tracked === null);
          coverage.paused += Number(!!choice.paused);
          assert.equal(!!choice.paused, typeof choice !== 'string' && choice.tier !== tier);
        }
      }
      for (const resource of resources.keys()) {
        const choice = await focus.choice(id, tier, {resource});
        ask('CHOOSE', [seek(resource), id, tier, 0], typeof choice === 'string' ? choice : [seek(resource), choice.tier]);
        coverage.choices++;
        coverage.otherZone += Number(choice === 'INVALID_PROSPECTING_RESOURCE');
      }
      ask('CHOOSE', [0, id, tier, 0], [0, (await focus.choice(id, tier, {})).tier]);
    }
  }

  for (const count of [1, 2, 3]) for (const required of [1, 5, 12, 20, 30]) for (let level = 1; level <= 60; level++) {
    ask('SHARE', [count, level, required], focus.shares(count, level, required));
    coverage.shares++;
  }

  // Every number of turns that a journey can have.
  for (let turns = 0; turns <= 2500; turns++) {
    ask('OUTLOOK', [turns, 0], focus.outlook(turns, null, null));
    ask('OUTLOOK', [turns, 1], focus.outlook(turns, 'x', null));
    ask('OUTLOOK', [turns, 32], focus.outlook(turns, null, 'x'));
    coverage.outlooks += 3;
  }

  const badges = f.templates.filter(t => t.effectType.startsWith('yield_')).map(({effectType, effectValue}) => ({effectType, effectValue}));
  for (let i = 0; i < 6000; i++) {
    const item = pick(resources), left = 1+choose(item.maxCapacity), level = pick([1, item.levelRequired])+choose(40);
    const turns = pick([0, 29, 30, 31, 60, choose(300), choose(9000)]), available = pick([0, 25, 100, 1000, 90000])+choose(10);
    const events = choose(3) ? sample(badges, 15) : [];
    const {factor, row} = focus.gather(turns, left, item.baseYield, level, item.levelRequired, available, events);
    ask('GATHER', [turns, left, item.baseYield, level, item.levelRequired, available, bits(factor)], row);
    coverage.harvests++;
    coverage.dearer += Number(row[0] > 30);
    coverage.richer += Number(row[4] > row[3]);
    coverage.exhausted += row[5];
  }

  for (let i = 0; i < 6000; i++) {
    const kind = choose(3), max = 1+choose(pick([60, 400, 3000])), current = choose(4) ? choose(max+1) : max;
    const turns = pick([1, 10, 1+choose(60), 1+choose(3000)]), {rate, row} = focus.rest(kind, max, current, choose(101), turns);
    ask('REST', [Number(kind > 0), max, current, bits(rate), turns], [bits(row[0]), bits(row[1]), row[2]]);
    coverage.rests++;
    if (max === current) continue;
    const available = pick([0, 7, 10, 95, 100000]), {start, presets} = focus.breaks(max-current, rate, available);
    ask('TURNS', [max-current, bits(rate), available], [start, ...presets]);
    coverage.breaks++;
  }

  // Every map that a player can have, as in the comparison of the journeys.
  const link = id => zones.flatMap((z, i) => focus.way(id, i, 2047)?.length === 1 ? [i] : []);
  const maps = new Set([3]);
  for (const map of maps) for (const [i, z] of zones.entries()) if (map & (1 << i)) {
    const near = link(i).map(n => 1 << n);
    if (z.zoneType === 'town') maps.add(near.reduce((a, b) => a | b, map));
    else for (const bit of near) maps.add(map | bit);
  }
  coverage.maps = maps.size;
  for (const from of zones.keys()) for (const to of zones.keys()) {
    const way = focus.way(from, to, 2047);
    for (const map of maps) if (map & (1 << from)) {
      assert.deepEqual(focus.way(from, to, map), map & (1 << to) ? way : from === to ? [] : null);
    }
    ask('WAY', [from, to], [way.length, ...way]);
    coverage.ways++;
  }

  // Finds that have not begun to decay, so that both sides know what is left.
  for (let i = 0; i < 300; i++) {
    const count = choose(pick([3, 12, 40, 64])), times = 1+choose(20), here = choose(11), page = 1+choose(9);
    const at = () => noon-choose(times)*1000, filter = list => choose(3) ? null : pick(list);
    if (i % 3) {
      const finds = Array.from({length:count}, () => {
        const zone = pick(f.wild);
        return {zone, family:pick(native[zone]), at:at(), mobs:Array.from({length:1+choose(9)}, () => pick(['alive', 'alive', 'defeated']))};
      });
      const query = {zone:filter([here, ...f.wild]), family:filter([...families.keys()]), sort:pick(['danger', 'recent']), page};
      const list = await focus.sites(finds, here, noon, query);
      const alive = x => x.mobs.filter(m => m === 'alive').length, names = (all, key) => [...new Set(all.map(key))].sort();
      const open = finds.map((x, id) => ({...x, id, alive:alive(x)})).filter(x => x.alive);
      const rows = open.filter(x => (query.zone ?? x.zone) === x.zone && (query.family ?? x.family) === x.family);
      assert.deepEqual([list.zones, list.families, list.total], [
        names(open.map(x => x.zone).concat(query.zone === here ? here : []), z => zones[z].name),
        names(open, x => families[x.family].name), rows.length]);
      for (const {id, cost} of list.rows) assert.equal(cost, 50*alive(finds[id]));
      ask('LIST', [Number(query.sort === 'danger'), page, rows.length, ...rows.flatMap(x => [x.alive, x.at, x.id])],
        [list.page, list.pages, ...list.rows.map(x => x.id)]);
    } else {
      const finds = Array.from({length:count}, () => {
        const resource = choose(resources.length), left = choose(resources[resource].maxCapacity+1);
        return {resource, left, at:at(), decayed:choose(3)};
      });
      const query = {zone:filter(f.wild), skill:pick(['mining', 'woodcutting', 'foraging']), page};
      const list = await focus.places(finds, noon, query), zone = x => focus.zone(resources[x.resource].zoneId);
      const rows = finds.map((x, id) => ({...x, id})).filter(x => x.left && resources[x.resource].skillRequired === query.skill
        && (query.zone ?? zone(x)) === zone(x));
      assert.deepEqual([list.zones, list.total], [[...new Set(rows.map(x => zones[zone(x)].name))].sort(), rows.length]);
      for (const {id, weathered} of list.rows) assert.equal(weathered, finds[id].decayed > 0);
      ask('LIST', [choose(2), page, rows.length, ...rows.flatMap(x => [0, x.at, x.id])], [list.page, list.pages, ...list.rows.map(x => x.id)]);
      // The filter by type never finds anything with the delivered names.
      const type = pick(resources).resourceType.toLowerCase().split(' ').at(-1);
      assert.equal((await focus.places(finds, noon, {...query, type})).total, 0);
    }
    coverage.lists++;
    coverage.beyondEnd += Number(Number(outputs.at(-1).split('\t')[0]) < page);
    coverage.ties += Number(times < count);
  }
  for (const most of new Set(resources.map(r => r.maxCapacity))) for (let left = 1; left <= most; left++) {
    ask('SIZE', [left, most], [['Tiny', 'Small', 'Medium', 'Large', 'Huge'].indexOf(focus.sizeName(left, most))]);
    coverage.sizes++;
  }

  // The draws. Events act first. The original takes a family without an ID for
  // none, so the families are named by those of the other reference.
  const kin = families.map(x => x.id), spawning = f.templates.flatMap((t, i) => t.effectType.startsWith('spawn_rate') ? [i] : []);
  const targets = zone => ({zone:[0], family:native[zone], resource:[]});
  const marks = (scope, zone) => spawning.filter(i => f.templates[i].scope === scope).flatMap(i => {
    const {targeting, fixedTarget} = f.templates[i];
    return targets(zone)[targeting].filter(id => !fixedTarget || f.names[targeting](id) === fixedTarget).map(id => [i, id]);
  });
  const lists = new Map(f.wild.map(zone => [zone, ['zone', 'world'].map(scope => marks(scope, zone))]));
  const events = zone => choose(2) ? [] : lists.get(zone).flatMap(list => choose(2) && list.length ? [pick(list)] : []);
  const flat = list => [list.length, ...list.flat()];
  const mobToFamilyMap = new Map(all.map((m, i) => [m.id, kin[creatures[i].family]]));
  // An event for one family reaches only the members that the zone's own list names.
  const houses = kin.map((mobFamilyId, i) => ({mobFamilyId,
    mobFamily:{members:all.flatMap((m, k) => creatures[k].family === i ? [{mobTemplate:{id:m.id}}] : [])}}));
  const under = (zone, list, family) => {
    const known = f.under(list);
    return {spawnMods:{global:known.general, byFamily:new Map(kin.map((id, i) => [id, known.own(i)]))},
      mobToFamilyMap, zoneFamilies:native[zone].map(i => houses[i]), trackingFamilyId:kin[family],
      computeZoneModifiers:(a, b, {mobFamilyId}) => known.enemy(kin.indexOf(mobFamilyId))};
  };
  const rateSeeds = zone => [...edges(1, [0.005, 0.005*0.75]), ...edges(2, [0.0015, 0.0015*0.75, 0.0015/3]),
    ...edges(3, [0.0005, 0.0005*3]), ...Array.from({length:20}, () => choose(2**32))].map(seed => [zone, seed]);
  const count = (tape, bit) => tape.slice(2).filter(mask => mask & bit).length;
  for (const [zone, seed] of f.wild.flatMap(rateSeeds)) {
    const list = events(zone), rate = f.under(list).rate(zone), full = zones[zone].turnsToExplore;
    const place = [zone, pick([0, full/4, full/2, full]), 2047, choose(2), 100+choose(400), seed];
    const plain = roll(...place, rate);
    for (const [code, aim] of [[track(pick(native[zone])), {family:'x'}], [seek(choose(25)), {resource:'x'}]]) {
      const tape = roll(...place, rate, aim);
      ask('ROLL', [code, ...place, ...flat(list)], tape);
      coverage.rolls++;
      coverage.underEvents += Number(rate !== 1);
      if (aim.family) coverage.fewerAmbushes += count(plain, 1)-count(tape, 1);
      else {
        coverage.fewerSites += count(plain, 2)-count(tape, 2);
        coverage.morePlaces += count(tape, 4)-count(plain, 4);
      }
    }
  }
  const own = (zone, family, tier) => all.some((m, i) => creatures[i].permanent && creatures[i].zone === zone
    && creatures[i].family === family && m.explorationTier === tier);
  for (const zone of f.wild) for (const family of native[zone]) for (const tier of [1, 2, 3, 4]) {
    if (!own(zone, family, tier)) continue;
    const full = zones[zone].turnsToExplore;
    for (let i = 0; i < 40; i++) {
      const list = events(zone), context = under(zone, list, family), seed = choose(2**32);
      const place = [zone, pick([0, 1, 2, 3, 4].filter(n => n >= tier-1))/4*full, tier, seed];
      const {row} = meeting(...place, context), other = meeting(...place, {...context, trackingFamilyId:null}).row;
      ask('AMBUSH', [track(family), ...place, ...flat(list)], row);
      coverage.ambushes++;
      coverage.otherAmbush += Number(row[0] !== other[0]);
      coverage.familyAbsent += Number(!own(zone, family, all[row[0]].explorationTier));
      coverage.underEvents += Number(list.length > 0);
    }
    for (let i = 0; i < 40; i++) {
      const list = events(zone), {spawnMods, trackingFamilyId} = under(zone, list, family), seed = choose(2**32);
      const site = await discover(zone, tier, seed, {spawnMods, trackingFamilyId});
      ask('SITE', [track(family), zone, tier, seed, ...flat(list)], [site.family, site.size, site.slots.length, site.seed, ...site.slots.flat()]);
      coverage.sites++;
      coverage.otherSite += Number((await discover(zone, tier, seed, {spawnMods})).family !== site.family);
    }
  }
  for (const [id, aim] of resources.entries()) {
    const zone = focus.zone(aim.zoneId), near = resources.filter(r => r.zoneId === aim.zoneId);
    for (const level of [1, aim.levelRequired, aim.levelRequired+1, aim.levelRequired+7, aim.levelRequired+10, 100]) {
      const [own, rest] = focus.shares(near.length, level, aim.levelRequired).map(x =>
        new Float64Array(BigUint64Array.of(BigInt(x)).buffer)[0]);
      let sum = 0;
      const cuts = near.map(r => sum += r === aim ? own : rest);
      for (const seed of [...edges(1, [0, ...cuts]), ...Array.from({length:12}, () => choose(2**32))]) {
        const row = await node(zone, seed, {resource:aim.id, level});
        ask('PLACE', [seek(id), level, zone, seed], row);
        coverage.places++;
        coverage.otherPlace += Number((await node(zone, seed))[0] !== row[0]);
      }
    }
  }
  return {inputs, outputs, coverage};
}

function controls(inputs, outputs, expected) {
  const labels = [];
  function change(name, verb, place, value) {
    const line = inputs.findIndex((row, i) => row.startsWith(verb+'\t') && !outputs[i].startsWith('ERR')
      && outputs[i].split('\t').length > place && inputs[i].split('\t')[1] !== '0');
    const fields = outputs[line].split('\t');
    assert.notEqual(fields[place], String(value(Number(fields[place]))), name);
    const changed = encode(outputs.with(line, fields.with(place, value(Number(fields[place]))).join('\t')));
    assert.throws(() => compare(inputs, expected, changed), new RegExp('Probe mismatch at line '+(line+1)+' '));
    labels.push(name);
  }
  change('otherTier', 'CHOOSE', 1, n => n+1);
  change('otherOrder', 'OFFER', 1, n => n+1);
  change('otherExpectation', 'OUTLOOK', 1, n => n+1);
  change('otherYield', 'GATHER', 4, n => n+1);
  change('otherStart', 'TURNS', 0, n => n+10);
  change('otherWay', 'WAY', 1, n => n+1);
  change('otherFirst', 'LIST', 2, n => n+1);
  change('otherTurn', 'ROLL', 2, n => n ^ 1);
  change('otherCreature', 'AMBUSH', 0, n => n+1);
  change('otherFamily', 'SITE', 0, n => n+1);
  change('otherPlace', 'PLACE', 0, n => n+1);
  assert.throws(() => compare(inputs, expected, encode(outputs.slice(0, -1))), /Probe mismatch/);
  return [...labels, 'omittedLine'];
}

const [probe, ...more] = process.argv.slice(2);
if (!probe || more.length) throw Error('Usage: node realm/checks/focus_replay.mjs PROBE|--reference-only');
const {inputs, outputs, coverage} = await corpus();
assert.equal(inputs.length, outputs.length);
for (const [name, count] of Object.entries(coverage)) assert.ok(count > 0, name);
const requests = encode(inputs), expected = encode(outputs);
// What the original answers is fixed before the probe is asked.
assert.equal(hash(requests), 'f9c109935239e4b51190202186553976b680421a085b3befb669ef9a0d00d8c2', 'inputs');
assert.equal(hash(expected), 'a95c9cfb219e054d6a8bdfbbbfd84368fbee56f9f9198ee7dabccd331988f16a', 'answers of the original');
const negativeControls = controls(inputs, outputs, expected), compared = probe !== '--reference-only';
if (compared) {
  const result = spawnSync(probe, [], {env:{}, input:requests, timeout:90_000, maxBuffer:expected.length+65_536});
  if (result.error) throw result.error;
  assert.equal(result.status, 0, 'Probe failed: '+(result.signal ?? result.status));
  assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
  compare(inputs, expected, result.stdout);
}
console.log(JSON.stringify({revision, compared, rows:inputs.length, ...coverage, negativeControls,
  source_sha256:focus.source_sha256, input_sha256:hash(requests), output_sha256:hash(expected),
  observed:'Pinned services for tracking and prospecting, start of a journey, outcomes, three screens, both rest routes, search for a way, both list routes.',
  supplied:'Victories, levels, turns, events, finds, times, map and random words.'}));
