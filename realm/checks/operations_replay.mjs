// Node 24. node realm/checks/operations_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {reference,source_sha256} from './operations-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
const hex = text => text === '' ? '-' : Buffer.from(text,'utf8').toString('hex');
const END = 4102444800000, DAY = 86400000;

// Pieces that meet at word boundaries, whitespace of every kind, letters
// outside ASCII that fold to ASCII in other settings, and near misses.
const pieces = ['hero@example.com','a.b+c%d-e@x-y.co.uk','@','a@b.c','x@y.zz9','x@y.zz_','.','_','-','+','=','/',
  'Bearer','bearer','Bearer ','Bearer\t','Bearer\u00a0','Bearer\u2003\u3000','abc.def-ghi','eyJ~x/y+z==',
  'password=','PassWord=','sessionId=','refreshToken=','accessToken=','ACCESSTOKEN=','token=','hunter2','p@ss w0rd',
  '123e4567-e89b-12d3-a456-426614174000','123E4567-E89B-12D3-A456-426614174000','123e4567-e89b-12d3-a456-42661417400',
  '123e4567e89b-12d3-a456-426614174000','0','9','f','g','Z',' ','\n','\t','\u00a0','\u2028','\ufeff','\u200b',
  '\u00e9','\u017f','\u212a','\u0131','\u{1f600}','com','.com','.c','..','a','the fight failed','!','(',')',':'];

function texts() {
  const list = ['Email hero@example.com with Bearer abc.def.ghi','player 123e4567-e89b-12d3-a456-426614174000 failed',
    '',...pieces,...pieces.flatMap(a => ['x'+a,a+'x',' '+a+' ','\u00e9'+a+'\u00e9','_'+a+'_'])];
  let seed = 20261225;
  const next = n => { seed = (Math.imul(seed,1664525)+1013904223) >>> 0; return Math.floor(seed/4294967296*n); };
  for (let i = 0; i < 6000; i++) {
    let text = '';
    for (let k = 1+next(9); k > 0; k--) text += pieces[next(pieces.length)];
    list.push(text);
  }
  return list;
}

export async function corpus(game) {
  const r = await reference(game);
  const inputs = [], outputs = [], coverage = {};
  const add = (verb,fields,value) => {
    inputs.push([verb,...fields].join('\t'));
    outputs.push('OK\t'+value);
    coverage[verb] = (coverage[verb] ?? 0)+1;
  };
  const flags = [false,true];

  // The original has one of the three conditions: the role read for this request.
  for (const [role,host] of [['admin',1],['player',0],[null,0],[undefined,0]]) add('GATE',[host,1,1],await r.gate(role));
  const limits = [[1,1000000],[1,100],[1,100],[1,100000],[1,3650],[1,1000],[1,10000],[1,10000000]];
  for (const [kind,[low,high]] of limits.entries()) {
    for (const value of [0,low,low+1,Math.floor(high/2),high-1,high,high+1,high*10]) add('ADMITS',[kind,value],await r.admits(kind,value));
  }
  for (const current of [1,2,50,99,100]) for (const level of [1,2,50,99,100]) add('POINTS',[current,level],await r.points(current,level));
  for (const [current,amount] of [[0,1],[10,5],[4294967294,1],[1000000,3293967295]]) add('XP',[current,amount],await r.experience(current,amount));
  const now = 1798156800000;
  for (const until of [0,1,now-DAY,now-1,now,now+1,now+DAY,END-1]) {
    add('CHAMPION',[until,now],r.champion(until,now));
    for (const days of [1,2,30,3650]) add('EXTEND',[until,now,days],r.extended(until,now,days));
  }
  for (let state = 0; state < 8; state++) add('CLOSED',[state],r.closed(state));
  for (let current = 0; current < 8; current++) for (let wanted = 0; wanted < 8; wanted++) {
    for (const kept of [0,now-5]) add('CLOSING',[current,wanted,kept,now],await r.closing(current,wanted,kept,now));
  }
  for (const wanted of [0,1,2,99,100,101,499,500]) {
    for (const found of [0,wanted,wanted+1,100,101,500,501,502]) {
      const seen = await r.page(wanted,found);
      if (found === 0) add('PAGE',[wanted],seen.page);
      add('MORE',[found,seen.page],seen.more);
      if (wanted === 0 && found === 0) seen.listed.forEach((value,state) => add('LISTED',[state],value));
    }
  }
  for (let privacy = 0; privacy < 3; privacy++) add('WITHHELD',[privacy],r.withheld(privacy));
  const edges = [[5,120],[10,4000],[0,2000],[0,2000],[0,3000],[0,80],[0,80],[0,2000]];
  for (const [field,[low,high]] of edges.entries()) {
    for (const length of new Set([0,1,low-1,low,low+1,high-1,high,high+1,high+1000].filter(n => n >= 0))) {
      add('TEXT',[field,length],r.text(field,length));
    }
  }
  for (const status of [100,200,304,399,400,404,499,500,503,599]) add('CLASS',[status],await r.class(status));
  for (let limit = 25, i = 0; i < 10; i++, limit *= 2) for (const d of [limit-1,limit,limit+1]) add('BUCKET',[d],r.bucket(d));
  for (const d of [0,1,1000000]) add('BUCKET',[d],r.bucket(d));
  const counts = [...Array.from({length:2000},(_,i) => i+1),4095,4096,4097,65535,65536,65537,99999,100000,1048575,1048576,1048577];
  for (const percent of [50,75,90,95,99]) for (const count of counts) add('PLACE',[percent,count],r.place(percent,count));
  for (let index = 0; index < 11; index++) add('LIMIT',[index],r.limit(index));
  let seed = 20261226;
  const next = n => { seed = (Math.imul(seed,1664525)+1013904223) >>> 0; return Math.floor(seed/4294967296*n); };
  const percents = [50,90,95,99];
  for (const row of [Array(11).fill(0),...Array.from({length:11},(_,i) => Array.from({length:11},(_,k) => +(i === k)))]) {
    for (const percent of percents) add('SHARE',[percent,...row],r.share(row,percent));
  }
  for (let i = 0; i < 1500; i++) {
    const size = [2,5,30,1000,100000][next(5)], empty = next(3);
    const row = Array.from({length:11},() => next(3) < empty ? 0 : next(size));
    for (const percent of percents) add('SHARE',[percent,...row],r.share(row,percent));
  }
  // The original rounds binary64 values, so a half can go down there. See the findings.
  for (let i = 0; i < 1500; i++) {
    const all = Array.from({length:1+next(40)},() => next([900,60000,20000000][next(3)]));
    const total = all.reduce((a,b) => a+b), parts = 10*all.length;
    if (2*(total%parts) !== parts) add('MEAN',[total,parts],await r.average(all));
  }
  for (let count = 1; count <= 120; count++) for (let failed = 0; failed <= count; failed += 1+next(5)) {
    const client = next(failed+1);
    add('MEAN',[failed*10000,count],await r.failures(count,client,failed-client));
  }
  for (let index = 0; index < 5; index++) {
    const [span,step] = await r.period(index);
    add('SPAN',[index],span);
    add('STEP',[index],step);
  }
  for (const stopping of flags) for (const files of flags) for (const sessions of flags) {
    add('READY',[+stopping,+files,+sessions],await r.ready(stopping,files,sessions));
  }
  for (const turns of [0,99,100,101]) for (const armed of flags) add('SWEEP',[+(turns >= 100),+armed],await r.sweep(turns,armed));
  for (const wanted of flags) for (const subscribed of flags) add('TOLD',[+wanted,+subscribed],await r.told(wanted,subscribed));
  let changed = 0;
  for (const text of texts()) {
    const clean = r.redact(text);
    changed += clean !== text;
    inputs.push('REDACT\t'+hex(text));
    outputs.push('OK\t'+Buffer.from(clean,'utf8').toString('hex'));
  }
  coverage.REDACT = inputs.length-Object.values(coverage).reduce((a,b) => a+b,0);
  coverage.redactedTexts = changed;
  return {inputs,outputs,coverage};
}

