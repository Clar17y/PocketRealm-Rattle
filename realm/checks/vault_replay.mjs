// Node 24. Usage: node realm/checks/vault_replay.mjs [PROBE | --reference-only] [--game PATH] [--smoke]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {allKnown,bit,fixture} from './vault-reference.mjs';

const {values,positionals} = parseArgs({allowPositionals:true,options:{
  game:{type:'string'},smoke:{type:'boolean'},'reference-only':{type:'boolean'},
}});
assert.ok(positionals.length <= 1 && !(positionals.length && values['reference-only']));
const probe = positionals[0] ?? 'bazel-bin/realm/vault/probe/probe';
const f = await fixture(values.game);
const input = [], expected = [];
const recipes = new Set(), gear = new Set(), items = new Set();
let rejected = 0, merges = 0, gearOverflow = 0, phaseRepeats = 0, cutoffs = 0, paired = 0;
const random = Math.random, now = Date.now;
function reject(args, code) {
  input.push([...args,88,0].join(' '));
  expected.push('ERR\t' + code);
  rejected++;
}

async function record(args, limited = false) {
  const base = await f.open(...args);
  if (base.recipe) recipes.add(base.recipe);
  if (base.gear) gear.add(base.gear);
  for (const [id] of base.writes) items.add(id);
  const bags = [[88,-1]];
  if (limited) bags.push([0,-1],[1,-1],[0,base.writes[0][0]],[1,base.writes.at(-1)[0]]);
  for (const [slots,existing] of bags) {
    const actual = slots === 88 ? base : await f.open(...args,slots,existing);
    const {seed,rolls,recipe,gear:piece,used,stored,writes,pending} = actual;
    assert.deepEqual([seed,rolls,recipe,piece], [base.seed,base.rolls,base.recipe,base.gear]);
    if (!slots && writes.length) merges++;
    if (piece && !stored) gearOverflow++;
    if (new Set(pending.map(p => p[0])).size < pending.length) phaseRepeats++;
    input.push([...args,slots,existing+1].join(' '));
    expected.push(['OK',seed,rolls,recipe,piece,...base.ends,base.writes.length,...base.writes.flat(),
      used,Number(stored),writes.length,...writes.flat(),...pending.flat()].join('\t'));
  }
  return base;
}

const previous = x => Math.imul(x - 1013904223,4276115653) >>> 0;
function rewind(word, draws) {
  for (let i = 0; i < draws; i++) word = previous(word);
  return word;
}
const max = 0xffffffff;
const seeds = new Set([0,max,42,1500]);
if (!values.smoke) {
  for (let i = 1; i <= 32; i++) seeds.add(Math.imul(i,0x9e3779b1) >>> 0);
  // Base roll, Vermin signature tie, ordinary weights and quantity boundaries.
  for (const [draw,cuts] of [[1,[0,1/5,1/4,1/3,2/5,1/2,3/5,2/3,3/4,4/5,1]],
    [2,[0,7/13,1]],[3,[0,1/3,1/2,2/3,1]],[4,[7/18,13/18,3/5]]]) {
    for (const cut of cuts) {
      const first = Math.ceil(cut * 2**32);
      for (const word of [first-1,first]) if (word >= 0 && word <= max) seeds.add(rewind(word,draw));
    }
  }
}

