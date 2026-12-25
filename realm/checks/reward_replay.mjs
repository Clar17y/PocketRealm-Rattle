// Node 24. Decimal TSV with a final LF on both streams.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {compare} from './produce_replay.mjs';
import {badge_sha256, fixture, stats_sha256} from './reward-reference.mjs';

const maxWord = 0xffffffff;
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const stream = (rows,key) => Buffer.from(rows.map(row => row[key]).join('\n') + '\n');

async function awards(f, record) {
  const {catalogue, metrics, check, reward} = f.claims;
  const grants = [];
  let earned = 0;
  for (const [id,def] of catalogue.entries()) {
    const [grant] = reward(def);
    // Include locked and duplicate non-point claims to test error priority.
    for (const state of [0,1,2]) {
      const reply = await f.basis(id,state,f.base);
      record(['BASIS',id,state,f.base], reply, reply[1] === 'NO_POINTS');
      if (state !== 1) assert.deepEqual(reply, ['ERR',state ? 'ALREADY_CLAIMED' : 'NOT_UNLOCKED']);
      else assert.deepEqual(reply, grant ? ['OK',grant,f.base + grant] : ['ERR','NO_POINTS']);
    }
    if (!grant) continue;
    // Independent aggregate fixtures verify which supplied rows unlock.
    const metric = metrics[id];
    assert.ok(!(await check(metric,def.threshold - 1,false)).includes(id));
    assert.ok((await check(metric,def.threshold,false)).includes(id));
    const credited = await f.basis(id,1,earned);
    record(['BASIS',id,1,earned], credited);
    assert.deepEqual(credited, ['OK',grant,earned + grant]);
    earned = credited[2];
    grants.push(credited[1]);
  }
  for (const id of [catalogue.length,maxWord]) {
    for (const state of [0,1,2]) {
      const reply = await f.basis(id,state,0);
      assert.deepEqual(reply, ['ERR','NOT_FOUND']);
      record(['BASIS',id,state,0], reply);
    }
  }
  assert.deepEqual([grants.length,earned], [32,56]);
  return {grants,earned};
}

async function allocations(f, record, grants, earned) {
  const zero = Array(6).fill(0), starter = zero.with(0,f.start);
  const profiles = [starter];
  const reject = (code,...args) => record(['ALLOC',...args], ['ERR',code], true);
  async function spend(named, credit, stats, balance, attr, qty) {
    assert.ok((named || stats[0] >= f.start) && credit <= earned);
    const reply = await f.allocate(stats,balance,attr,qty,credit);
    record(['ALLOC',named,credit,...stats,balance,attr,qty], reply);
    if (!qty || qty > balance) {
      assert.deepEqual(reply, ['ERR',qty ? 'INSUFFICIENT_ATTRIBUTE_POINTS' : 'INVALID_POINTS']);
      return;
    }
    assert.equal(reply[0], 'OK');
    return [reply.slice(1,7), reply[7]];
  }

  // At level one a confirmed point only funds one extra purchase.
  await spend(1,0,zero,f.start,2,f.start);
  await spend(0,0,starter,0,2,1);
  await spend(0,1,starter,1,2,2);
  const [raised,left] = await spend(0,1,starter,1,2,1);
  await spend(0,1,raised,left,2,1);

  // Spend every original grant in succession on a fully allocated veteran.
  // The same request with the previous entitlement must be refused.
  let stats = zero.with(0,f.base), credit = 0;
  for (const [i,grant] of grants.entries()) {
    const attr = (i+1) % 6;
    reject('INVALID_STATE',0,credit,...stats,grant,attr,grant);
    credit += grant;
    [stats] = await spend(0,credit,stats,grant,attr,grant);
  }
  profiles.push(stats);
  for (const named of [0,1]) {
    const start = named ? zero : starter;
    for (const points of [0,1,earned-1,earned]) {
      const balance = f.base + points - (named ? 0 : f.start);
      for (let attr = 0; attr < 6; attr++) {
        await spend(named,points,start,balance,attr,0);
        await spend(named,points,start,balance,attr,balance+1);
        const [full,left] = await spend(named,points,start,balance,attr,balance);
        await spend(named,points,full,left,attr,1);
        reject('INVALID_STATE',named,points,...full,1,attr,1);
        if (named || attr !== 0) profiles.push(full);
      }
    }
  }
  let balance = f.base + earned;
  stats = zero;
  for (const [attr,qty] of [7,74,9,3,8,59].entries()) {
    await spend(1,earned,stats,balance,attr,maxWord);
    [stats,balance] = await spend(1,earned,stats,balance,attr,qty);
    profiles.push(stats);
  }
  assert.equal(balance,0);
  // Local guards outside the typed service, including overlapping faults.
  reject('INVALID_STATE',0,earned,4,1,0,0,0,0,1,0,1);
  reject('INVALID_STATE',1,earned,...zero,161,1,1);
  reject('INVALID_STATE',1,earned,161,0,0,0,0,0,0,0,1);
  for (const invalid of [earned+1,maxWord]) {
    reject('INVALID_STATE',0,invalid,...starter,1,1,1);
    reject('INVALID_ATTRIBUTE',1,earned,...zero,160,invalid,1);
  }
  reject('INVALID_STATE',1,earned,...starter,maxWord,1,1);
  reject('INVALID_STATE',1,earned,...Array(6).fill(maxWord),7,5,1);
  reject('INVALID_ATTRIBUTE',0,0,...starter,1,6,1);
  reject('INVALID_ATTRIBUTE',0,maxWord,...zero,0,6,1);
  reject('INVALID_POINTS',0,maxWord,...zero,0,6,0);
  return profiles;
}

