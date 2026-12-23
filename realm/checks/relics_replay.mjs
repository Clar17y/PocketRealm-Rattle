// Node 24. Build the original-service transcript before running the probe.
// Usage: node realm/checks/relics_replay.mjs [PROBE | --reference-only] [--game PATH] [--smoke]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './relics-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, smoke:{type:'boolean'}, 'reference-only':{type:'boolean'},
}});
assert.ok(positionals.length <= 1 && !(positionals.length && values['reference-only']));
const probe = positionals[0] ?? 'bazel-bin/realm/relics/probe/probe';
const f = await fixture(values.game);
const input = [], expected = [];
function record(row, answer) {
  assert.ok(row.every(x => x === (x >>> 0)));
  assert.ok(answer.every(x => typeof x === 'string' || x === (x >>> 0)));
  input.push(row.join(' '));
  expected.push(['OK', ...answer].join('\t'));
}

const icon = t => t.name.toLowerCase().replaceAll("'", '').replaceAll(' ', '_');
for (const [id,key] of f.gems.entries()) {
  const t = f.byId.get(key), r = f.cuts.find(r => r.resultTemplateId === key);
  record([3,id], [id,key,t.name,icon(t),r.materials[0].templateId]);
}
for (const [i,key] of f.gear.entries()) {
  const t = f.byId.get(key), r = f.bound.find(r => r.resultTemplateId === key);
  const {attack=0,armor=0,health=0,dodge=0,magicDefence=0,rangedPower=0,magicPower=0,
    accuracy=0,luck=0,critChance=0,critDamage=0} = t.baseStats;
  record([4,i+1], [i+1,key,t.name,icon(t),t.slot,t.requiredSkill ?? '',t.weightClass ?? '',
    f.families.indexOf(r.mobFamilyId), t.requiredLevel,t.maxDurability,t.sellPrice,t.tier,
    attack,armor,health,dodge,magicDefence,rangedPower,magicPower,accuracy,luck,
    Math.round(critChance*100),Math.round(critDamage*100)]);
}
for (const id of f.families.keys()) {
  const recipes = f.familyRecipes(id);
  for (const [ordinal,r] of recipes.entries()) record([5,id,ordinal], [f.gear.indexOf(r.resultTemplateId)+1]);
  record([5,id,recipes.length], [0]);
}

// Place the LCG on both sides of thresholds. The service decides which
// branches actually run, including the count-dependent soulbound test.
const previous = x => Math.imul(x - 1013904223, 4276115653) >>> 0;
function edges(draw, cuts) {
  const seeds = [];
  for (const cut of cuts) {
    const first = Math.ceil(cut * 2**32);
    for (let word = first-1; word <= first+1; word++) {
      if (word !== (word >>> 0)) continue;
      let seed = word;
      for (let i = 0; i < draw; i++) seed = previous(seed);
      seeds.push(seed);
    }
  }
  return seeds;
}
const seeds = new Set([0,1,11,22,34,0xffffffff]);
if (!values.smoke) {
  for (let i = 1; i <= 256; i++) seeds.add(Math.imul(i,0x9e3779b1) >>> 0);
  for (const draw of [1,2]) for (const seed of edges(draw,[0,1/3,1/2,2/3,1])) seeds.add(seed);
  for (let draw = 4; draw <= 7; draw++) {
    for (const seed of [...edges(draw,[0,0.15,1]), ...edges(draw+1,[0.25,1/3,0.5,2/3,0.75]),
      ...edges(draw+2,[50/101,80/101,95/101,100/101])]) seeds.add(seed);
  }
}

let caches = 0, picks = 0, fallbacks = 0, emptyHits = 0, merges = 0, gearOverflow = 0;
const normal = new Set(), fallbackGear = new Set(), gems = new Set(), ranks = new Set();
const zones = values.smoke ? [1,4,10] : f.zones.map((_,z) => z).filter(z => f.zoneSites(z).length);
for (const z of zones) {
  const sites = f.zoneSites(z);
  const [a,b,c] = sites.map(s => s.discoveryWeight), weight = a+b+c;
  const picksSeen = new Set();
  for (const seed of edges(1,[0,a/weight,(a+b)/weight,1])) {
    const pair = f.family(z,seed);
    record([1,z,seed], pair);
    picksSeen.add(pair[0]);
    assert.equal(previous(pair[1]), seed);
    picks++;
  }
  assert.equal(picksSeen.size, sites.length);
  for (const site of sites) for (const champion of [0,1]) {
    const family = f.families.indexOf(site.mobFamilyId);
    const pool = f.familyRecipes(family);
    const args = [z,family,champion];
    for (const seed of seeds) {
      const base = await f.open(...args,seed);
      if (seed === 11) assert.deepEqual(await f.open(...args,seed), base);
      assert.ok(!base.fallback && !base.pending.length);
      if (base.queried && !pool.length) emptyHits++;
      assert.equal(!!base.code, base.queried && !!pool.length);
      if (base.code) {
        normal.add(base.code);
        ranks.add(base.rarity);
      }
      for (const id of base.credited) gems.add(id);
      const bags = [[4,0],[0,0]];
      if (seed < 100 || seed === 0xffffffff) {
        bags.push([1,0], [2,0], [0,1 << base.credited.at(-1)], [1,1 << base.credited[0]]);
      }
      for (const [slots,existing] of bags) {
        const result = slots === 4 ? base : await f.open(...args,seed,slots,existing);
        const {credited,pending,code,rarity,seed:end,slotsConsumed,stored,fallback} = result;
        assert.equal(fallback, !credited.length && !base.code);
        if (fallback) {
          assert.ok(code && !stored);
          assert.equal(previous(previous(end)), base.seed);
          fallbackGear.add(code);
          fallbacks++;
        } else {
          assert.deepEqual([code,rarity,end], [base.code,base.rarity,base.seed]);
        }
        if (slots === 0 && credited.length) merges++;
        if (code && !stored && !fallback) gearOverflow++;
        record([2,...args,seed,slots,existing], [base.code,base.rarity,base.seed,Number(fallback),
          code,rarity,end,slotsConsumed,Number(stored),base.credited.length,...base.credited,
          credited.length,...credited,...pending]);
        caches++;
      }
    }
  }
}
assert.ok(emptyHits && fallbacks && merges && gearOverflow);
if (!values.smoke) {
  assert.deepEqual([zones.length,gems.size,normal.size,fallbackGear.size,ranks.size], [9,15,36,36,5]);
}

const requests = input.join('\n') + '\n', responses = expected.join('\n') + '\n';
if (!values['reference-only']) {
  const actual = execFileSync(probe, [], {env:{}, input:requests, encoding:'utf8',
    timeout:90000, maxBuffer:16*1024**2}).split('\n');
  for (const [i,line] of expected.entries()) {
    assert.equal(actual[i], line, 'Mismatch at row ' + (i+1) + ' [' + input[i] + ']');
  }
  assert.equal(actual.length, input.length + 1);
  assert.equal(actual.at(-1), '');
}
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({revision, smoke:!!values.smoke, compared:!values['reference-only'],
  rows:input.length, zones:zones.length, picks, caches, emptyHits, merges, gearOverflow, fallbacks,
  gems:gems.size, gear:normal.size, fallbackGear:fallbackGear.size, rarities:ranks.size,
  input_sha256:hash(requests), output_sha256:hash(responses)}));
