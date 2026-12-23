// Compare a single stream of native fights with independent pinned replays.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fight} from './wild-reference.mjs';

// HP, stamina, mana, melee level, current enemy HP (zero uses scaled HP).
const starts = [
  [125,103,53,1,0],
  [125,0,0,1,100],
  [1,10,0,1,0],
  [1,9,52,2,1],
  [43,9,1,3,0],
  [125,10,47,4,0],
  [124,105,48,5,13],
  [75,11,52,10,0],
  [125,199,53,99,100],
  [125,202,53,100,0],
];
const input = [];
for (let mob=0; mob<11; mob++) {
  for (let prefix=0; prefix<11; prefix++) {
    const varied = Math.imul(11*mob + prefix + 1, 0x9e3779b1) >>> 0;
    for (const start of starts) {
      for (const seed of [0,1,44,0x7fffffff,0x80000000,0xffffffff,varied]) {
        input.push([mob,prefix,...start,seed]);
      }
    }
  }
}
// Alternate a high-HP spectral mouse and a one-HP target to catch stale rounds.
const long = [1,10,125,0,0,1,100,0];
const short = [0,0,125,202,53,100,1,44];
input.push(long,short,long,short);

const requests = input.map(row => row.join(' ') + '\n').join('');
const worker = process.argv[2] ?? 'bazel-bin/realm/wilds/probe/probe';
const actual = worker === '--reference-only' ? null : execFileSync(worker, [], {
  input:requests, env:{}, timeout:60000, maxBuffer:64*1024**2, encoding:'utf8',
}).split('\n');

const summary = ['outcome','rounds','used','seed','hp','stamina','mana','enemy','maximum','xp','first'];
const round = ['player','mob','hp','enemy','stamina','mana','defend','spell'];
function compare(i, expected, received) {
  if (expected === received) return;
  const want = expected.split('\t');
  const got = received?.split('\t') ?? [];
  let j = 0;
  while (want[j] === got[j]) j++;
  const k = j - 1 - summary.length;
  const field = j === 0 ? 'status' : k < 0 ? summary[j-1]
    : `round ${1+Math.floor(k/round.length)} ${round[k%round.length]}`;
  const show = value => value === undefined ? '<missing>' : JSON.stringify(value.slice(0,48));
  throw Error(`row ${i+1} [${input[i].join(' ')}] ${field} expected ${show(want[j])} got ${show(got[j])}`);
}

const outcomes = [null,'victory','defeat','draw'];
const counts = {victory:0, defeat:0, draw:0};
const output = createHash('sha256');
const repeats = [];
let rounds = 0, draws = 0;
for (const [i, row] of input.entries()) {
  const words = fight(...row);
  const [outcome,n,used] = words;
  assert.ok(outcome >= 1 && outcome <= 3 && n >= 1 && n <= 100, 'invalid result for '+row);
  assert.equal(words.length, summary.length + n*round.length, 'wrong field count for '+row);
  assert.ok(words.every(x => (x >>> 0) === x), 'invalid word for '+row);
  counts[outcomes[outcome]]++;
  rounds += n;
  draws += used;
  const expected = 'OK\t' + words.join('\t');
  if (actual) compare(i, expected, actual[i]);
  if (i >= input.length-4) repeats.push(expected);
  output.update(expected + '\n');
}
if (actual) {
  assert.ok(actual.length > input.length, 'missing newline after row '+input.length);
  assert.ok(actual.length === input.length+1 && actual.at(-1) === '', 'unexpected row '+(input.length+1));
}
compare(input.length-2, repeats[0], repeats[2]);
compare(input.length-1, repeats[1], repeats[3]);
assert.ok(Object.values(counts).every(n => n > 0), JSON.stringify(counts));
console.log(JSON.stringify({fights:input.length, rounds, draws, counts,
  input_sha256:createHash('sha256').update(requests).digest('hex'),
  output_sha256:output.digest('hex')}, null, 2));