// The most health that equipment can add, with everything Vex sells.
const most = 137;

function health(f, record, limit) {
  function test(...args) {
    record(['LIFE',...args], f.life(...args));
  }
  for (let vitality = 0; vitality <= limit; vitality++) {
    const tick = Math.ceil(1000 / f.regen(vitality));
    const geared = f.maximum(vitality,most);
    for (const elapsed of [tick-1,tick,tick+1]) test(vitality,0,1,elapsed,0);
    // Lose the full bonus while at the old cap, both in and out of recovery.
    for (const recovering of [0,1]) {
      test(vitality,0,geared,0,recovering);
      test(vitality,most,0,31536000999,recovering);
    }
  }
  for (let bonus = 0; bonus <= most; bonus++) {
    test(limit,bonus,f.maximum(limit,bonus)-1,1000,0);
  }
  for (const recovering of [0,1]) test(limit,most,37,60001,recovering);
  assert.deepEqual([f.maximum(limit,0),f.maximum(limit,most)], [900,1037]);
}

async function luckCases(f, record, limit) {
  const original = Math.random;
  let pairs = 0;
  for (let luck = 0; luck <= limit; luck++) {
    async function test(word, rank) {
      const actual = await f.rarity(luck,word);
      assert.equal(actual,rank);
      record(['LUCK',luck,word], ['OK',actual]);
    }
    await test(0,1);
    await test(maxWord,5);
    // Locate each transition by querying the service, including its rounding.
    for (let rank = 1; rank < 5; rank++) {
      let low = 0, high = maxWord;
      while (low+1 < high) {
        const mid = Math.floor((low+high)/2);
        if (await f.rarity(luck,mid) <= rank) low = mid;
        else high = mid;
      }
      await test(low,rank);
      await test(high,rank+1);
      pairs++;
    }
  }
  assert.equal(Math.random,original);
  for (const luck of [limit+1,maxWord]) {
    for (const word of [0,maxWord]) record(['LUCK',luck,word], ['OK',0], true);
  }
  return pairs;
}