let layouts = 0;
for (const [zone,family,min,maxSize] of f.links) {
  for (let rooms = 1; rooms <= 4; rooms++) {
    const size = Math.min(2,rooms-1);
    if (size < min || size > maxSize) {
      reject([zone,family,rooms,0,0,0,0n,0],'INVALID_ROOMS');
      continue;
    }
    layouts++;
    const limit = rooms === 1 ? 4 : 5*rooms;
    const mini = Number(rooms >= 3);
    for (let automatic = 0; automatic <= rooms; automatic++) {
      const args = [zone,family,rooms,automatic];
      await record([...args,limit-mini,mini,allKnown,1500], automatic === rooms);
      if (!values.smoke) {
        for (let m = 0; m <= mini; m++) for (let elite = 0; elite <= limit-m; elite++) {
          await record([...args,elite,m,bit(36),max]);
        }
      }
      for (const seed of seeds) await record([...args,0,0,0n,seed]);
    }
    reject([zone,family,rooms,rooms+1,0,0,0n,0],'INVALID_AUTOMATIC');
    reject([zone,family,rooms,rooms,limit+1,0,0n,0],'INVALID_ROLES');
    reject([zone,family,rooms,rooms,0,mini+1,0n,0],'INVALID_ROLES');
    if (mini) reject([zone,family,rooms,rooms,limit,1,0n,0],'INVALID_ROLES');
  }

  // Every link admits two rooms. These seeds exercise every ordinal in
  // pools of sizes one through four, with both chances passing at 184.
  const codes = f.pool(family).map(r => r.code);
  const args = [zone,family,2,2,1,0];
  const masks = new Set([0n,allKnown,bit(36),...codes.map(id => allKnown ^ bit(id))]);
  if (!values.smoke) {
    for (let i = 0; i < 2**codes.length; i++) {
      masks.add(codes.reduce((mask,id,j) => i & (1 << j) ? mask | bit(id) : mask,0n));
    }
  }
  for (const seed of [0,18,22,39,57,79,184,309,375,770,835]) {
    for (const known of masks) await record([...args,known,seed], seed === 184 && known === allKnown);
  }
  const fresh = await f.open(...args,0n,184);
  const learned = await f.open(...args,allKnown,184);
  assert.deepEqual(fresh.writes,learned.writes);
  if (codes.length) {
    assert.ok(fresh.recipe && learned.gear);
    assert.equal(rewind(learned.seed,3),fresh.seed);
    paired++;
  } else {
    assert.deepEqual(fresh,learned);
    assert.equal(fresh.recipe + fresh.gear,0);
  }
}

// Place the final passing and first failing word at each actual chance
// check. The first word also determines the number of intermediate draws.
// Retain a witness only if its observed write count confirms the position.
async function threshold(rooms,automatic,equipment) {
  const base = equipment ? f.engine.getChestAdvancedItemChanceForRoomCount(rooms)
    : f.engine.getChestRecipeChanceForRoomCount(rooms);
  const rate = base * (1 + automatic/rooms * (f.constants.AUTO_RESOLVE_RECIPE_MULTIPLIER-1));
  const first = Math.ceil(rate * 2**32);
  for (const word of [first-1,first]) {
    let found = false;
    const [zone,family] = rooms === 1 ? [1,0] : [2,3];
    const limit = rooms === 1 ? 4 : 5*rooms;
    for (let count = 1; count <= 75 && !found; count++) {
      const seed = rewind(word,2*count + (equipment ? 3 : 2));
      for (let elites = 0; elites <= Math.min(limit,count-1); elites++) {
        const args = [zone,family,rooms,automatic,elites,0,equipment ? allKnown : 0n,seed];
        const result = await f.open(...args);
        if (result.writes.length !== count) continue;
        assert.equal(!!(equipment ? result.gear : result.recipe),word < first);
        await record(args);
        found = true;
        cutoffs++;
        break;
      }
    }
    assert.ok(found,'missing cutoff ' + [rooms,automatic,equipment,word]);
  }
}
for (let rooms = 1; rooms <= 4; rooms++) for (let auto = 0; auto <= rooms; auto++) {
  await threshold(rooms,auto,false);
  await threshold(rooms,auto,true);
}
for (const zone of [0,7,11,max]) reject([zone,0,1,0,0,0,0n,0],'INVALID_ZONE');
for (const family of [3,19,max]) reject([1,family,1,0,0,0,0n,0],'INVALID_FAMILY');
for (const rooms of [0,5,max]) reject([1,0,rooms,0,0,0,0n,0],'INVALID_ROOMS');
for (const mask of [allKnown+1n,(1n<<64n)-1n]) reject([1,0,1,0,0,0,mask,0],'INVALID_KNOWN');
assert.deepEqual([recipes.size,gear.size,cutoffs],[36,36,56]);
assert.ok(merges && gearOverflow && phaseRepeats && paired);
assert.equal(Math.random,random);
assert.equal(Date.now,now);

const requests = input.join('\n') + '\n', responses = expected.join('\n') + '\n';
if (!values['reference-only']) {
  const actual = execFileSync(probe, [], {env:{},input:requests,encoding:'utf8',
    timeout:90000,maxBuffer:64*1024**2}).split('\n');
  for (const [i,line] of expected.entries()) {
    assert.equal(actual[i],line,'Mismatch at row ' + (i+1) + ' [' + input[i] + ']');
  }
  assert.equal(actual.length,input.length+1);
  assert.equal(actual.at(-1),'');
}
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({revision,smoke:!!values.smoke,compared:!values['reference-only'],
  rows:input.length,links:f.links.length,layouts,rejected,recipes:recipes.size,gear:gear.size,
  items:items.size,cutoffs,paired,merges,gearOverflow,phaseRepeats,
  input_sha256:hash(requests),output_sha256:hash(responses)}));
