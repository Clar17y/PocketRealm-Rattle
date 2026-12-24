// Node 24. Freeze the original-service evidence and both decimal TSV streams
// before starting the probe. Serial numbers and issue times are local rules.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {compare} from './produce_replay.mjs';
import {fixture, source_sha256} from './gift-reference.mjs';
import {bounds} from './gift-bounds.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const stream = (rows,key) => Buffer.from(rows.map(r => r[key]).join('\n') + '\n');
const word = 0xffffffff, last = 3000000, latest = (1n << 64n) - 1n;
const domain = end => [...Array(end+1).keys(),word];

export async function corpus(game) {
  const f = await fixture(game);
  const {gifts,claims} = f;
  const awards = new Map([...gifts].map(([id,kind]) => [kind,id]));
  assert.equal(awards.size,19);
  const rows = [], verbs = {}, refused = {};
  function record(verb,args,value) {
    assert.ok(Number.isSafeInteger(value) && value >= 0 && value <= word);
    assert.ok(args.every(n => typeof n === 'bigint' ? n >= 0n && n <= latest :
      Number.isSafeInteger(n) && n >= 0 && n <= word));
    verbs[verb] = (verbs[verb] ?? 0)+1;
    if (value === (verb === 'ID' ? 155 : 0)) refused[verb] = (refused[verb] ?? 0)+1;
    rows.push({input:[verb,...args].join('\t'),expected:String(value)});
  }
  const kinds = domain(163);
  for (const kind of kinds) record('ID',[kind],awards.get(kind) ?? 155);
  const now = 1700000000000n;
  for (const id of domain(156)) {
    const kind = gifts.get(id);
    record('GET',[id],kind ?? 0);
    for (const [issued,at] of [[0,0],[0,latest],[1,0],[1,1],[1,2],
      [now,now-1n],[now,now],[now,now+1n],[latest,latest-1n],[latest,latest]]) {
      record('AT',[id,issued,at],Number(!!kind && issued > 0 && issued <= at));
    }
    // Every wrong family in both directions, including unrelated awards
    // with a zero kind (two absent lookups must not count as a match).
    for (const other of kind ? kinds : [0,...awards.keys(),word]) {
      if (other !== kind) record('NEW',[id,other,1,1,0],0);
    }
    if (!kind) continue;
    for (const serial of [0,1,2,1000001,last-1,last,last+1,word]) {
      for (const unlocked of [0,1]) for (const claimed of [0,1]) {
        const allowed = unlocked && !claimed && serial >= 1 && serial <= last;
        record('NEW',[id,kind,serial,unlocked,claimed],
          allowed ? 1000000000 + 1000*(serial-1) + 5*kind : 0);
      }
    }
  }
  assert.equal(new Set(rows.map(r => r.input)).size,rows.length);
  return {rows,verbs,refused,claims,bounds:await bounds(f)};
}

function controls(rows,expected) {
  compare(rows,expected);
  const digest = createHash('sha256');
  let count = 0;
  function reject(bytes) {
    assert.throws(() => compare(rows,bytes),/Probe mismatch/);
    digest.update(bytes);
    count++;
  }
  reject(expected.subarray(0,-1));
  reject(Buffer.concat([expected,Buffer.from('0\n')]));
  reject(Buffer.from(expected.toString().replace('\n','\r\n')));
  for (const [command,bad] of [
    ['GET 54',145],['GET 108',0],['GET 55',144],['ID 144',55],['ID 163',0],
    ['NEW 54 144 0 1 0',1000000720],['NEW 54 144 1 1 0',1000000719],
    ['NEW 54 144 1 0 0',1000000720],['NEW 54 144 1 1 1',1000000720],
    ['NEW 54 145 1 1 0',1000000725],['NEW 0 0 1 1 0',1000000000],
    ['NEW 108 162 3000000 1 0',0],['NEW 108 162 3000001 1 0',4000000810],
    ['AT 0 1 1',1],['AT 54 0 0',1],['AT 54 1 1',0],['AT 54 1700000000000 1699999999999',1],
  ]) {
    const i = rows.findIndex(row => row.input === command.replaceAll(' ','\t'));
    assert.ok(i >= 0,command);
    assert.notEqual(rows[i].expected,String(bad));
    reject(stream(rows.with(i,{expected:String(bad)}),'expected'));
  }
  return {negativeControls:count,wrong_sha256:digest.digest('hex')};
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,
    options:{game:{type:'string'},'reference-only':{type:'boolean'}}});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/gift_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {rows,...coverage} = await corpus(values.game);
  const input = stream(rows,'input'), expected = stream(rows,'expected');
  const hashes = {source_sha256,coverage_sha256:hash(JSON.stringify(coverage)),
    input_sha256:hash(input),output_sha256:hash(expected),...controls(rows,expected)};
  assert.deepEqual(hashes,{
    source_sha256:'bf0bacf53744d63f2c9f30e00ca71ec24355e0fa616cc33ce78d2a1e74af07b6',
    coverage_sha256:'e31dc3941262ad9457cd26366d3b6f9ef413cd1e0f75f4f15eb4aba1ad299688',
    input_sha256:'63063977621c17b08c174fa918e6011c3ad23720959c92cd46b54914869225e8',
    output_sha256:'ed0642643b9e231f65d436f2e539156f4246fef88ae26c60d2a7c82a14f52272',
    negativeControls:20,
    wrong_sha256:'5cffe2b051f09b7b20440cf0939a7821ffe230fb1d3a0d1101e49b8295aa86f4',
  });
  if (positionals.length) {
    compare(rows,execFileSync(positionals[0],[],{
      input,env:{},timeout:30000,maxBuffer:expected.length+65536,
    }));
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:rows.length,...coverage,...hashes,
    supplied:'Synthetic family kill counts, player, bag, transactions, stale read, gear and draws. ' +
      'Identity, serial guards and inclusive issue times are local projections.'}));
}

if (import.meta.main) await replay();
