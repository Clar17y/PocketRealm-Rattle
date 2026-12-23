import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { generator } from '../measure/grid.mjs';

export const size = 822;
export const stride = 1404;
export const rows = 2048;
export const seed = 20261231;

function read(name,extension) {
  const text = readFileSync('ordered/duel/'+name+'.'+extension,'utf8');
  return text.trimEnd().split('\n').map((line,i)=>{
    const [id,...fields] = line.split('\t').map(Number);
    assert.equal(id,i+1);
    return fields;
  });
}

export function corpus(name,shuffle=false) {
  const source = read(name,'in');
  const expected = read(name,'expected');
  assert.equal(source.length,name==='battle'?rows:1920);
  assert.equal(expected.length,source.length);
  const order = source.map((_,i)=>i);
  if (shuffle) {
    const next = generator(seed);
    for (let i=order.length-1;i>0;i--) {
      const j = next()%(i+1);
      [order[i],order[j]] = [order[j],order[i]];
    }
  }
  const input = new Uint16Array(size*order.length);
  const trace = [], summary = [];
  for (const [i,id] of order.entries()) {
    const answer = expected[id];
    assert.equal(source[id].length,size);
    assert.equal(answer.length,4+14*answer[1]);
    input.set(source[id],i*size);
    trace.push(Uint32Array.from(answer));
    summary.push(Uint32Array.from([...answer.slice(0,4),...answer.slice(-6)]));
  }
  return {input,outputs:[summary,trace]};
}

export function check(actual,expected) {
  assert.equal(actual.length,expected.length);
  for (let i=0;i<actual.length;i++) {
    const a = actual[i], b = expected[i];
    if (a.length!==b.length) throw Error('Result width at '+i);
    for (let j=0;j<b.length;j++) {
      if (a[j]!==b[j]) throw Error('Mismatch at row '+i+', field '+j);
    }
  }
}

export async function exchange(worker,input,mode,count,results) {
  for (let offset=0;offset<results.length;offset+=count) {
    const reply = await worker.run(input.subarray(offset*size,(offset+count)*size),mode);
    for (let j=0;j<reply.length;j++) results[offset+j] = reply[j];
  }
}