export async function corpus(game) {
  const f = await fixture(game), rows = [], verbs = {}, errors = {}, local = {};
  function record(input, reply, guard = false) {
    const [verb,...args] = input;
    assert.ok(args.every(n => Number.isSafeInteger(n) && n >= 0));
    assert.equal(args.length, {BASIS:3, ALLOC:11, LIFE:5, LUCK:2, HERO:9}[verb]);
    if (reply[0] === 'ERR') {
      assert.equal(reply.length,2);
      assert.match(reply[1],/^[A-Z_]+$/);
      errors[reply[1]] = (errors[reply[1]] ?? 0) + 1;
    } else {
      assert.equal(reply[0],'OK');
      assert.equal(reply.length-1, {BASIS:2, ALLOC:7, LIFE:5, LUCK:1, HERO:16}[verb]);
      assert.ok(reply.slice(1).every(n => typeof n === 'bigint' ? n >= 0n : Number.isSafeInteger(n) && n >= 0));
    }
    verbs[verb] = (verbs[verb] ?? 0) + 1;
    if (guard) local[verb] = (local[verb] ?? 0) + 1;
    rows.push({input:input.join('\t'), expected:reply.join('\t')});
  }
  const {grants,earned} = await awards(f,record);
  const limit = f.base + earned;
  const profiles = await allocations(f,record,grants,earned);
  health(f,record,limit);
  const boundaryPairs = await luckCases(f,record,limit);
  for (const stats of profiles) {
    assert.ok(stats.reduce((sum,n) => sum+n) <= limit);
    for (let mask = 0; mask < 16; mask++) {
      const cap = f.capFor(stats,mask);
      for (const level of [f.minimumLevel(mask),99,100]) {
        for (const current of [1,cap]) {
          record(['HERO',...stats,current,level,mask], f.combat(stats,current,level,mask));
        }
      }
    }
  }
  assert.equal(new Set(rows.map(r => r.input)).size,rows.length);
  return {rows,verbs,errors,local,pointDefinitions:grants.length,earned,limit,boundaryPairs,profiles:profiles.length};
}

function controls(rows, expected) {
  compare(rows,expected);
  const digest = createHash('sha256');
  let count = 0;
  function reject(bytes) {
    assert.throws(() => compare(rows,bytes), /Probe mismatch/);
    digest.update(bytes);
    count++;
  }
  reject(expected.subarray(0,-1));
  reject(Buffer.concat([expected,Buffer.from('\n')]));
  // Flip one bit in every numeric column, including the low passive bit.
  // Corrupt each distinct error independently of the numeric controls.
  const seen = new Set();
  for (const [i,row] of rows.entries()) {
    const key = row.expected.startsWith('ERR') ? row.expected : row.input.split('\t')[0];
    if (seen.has(key)) continue;
    seen.add(key);
    const fields = row.expected.split('\t');
    for (let j = 1; j < fields.length; j++) {
      const bad = fields[0] === 'ERR' ? 'WRONG_ERROR' : String(BigInt(fields[j]) ^ 1n);
      const changed = {expected:fields.with(j,bad).join('\t')};
      reject(stream(rows.with(i,changed),'expected'));
    }
  }
  return {negativeControls:count,wrong_sha256:digest.digest('hex')};
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,
    options:{game:{type:'string'}, 'reference-only':{type:'boolean'}}});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/reward_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {rows,...coverage} = await corpus(values.game);
  const input = stream(rows,'input'), expected = stream(rows,'expected');
  const hashes = {badge_sha256,stats_sha256,input_sha256:hash(input),output_sha256:hash(expected),
    ...controls(rows,expected)};
  // Freeze the independently observed transcripts before any probe runs.
  assert.deepEqual(hashes, {
    badge_sha256:'984d7be06af297932380ae87a153e421ff29dd9bbb97786abfd941a72195c571',
    stats_sha256:'af6b20279f8afc2bfee403e61cb12f99abb8c51bfa45ab2a141359899f229f1d',
    input_sha256:'9de396cd96b9edaee1180dc9f6d90a6bbf8f1dad7c88a04837559df96fcc5d66',
    output_sha256:'1c77b84c4b909c64f0ed08c38eebe3336ed6bb582943584451e4274cceea26a8',
    negativeControls:41,
    wrong_sha256:'30e2b47394eff536f03207e2f6b47a3c01d486003ecbada7c5b6a64cc0d147c0',
  });
  if (positionals.length) {
    compare(rows,execFileSync(positionals[0],[],{
      input, env:{}, timeout:45000, maxBuffer:expected.length + 65536,
    }));
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:rows.length,...coverage,...hashes,
    supplied:'Synthetic aggregates, unlock rows, opening balances, earned totals, HP bonuses, clocks and draw words. ' +
      'Local cases cover NO_POINTS, allocation guards and invalid Luck. HERO uses legacy melee masks only.'}));
}

if (import.meta.main) await replay();
