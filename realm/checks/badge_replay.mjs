// Node 24. Freeze the pinned reference streams before launching any probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {compare} from './produce_replay.mjs';
import {fixture, source_sha256} from './badge-reference.mjs';

const hash = data => createHash('sha256').update(data).digest('hex');
const stream = (rows,key) => Buffer.from(rows.map(r => r[key]).join('\n') + '\n');
const hex = text => Buffer.from(text ?? '', 'utf8').toString('hex');
const textFields = d => [d.title,d.description,d.flavorText,d.titleReward,d.titleStyle].map(hex);
const boundary = n => n ? [n-1,n,n+1] : [0,1];

function patterns(catalogue) {
  const groups = Map.groupBy(catalogue.keys(), i => {
    const d = catalogue[i];
    return d.statKey ?? d.familyKey ?? d.id;
  });
  const all = [0,1,2].map(n => String(n).repeat(catalogue.length));
  const result = new Set(all);
  // Isolate each member as the only pending reward or the only gap.
  for (const i of catalogue.keys()) {
    for (const digit of ['0','1']) result.add([...all[2]].with(i,digit).join(''));
  }
  // Cover the full ternary state space within each chain concurrently.
  // Rotate shorter cycles independently to expose cross-chain confusion.
  const width = Math.max(...Array.from(groups.values(), g => g.length));
  assert.deepEqual([groups.size,width], [59,5]);
  for (let n = 0; n < 3 ** width; n++) {
    const digits = [];
    let offset = 0;
    for (const indices of groups.values()) {
      let state = n + offset++;
      for (const i of indices) {
        digits[i] = state % 3;
        state = Math.floor(state / 3);
      }
    }
    result.add(digits.join(''));
  }
  return result;
}

export async function corpus(game) {
  const f = await fixture(game);
  const {catalogue,metrics,keys} = f;
  const prestige = await f.controls();
  const rows = [], verbs = {}, errors = {};
  function record(command,reply) {
    const [verb] = command;
    for (const field of [...command,...reply]) {
      if (typeof field === 'string') assert.doesNotMatch(field, /[\t\r\n]/);
      else assert.ok(Number.isSafeInteger(field) && field >= 0);
    }
    verbs[verb] = (verbs[verb] ?? 0) + 1;
    if (reply[0] === 'ERR') errors[reply[1]] = (errors[reply[1]] ?? 0) + 1;
    rows.push({input:command.join('\t'), expected:reply.join('\t')});
  }
  const rewards = {rewardless:0,attribute_points:0,turns:0,item:0};
  for (const [id,d] of catalogue.entries()) {
    rewards[d.rewards?.[0]?.type ?? 'rewardless']++;
    record(['DEF',id], ['OK',hex(d.id),hex(d.category),...textFields(d),d.threshold,
      d.tier ?? 0,Number(!!d.secret),metrics[id],...f.reward(d)]);
    for (const value of boundary(d.threshold)) {
      for (const owned of [0,1]) {
        const a = await f.progress(id,value,owned);
        assert.equal(a.title, !owned && d.secret ? '???' : d.title);
        assert.equal(a.description, !owned && d.secret ? '???' : d.description);
        for (const k of ['flavorText','titleReward','titleStyle']) {
          assert.equal(a[k], owned ? d[k] : undefined);
        }
        record(['PROGRESS',id,value,owned], ['OK',a.progress,...textFields(a)]);
      }
    }
    for (const status of [0,1,2]) {
      const claim = await f.permission('CLAIM',id,status);
      assert.deepEqual(claim, status === 1 ? ['OK',...f.reward(d)] :
        ['ERR',status ? 'ALREADY_CLAIMED' : 'NOT_UNLOCKED']);
      record(['CLAIM',id,status], claim);
      const title = await f.permission('TITLE',id,status);
      assert.deepEqual(title, !d.titleReward ? ['ERR','NO_TITLE_REWARD'] :
        status ? ['OK',id] : ['ERR','NOT_UNLOCKED']);
      record(['TITLE',id,status], title);
    }
  }
  const none = catalogue.length;
  for (const id of [none,none+1,0xffffffff]) {
    const missing = await f.permission('CLAIM',id,0);
    assert.deepEqual(missing, ['ERR','NOT_FOUND']);
    record(['DEF',id], missing);
    record(['CLAIM',id,0], missing);
    const title = await f.permission('TITLE',id,0);
    assert.deepEqual(title, id === none ? ['OK',none] : ['ERR','NO_TITLE_REWARD']);
    record(['TITLE',id,0], title);
  }

  let thresholds = 0;
  for (const metric of keys.keys()) {
    const levels = new Set(catalogue.filter((_,i) => metrics[i] === metric).map(d => d.threshold));
    assert.ok(levels.size);
    thresholds += levels.size;
    const values = new Set([0,...[...levels].flatMap(boundary)]);
    for (const value of values) {
      for (const already of [0,1]) {
        const fresh = await f.check(metric,value,already);
        record(['CHECK',metric,value,already], ['OK',fresh.length,...fresh]);
      }
    }
  }
  for (const pattern of patterns(catalogue)) {
    const reply = await f.chains(pattern);
    assert.equal(reply[2], 59);
    // For kills, tier 2 sorts before the untiered 100-kill entry.
    if (/^0+$/.test(pattern)) assert.deepEqual(reply.slice(1,7), [0,59,1,1,5,0]);
    if (/^1+$/.test(pattern)) assert.deepEqual(reply.slice(1,7), [52,59,2,2,5,5]);
    if (/^2+$/.test(pattern)) assert.deepEqual(reply.slice(1,7), [0,59,0,5,5,5]);
    record(['CHAINS',pattern],reply);
  }
  assert.equal(new Set(rows.map(r => r.input)).size, rows.length);
  const coverage = {definitions:catalogue.length, metrics:keys.length, thresholds,
    secrets:catalogue.filter(d => d.secret).length, titles:catalogue.filter(d => d.titleReward).length,
    rewards, prestige};
  return {rows,verbs,errors,coverage};
}

