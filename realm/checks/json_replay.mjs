// Node 24. node realm/checks/json_replay.mjs (PROBE | --reference-only) [COUNT]
// Compare the native JSON text with the one that Node writes and reads.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';

const count = Number(process.argv[3] ?? 200000);
const view = new DataView(new ArrayBuffer(8));
const bits = value => (view.setFloat64(0, value), view.getBigUint64(0));
const float = pattern => (view.setBigUint64(0, BigInt.asUintN(64, pattern)), view.getFloat64(0));

// A generator with a fixed start, so that every run compares the same values.
let state = 0x9e3779b97f4a7c15n;
const random = () => {
  state = BigInt.asUintN(64, state + 0x9e3779b97f4a7c15n);
  let z = state;
  z = BigInt.asUintN(64, (z ^ (z >> 30n)) * 0xbf58476d1ce4e5b9n);
  z = BigInt.asUintN(64, (z ^ (z >> 27n)) * 0x94d049bb133111ebn);
  return z ^ (z >> 31n);
};
const below = n => Number(random() % BigInt(n));

// ECMA-262, Number::toString, and the edges of its layouts.
const published = [
  [0, '0'], [-0, '0'], [1, '1'], [-1.5, '-1.5'], [1e21, '1e+21'], [1e20, '100000000000000000000'],
  [123456789012345680000, '123456789012345680000'], [1e-6, '0.000001'], [1e-7, '1e-7'], [5e-324, '5e-324'],
  [1.7976931348623157e308, '1.7976931348623157e+308'], [140737488355328.125, '140737488355328.12'],
  [2 ** -25, '2.9802322387695312e-8'], [NaN, 'null'], [Infinity, 'null'], [-Infinity, 'null'],
];

function* numbers() {
  for (const [value] of published) yield value;
  // Every power of two and of ten with its neighbors.
  for (let e = 0n; e < 2047n; e++) for (const d of [-2n, -1n, 0n, 1n, 2n]) yield float((e << 52n) + d);
  for (let e = -324; e <= 308; e++) {
    const middle = bits(Number(`1e${e}`));
    for (let d = -3n; d <= 3n; d++) if (middle + d >= 0n) yield float(middle + d);
  }
  // Whole numbers and halves, quarters and eighths around the end of the exact ones.
  for (let e = 44; e <= 64; e++) for (let k = -20; k <= 20; k++) for (const part of [1, 2, 4, 8, 16]) yield 2 ** e + k / part;
  for (let n = 0; n <= 20000; n++) yield n / 100;
  // What percentages, rates and random rolls look like.
  for (let i = 0; i < count; i++) {
    yield float(random());
    yield Number(random() >> 11n) / 2 ** 53;
    yield below(1e9) / 10 ** below(10);
    yield Number(random() >> BigInt(below(64)));
    // Few significant bits, so that ties are frequent.
    yield (below(2 ** 20) * 2 + 1) * 2 ** (below(200) - 120);
  }
}

function* texts() {
  for (let c = 0; c < 0x300; c++) yield String.fromCharCode(c);
  for (const c of [0x2028, 0x2029, 0xd7ff, 0xe000, 0xfeff, 0xfffd, 0xffff, 0x10000, 0x1f600, 0x10ffff]) yield `a${String.fromCodePoint(c)}b`;
  yield ''; yield 'a/b'; yield '</script>'; yield '\\u0000';
  for (let i = 0; i < count / 10; i++) {
    let text = '';
    for (let n = below(24); n > 0; n--) {
      const c = [below(0x20), below(0x80), below(0x80), 34, 92, below(0x800), below(0xd800), 0xe000 + below(0x2000), 0x10000 + below(0x100000)][below(9)];
      text += String.fromCodePoint(c);
    }
    yield text;
  }
}

const hex = text => Buffer.from(text).toString('hex');
const inputs = [], outputs = [], coverage = {};
const add = (kind, raw, answer) => {
  coverage[kind.toLowerCase()] = (coverage[kind.toLowerCase()] ?? 0) + 1;
  inputs.push(`${kind}\t${raw}`);
  outputs.push(`OK\t${hex(answer)}`);
};
for (const [value, answer] of published) assert.equal(JSON.stringify(value), answer);
for (const value of numbers()) add('NUMBER', bits(value).toString(16).padStart(16, '0'), JSON.stringify(value));
for (const value of texts()) add('TEXT', hex(value), JSON.stringify(value));

const report = {node: process.version, cases: inputs.length, coverage};
if (process.argv[2] !== '--reference-only') {
  const run = spawnSync(process.argv[2], {input: inputs.join('\n') + '\n', maxBuffer: 2 ** 31 - 1});
  assert.equal(run.status, 0, String(run.stderr));
  const got = run.stdout.toString('latin1').split('\n');
  assert.equal(got.pop(), '');
  assert.equal(got.length, outputs.length);
  const wrong = [];
  for (let i = 0; i < got.length; i++) if (got[i] !== outputs[i]) wrong.push(i);
  for (const i of wrong.slice(0, 10)) console.error(inputs[i], Buffer.from(got[i].slice(3), 'hex').toString(), Buffer.from(outputs[i].slice(3), 'hex').toString());
  report.different = wrong.length;
}
console.log(JSON.stringify(report));
if (report.different) process.exit(1);