function compare(inputs,expected,actual) {
  if (actual.equals(expected)) return;
  const want = expected.toString().split('\n'), got = actual.toString().split('\n');
  const line = want.findIndex((value,i) => value !== got[i]);
  // Never print a text. The verb and the line number are enough to repeat it.
  throw Error('Difference at line '+(line+1)+' ('+(inputs[line] ?? 'end').split('\t')[0]+')');
}

function controls(inputs,outputs,expected) {
  const labels = [];
  const refuse = (label,bytes) => {
    assert.throws(() => compare(inputs,expected,bytes),/Difference/);
    labels.push(label);
  };
  const first = verb => inputs.findIndex(line => line.startsWith(verb+'\t'));
  const flip = line => line === 'OK\t0' ? 'OK\t1' : 'OK\t0';
  for (const verb of ['GATE','ADMITS','POINTS','CHAMPION','CLOSING','PAGE','WITHHELD','TEXT','CLASS','BUCKET','PLACE','LIMIT','SHARE','MEAN','SPAN','STEP','READY','SWEEP']) {
    const i = first(verb);
    refuse('changed'+verb,encode(outputs.with(i,flip(outputs[i]))));
  }
  const text = inputs.findIndex((line,i) => line.startsWith('REDACT\t') && outputs[i] !== 'OK\t'+line.slice(7));
  refuse('unredacted',encode(outputs.with(text,'OK\t'+inputs[text].slice(7))));
  refuse('omittedFinalLine',encode(outputs.slice(0,-1)));
  refuse('extraLine',encode([...outputs,'']));
  return labels;
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/operations_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs,outputs,coverage} = await corpus(values.game);
  assert.equal(inputs.length,outputs.length);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs,outputs,expected);
  const hashes = {source_sha256,input_sha256:hash(requests),output_sha256:hash(expected)};
  // Freeze both streams before invoking the independent probe.
  assert.equal(hashes.input_sha256,'0fd6fc820fad82cb4ed56e1df25732b4c6866f92a7d7ce77a455645cb9b95eb7');
  assert.equal(hashes.output_sha256,'a50d9acc21e75674740452a529d140543abec51f6f7401d0b4ce4377ad1efda0');
  if (positionals.length) {
    const result = spawnSync(positionals[0],[],{env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536});
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:inputs.length,
    ...coverage,negativeControls,...hashes,
    observed:'Pinned guard, route schemas, level and Champion services, report service and schemas, '+
      'redaction, latency figures and their report, health routes, turns-capped sweep and push gate.',
    supplied:'Database rows, the fixed clock, the role, health states, generated texts and the meaning of the zod '+
      'operators that the pinned schemas call with their own limits. '+
      'Form token, stale form, resumption, serial numbers and the minute limit have no original and are not compared.'}));
}

if (import.meta.main) await replay();