function negativeControls(rows,expected) {
  compare(rows,expected);
  let count = 0;
  const digest = createHash('sha256');
  function reject(bytes) {
    assert.throws(() => compare(rows,bytes), /Probe mismatch/);
    digest.update(bytes);
    count++;
  }
  reject(expected.subarray(0,-1));
  reject(Buffer.concat([expected,Buffer.from('\n')]));
  // Change one response field at a time, keeping the reference immutable.
  for (const [input,column,bad] of [
    ['DEF 0',1,hex('other')], ['DEF 0',8,'99'], ['DEF 0',9,'1'], ['DEF 0',11,'36'],
    ['DEF 152',7,''], ['DEF 155',1,'NO_TITLE_REWARD'],
    ['CHECK 0 100 0',1,'0'], ['CHECK 0 500 0',2,'1'], ['CHECK 0 100 1',1,'1'],
    ['CHECK 36 5000 0',2,'0'], ['CHECK 15 1 0',1,'1'],
    ['CLAIM 0 1',0,'ERR'], ['CLAIM 2 1',1,'0'], ['CLAIM 13 1',2,'999'],
    ['CLAIM 2 2',1,'NOT_UNLOCKED'], ['TITLE 0 0',1,'NOT_UNLOCKED'], ['TITLE 155 0',1,'0'],
    ['PROGRESS 51 1 0',2,hex('Golden Hands')], ['PROGRESS 51 1 0',5,hex('Golden Hands')],
    ['PROGRESS 51 2 1',1,'2'], ['PROGRESS 51 1 1',4,''],
    ['CHAINS ' + '0'.repeat(155),3,'0'], ['CHAINS ' + '1'.repeat(155),1,'0'],
    ['CHAINS ' + '1'.repeat(155),4,'3'], ['CHAINS ' + '2'.repeat(155),6,'4'],
    ['CLAIM 54 1',3,'145'],
  ]) {
    const i = rows.findIndex(r => r.input === input.replaceAll(' ','\t'));
    assert.ok(i >= 0, input);
    const fields = rows[i].expected.split('\t');
    assert.ok(column < fields.length);
    assert.notEqual(fields[column],bad);
    reject(stream(rows.with(i,{expected:fields.with(column,bad).join('\t')}),'expected'));
  }
  return {negativeControls:count,wrong_sha256:digest.digest('hex')};
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,
    options:{game:{type:'string'}, 'reference-only':{type:'boolean'}}});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/badge_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {rows,verbs,errors,coverage} = await corpus(values.game);
  const input = stream(rows,'input'), expected = stream(rows,'expected');
  const hashes = {source_sha256,input_sha256:hash(input),output_sha256:hash(expected),
    ...negativeControls(rows,expected)};
  assert.deepEqual(hashes, {
    source_sha256:'984d7be06af297932380ae87a153e421ff29dd9bbb97786abfd941a72195c571',
    input_sha256:'86958361c74d8b2338ceeadca1e03bc1ae22bcc8c5b0c92e2edc67cf17fd39e2',
    output_sha256:'8afa1ff0ba1da750f632f8fd8452132cd66a5471506e2aa142c043f14cc48886',
    negativeControls:28,
    wrong_sha256:'47ec3e3b60f7942048ba23f25a525bd7107290415618cee8044ccda50c55936d',
  });
  if (positionals.length) {
    compare(rows,execFileSync(positionals[0],[],{
      input, env:{}, timeout:30000, maxBuffer:expected.length + 65536,
    }));
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:rows.length,
    verbs,errors,coverage,...hashes,
    modeled:'Synthetic SQL aggregates, counters, player, claims and shop effects. Turn refund amounts only.'}));
}

if (import.meta.main) await replay();
