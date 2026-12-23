import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { DuelWorker } from './client.mjs';
import { check,corpus,exchange,size } from './corpus.mjs';

const original = corpus('battle'), effects = corpus('effect');
const workers = process.argv.slice(2);
assert.ok(workers.length);
const counts = [1,8,64,128];
const reports = [];
for (const path of workers) {
  const executable = resolve(path);
  const client = new DuelWorker(executable);
  let checked = 0;
  try {
    await assert.rejects(client.run(new Uint16Array(size),0),/fighter/);
    const single = original.input.subarray(0,size);
    await assert.rejects(client.run(single,1,{signal:AbortSignal.abort()}),{name:'AbortError'});
    for (const {input,outputs} of [original,effects]) {
      for (const count of counts) for (const mode of [0,1]) {
        const result = new Array(outputs[mode].length);
        await exchange(client,input,mode,count,result);
        check(result,outputs[mode]);
        checked += result.length;
      }
    }

    // Force backpressure with the longest possible response.
    const longest = new Uint16Array(128*size);
    for (let i=0;i<128;i++) longest.set(original.input.subarray(8*size,9*size),i*size);
    const full = client.run(longest,1);
    await assert.rejects(client.run(single,0),/busy/);
    check(await full,Array(128).fill(original.outputs[1][8]));
    const controller = new AbortController();
    const pending = client.run(longest,1,{signal:controller.signal});
    controller.abort();
    await assert.rejects(pending,{name:'AbortError'});
    await assert.rejects(client.run(single,0));
  } finally {
    await Promise.all([client.close(),client.close()]);
  }

  // A new worker starts on the first battle without inheriting old bytes.
  const next = new DuelWorker(executable);
  try {
    check(await next.run(original.input.subarray(0,size),1),[original.outputs[1][0]]);
  } finally {
    await next.close();
  }
  reports.push({checked,counts,maxTrace:true,busy:true,cancelled:true,recovered:true});
}
console.log(JSON.stringify(reports,null,2));
