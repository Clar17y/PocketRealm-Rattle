// Compare the simulated fights with the pinned game on exactly the same draws.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fields, fighter, play} from '../../duel/game.mjs';

const opponents = [
  [55,60,0,9,5,5,8,14,1,0],
  [80,85,20,14,15,10,14,24,1,6],
  [95,90,90,17,22,20,16,28,8,7],
];
const seeds = [0,1,14,42,123456789,2147483647,2147483648,4294967295];
const input = [];
for (let mob=0; mob<3; mob++) {
  for (let odd=0; odd<12; odd++) {
    for (let even=0; even<12; even++) {
      for (const seed of seeds) input.push([mob,odd,even,seed]);
    }
  }
}
// Run an extreme long-short pair twice to expose leaked rows on reuse.
input.push([0,0,9,0], [0,6,11,14], [0,0,9,0], [0,6,11,14]);

const worker = process.argv[2] ?? 'bazel-bin/realm/training/probe/probe';
const requests = input.map(q => q.join(' ') + '\n').join('');
const raw = execFileSync(worker, [], {input:requests, env:{}, timeout:60000, maxBuffer:64*1024**2});
const actual = raw.toString('utf8').split('\n');
assert.equal(actual.pop(), '');
assert.equal(actual.length, input.length);
const counts = {victory:0,defeat:0,draw:0};
let rounds=0, draws=0;
const out = new Float64Array(4 + 100*fields);
for (const [i,[mob,odd,even,seed]] of input.entries()) {
  let word=seed;
  const tape = Uint32Array.from({length:802}, () => {
    word = (Math.imul(word,1664525) + 1013904223) >>> 0;
    return (word >>> 16) % 1000;
  });
  const a = fighter('a', [100,100,100,12,15,10,12,20,odd,even]);
  const b = fighter('b', opponents[mob]);
  const game = play(a,b,tape,out,0,true);
  const [outcome,n,used] = out;
  assert.equal(actual[i], 'OK\t'+out.subarray(0,4+n*fields).join('\t'), 'fight '+i+' '+input[i]);
  assert.ok(Object.hasOwn(counts,game.outcome) && outcome >= 1 && outcome <= 3);
  counts[game.outcome]++;
  rounds += n;
  draws += used;
}
assert.ok(Object.values(counts).every(n => n > 0));
assert.equal(actual.at(-4), actual.at(-2));
assert.equal(actual.at(-3), actual.at(-1));
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({fights:input.length,rounds,draws,counts,
  input_sha256:hash(requests),output_sha256:hash(raw)}, null, 2));
