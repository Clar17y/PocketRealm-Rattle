// Shared by the extended duels and formation replays. Seed IDs before combat
// modules capture them. The outfit fixture calls the pinned equipment service.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './outfit-reference.mjs';

export async function replay(probeName, styles = false) {
  // The legacy duel engine and prefix loaders always resolve ../../game/.
  const {values, positionals} = parseArgs({allowPositionals:true, options:{
    ...(probeName === 'formation' && {game:{type:'string'}}),
    smoke:{type:'boolean'}, 'reference-only':{type:'boolean'},
  }});
  const compared = !values['reference-only'], smoke = !!values.smoke;
  assert.ok(positionals.length <= Number(compared));
  const probe = positionals[0] ?? 'bazel-bin/realm/' + probeName + '/probe/probe';
  const {templates, slots, statNames, equip, stats, skills} = await fixture(values.game);
  const slot = id => slots.indexOf(templates[id-1].slot);
  const wearable = [], excluded = [];
  // Legacy cases keep ranged and magic at one. Only Kessa's three
  // alternatives extend the set of cache/chest templates.
  const cap = styles ? 100 : 1;
  const ids = Array.from({length:36}, (_,i) => i+1);
  if (styles) ids.push(41,42,43);
  for (const id of ids) {
    const status = await equip(id, slot(id)+1, 100,100,cap,cap,1,1);
    if (status === 'OK') wearable.push(id);
    else {
      assert.equal(status, 'INSUFFICIENT_LEVEL');
      excluded.push(id);
    }
  }
  // Spirit Staff (35) also requires Magic 16.
  assert.deepEqual(excluded, styles ? [] : [10,11,21,22,30,31,32,35]);

  async function kit(ids, broken = []) {
    const worn = Array(slots.length).fill(0);
    for (const id of ids) {
      assert.ok(wearable.includes(id));
      worn[slot(id)] = id; // A swap removes the old piece even if the new one breaks.
    }
    const pieces = [], extra = Array(slots.length).fill(0);
    let mask = 0;
    const main = worn[0];
    const weapon = !styles && broken.includes(main) ? undefined : templates[main-1];
    for (const [index,id] of worn.entries()) {
      if (!id) continue;
      const working = !broken.includes(id);
      pieces.push([id,1,Number(working),...statNames.map(() => 0)]);
      if (!working) continue;
      if (id <= 4) mask |= 1 << (id-1);
      else extra[index] = id;
    }
    const {totals} = await stats(0,0,pieces);
    const equipment = {...totals, weaponRequiredSkill:weapon?.requiredSkill ?? null};
    return {mask, extra, equipment, minimum:weapon?.requiredLevel ?? 1, ...(styles && {main})};
  }

  const requests = [], answers = [], kinds = new Set(), masks = new Set();
  const original = Math.random;
  if (styles) return {smoke, kit, templates, skills, equip, wearable, record, finish, game:values.game};

  const base = [1,2,3,4,14,28,34,18,5,26];
  const mixed = await kit(base);
  const swap = await kit([...base,7]);
  const broken = await kit([...base,7], [7]);
  assert.deepEqual(broken, await kit(base.slice(1)));
  assert.deepEqual([mixed.mask,swap.mask,broken.mask], [15,14,14]);
  assert.deepEqual([swap.extra[6],broken.extra[6]], [7,0]);
  const critical = await kit([33,14,28,34,8,16,17,18,5,26]);
  const ward = await kit([3,7,13,24,27,36]);
  const keen = await kit([29,24,28,36,3,7,15,23,5,19]);
  const healthy = await kit([24,28,36,3,7,15,9]);
  // Main hand, ring, neck. Reversing this sum gives a different double.
  assert.deepEqual([critical.equipment.accuracy,critical.equipment.critChance,
    critical.equipment.critDamage,ward.equipment.magicDefence,keen.equipment.critChance,
    healthy.equipment.health], [4,0.04,0.25,26,0.060000000000000005,32]);
  const kits = [mixed,swap,broken,critical,ward,keen,await kit([1,6,8,9,15,20]),
    await kit([2,12,16,19,34]),await kit([33,7,8,17,23,25,26])];
  const singles = [];
  for (const id of wearable.slice(4)) singles.push(await kit([id]));

  function record(row, answer, gear, seed, levels) {
    const {mask, extra} = gear;
    assert.equal(row.length, probeName === 'duels' ? 16 : 13+3*row[12]);
    for (let i=0; i<answer[2]; i++) seed = (Math.imul(seed,1664525) + 1013904223) >>> 0;
    assert.equal(seed, answer[3]);
    for (let i = 0; i < 4; i++) if (mask & (1 << i)) kinds.add(i+1);
    for (const id of extra) if (id) kinds.add(id);
    masks.add(mask);
    const suffix = styles ? [levels.ranged, levels.magic, gear.main] : [];
    requests.push([...row, ...extra, ...suffix].join(' '));
    answers.push(['OK', ...answer].join('\t'));
  }
  function finish(counts) {
    assert.equal(Math.random, original);
    assert.deepEqual(kinds, new Set(wearable));
    for (const [name,n] of Object.entries(counts)) assert.ok(n > 0, 'Missing ' + name);
    const input = requests.join('\n') + '\n', output = answers.join('\n') + '\n';
    if (compared) {
      const lines = execFileSync(probe, [], {input, env:{}, encoding:'utf8',
        timeout:120000, maxBuffer:64*1024**2}).split('\n');
      assert.equal(lines.pop(), '', 'missing final LF');
      assert.equal(lines.length, answers.length);
      for (const [i,answer] of answers.entries()) {
        assert.equal(lines[i], answer, 'row ' + (i+1) + ' [' + requests[i] + ']');
      }
    }
    const hash = s => createHash('sha256').update(s).digest('hex');
    console.log(JSON.stringify({revision, compared, smoke, rows:requests.length, kinds:kinds.size,
      masks:masks.size, counts, input_sha256:hash(input), output_sha256:hash(output)}));
  }
  return {smoke, mixed, swap, broken, critical, ward, healthy, kits, singles, record, finish};
}
