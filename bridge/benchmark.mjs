// Timed, synchronous batches from an already running Node application.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync,writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { hrtime } from 'node:process';
import { fighter,play } from '../duel/game.mjs';
import { runNumeric,ROWS,INPUT,STRIDE } from '../ordered/bridge/numeric.mjs';
import { check,corpus,exchange,rows,seed,size,stride } from './corpus.mjs';
import { DuelWorker } from './client.mjs';

const directory = 'ordered/bridge/';
const names = ['rattle','rust'];
const executable = name => resolve(directory+name);
const digest = path => createHash('sha256').update(readFileSync(path)).digest('hex');
const clock = hrtime.bigint;
const elapsed = start => Number(clock()-start);
const cpu = Number(readFileSync('/proc/self/status','utf8').match(/^Cpus_allowed_list:\s*(\d+)$/m)?.[1]);
assert.ok(Number.isInteger(cpu),'Pin the caller to one CPU');
assert.deepEqual([ROWS,INPUT,STRIDE],[rows,size,stride]);
const manifest = JSON.parse(readFileSync(directory+'build.json'));
for (const [file,hash] of Object.entries(manifest.sources)) assert.equal(digest(file),hash,file);
for (const [file,hash] of Object.entries(manifest.outputs)) assert.equal(digest(directory+file),hash,file);
assert.equal(manifest.outputs.rattle,manifest.outputs['rattle.verdict']);

const cases = [{key:'game'},{key:'numeric'}];
for (const name of names) for (const mode of [0,1]) for (const count of [1,8,64]) {
  cases.push({key:[name,mode?'trace':'summary',count].join('-'),name,mode,count});
}

function prepare(shuffled) {
  const {input,outputs} = corpus('battle',shuffled);
  const fighters = Array.from({length:rows},(_,i)=>{
    const p = i*size;
    return [fighter('A',input.subarray(p,p+10)),fighter('B',input.subarray(p+10,p+20)),
      input.subarray(p+20,p+size)];
  });
  const flat = new Int32Array(stride*rows);
  const local = outputs[1].map((row,i)=>flat.subarray(i*stride,i*stride+row.length));
  return {input,outputs,fighters,flat,local,scratch:new Int32Array(18)};
}

async function measure(job,data,workers) {
  const {input,outputs,fighters,flat,local,scratch} = data;
  const result = job.name ? new Array(rows) : local;
  if (!job.name) flat.fill(-1);
  const start = clock();
  if (job.key==='game') {
    for (let i=0;i<rows;i++) {
      const [a,b,tape] = fighters[i];
      play(a,b,tape,flat,i*stride);
    }
  } else if (job.key==='numeric') {
    runNumeric(input,flat,scratch);
  } else {
    await exchange(workers[job.name],input,job.mode,job.count,result);
  }
  const ns = elapsed(start);
  check(result,outputs[job.mode??1]);
  return ns;
}

function peak(pid) {
  const status = readFileSync('/proc/'+pid+'/status','utf8');
  const kib = Number(status.match(/^VmHWM:\s*(\d+) kB$/m)?.[1]);
  assert.ok(kib>0);
  return kib;
}

// One even-order balanced rotation per block. Every position and directed
// neighbor occurs exactly once for each arm, excluding discarded passes.
const rotation = cases.map((_,i)=>i%2 ? (i+1)/2 : (cases.length-i/2)%cases.length);
const discarded = 4;
async function block(data) {
  const workers = {};
  try {
    for (const name of names) workers[name] = new DuelWorker(executable(name));
    const timings = [];
    for (let round=-discarded;round<cases.length;round++) {
      const samples = {};
      for (const slot of rotation) {
        const job = cases[(slot+round+cases.length)%cases.length];
        samples[job.key] = await measure(job,data,workers);
      }
      if (round>=0) timings.push(samples);
    }
    const peaks = Object.fromEntries(names.map(k=>[k,peak(workers[k].pid)]));
    return {timings,peaks};
  } finally {
    await Promise.all(Object.values(workers).map(worker=>worker.close()));
  }
}

// Fresh child, warm caller. The first response includes spawn through
// decoding. Closure is awaited and deliberately outside this interval.
async function fresh(data) {
  const result = [];
  const id = data.outputs[1].findIndex(row=>row[1]===10);
  assert.ok(id>=0);
  const input = data.input.subarray(id*size,(id+1)*size);
  const expected = [data.outputs[1][id]];
  for (let group=-2;group<12;group++) {
    const sample = {};
    for (const name of group%2 ? names : [...names].reverse()) {
      const start = clock();
      const worker = new DuelWorker(executable(name));
      try {
        const rows = await worker.run(input,1);
        sample[name] = elapsed(start);
        check(rows,expected);
      } finally {
        await worker.close();
      }
    }
    if (group>=0) result.push(sample);
  }
  return {id:id+1,rounds:10,first_ns:result};
}

const ordered = prepare(false), shuffled = prepare(true);
const sources = ['bridge/benchmark.mjs','bridge/corpus.mjs','bridge/client.mjs','duel/game.mjs',
  'measure/combat.mjs','inventory/pinned.mjs','threat/game.mjs','measure/grid.mjs'];
const rowWords = ordered.outputs[1].reduce((s,row)=>s+row.length,0);
const report = {
  node:process.version,node_sha256:digest(process.execPath),cpu,seed,discarded,rows,
  rounds:(rowWords-4*rows)/14,traceWords:rowWords,
  sources:Object.fromEntries(sources.map(p=>[p,digest(p)])),outputs:manifest.outputs,
  inputs:['in','expected'].map(ext=>digest('ordered/duel/battle.'+ext)),
  ordered:[],shuffled:[],
};
const orders = ['ordered','shuffled','shuffled','ordered'];
for (const key of orders) {
  const data = key==='ordered' ? ordered : shuffled;
  report[key].push(await block(data));
  console.log(key,'passed block',report[key].length);
}
report.fresh = await fresh(ordered);
writeFileSync(directory+'timing.json',JSON.stringify(report,null,2)+'\n');
