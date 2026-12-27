// Node 24. node realm/checks/json_replay.mjs (PROBE | --reference-only) [COUNT] [FILE]
// Compare the native JSON text with the one that Node writes and reads. FILE may hold one more JSON text on each line,
// without a name twice in one object and without a whole number as a name.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {readFileSync} from 'node:fs';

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


const blanks = () => ' \t\n\r'.slice(0, below(5)).slice(below(3));
const digits = n => Array.from({length: n}, () => below(10)).join('');

function numberText() {
  const whole = below(4) ? String(below(9) + 1) + digits(below(below(4) ? 6 : 40)) : '0';
  const part = below(2) ? '.' + digits(below(below(4) ? 6 : 40) + 1) : '';
  const power = below(4) ? '' : 'eE'[below(2)] + ['', '+', '-'][below(3)] + digits(below(3) + 1);
  return (below(3) ? '' : '-') + whole + part + power;
}

function stringText() {
  let text = '"';
  for (let n = below(12); n > 0; n--) {
    const code = [below(0x20), below(0x80), 34, 92, below(0x800), below(0x10000), 0x10000 + below(0x100000)][below(7)];
    const letter = String.fromCodePoint(code);
    if (code < 32 || code === 34 || code === 92 || !letter.isWellFormed() || below(4) === 0) {
      const short = {8: 'b', 9: 't', 10: 'n', 12: 'f', 13: 'r', 34: '"', 47: '/', 92: '\\'}[code];
      text += short && below(2) ? '\\' + short : letter.split('').map(half => '\\u' + half.charCodeAt(0).toString(16).padStart(4, '0')).join('');
    } else text += letter;
  }
  return text + '"';
}

// No name is a whole number, and no single change makes two names equal. JavaScript would move or drop such members.
function valueText(depth) {
  const items = depth && below(3) ? below(5) : 0;
  const around = text => blanks() + text + blanks();
  const list = one => Array.from({length: items}, (_, i) => around(one(i))).join(',') || blanks();
  switch (below(depth ? 7 : 5)) {
    case 0: return numberText();
    case 1: return stringText();
    case 2: return ['true', 'false', 'null'][below(3)];
    case 3: return '[' + list(() => valueText(depth - 1)) + ']';
    case 4: return '{' + list(i => `"${'abcdefgh'[i].repeat(2)}"` + around(':') + valueText(depth - 1)) + '}';
    case 5: return '[' + list(() => valueText(depth - 1)) + ']';
    default: return '{' + list(i => `"${'stuvwxyz'[i].repeat(2)}"` + around(':') + valueText(depth - 1)) + '}';
  }
}

const marks = Buffer.from('{}[],:"\\0eE+-.tfnu \n');
function* readings() {
  for (let i = 0; i < count / 4; i++) {
    yield Buffer.from(numberText());
    const text = Buffer.from(blanks() + valueText(5) + blanks());
    yield text;
    if (!text.length) continue;
    // One byte too few, too many or another.
    const at = below(text.length), byte = below(2) ? below(256) : marks[below(marks.length)];
    yield Buffer.concat([text.subarray(0, at), text.subarray(at + 1)]);
    yield Buffer.concat([text.subarray(0, at), Buffer.from([byte]), text.subarray(at)]);
    yield Buffer.concat([text.subarray(0, at), Buffer.from([byte]), text.subarray(at + 1)]);
  }
}

// Node accepts half of a surrogate pair, which is no text in UTF-8. We refuse it.
const utf8 = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true});
// Neither do we read more than 32 lists or objects inside of each other.
const depth = value => value && typeof value === 'object' ? 1 + Object.values(value).reduce((most, item) => Math.max(most, depth(item)), 0) : 0;
function again(bytes) {
  try {
    const value = JSON.parse(utf8.decode(bytes), (name, item) => {
      if (!name.isWellFormed() || typeof item === 'string' && !item.isWellFormed()) throw new Error('half a letter');
      return item;
    });
    return depth(value) <= 32 ? JSON.stringify(value) : null;
  } catch {
    return null;
  }
}

const hex = text => Buffer.from(text).toString('hex');
const inputs = [], outputs = [], coverage = {};
const add = (kind, raw, answer) => {
  coverage[kind.toLowerCase()] = (coverage[kind.toLowerCase()] ?? 0) + 1;
  inputs.push(`${kind}\t${raw}`);
  outputs.push(answer === null ? 'ERR' : `OK\t${hex(answer)}`);
};
for (const [value, answer] of published) assert.equal(JSON.stringify(value), answer);
for (const value of numbers()) add('NUMBER', bits(value).toString(16).padStart(16, '0'), JSON.stringify(value));
for (const value of texts()) add('TEXT', hex(value), JSON.stringify(value));
for (const bytes of readings()) add('READ', bytes.toString('hex'), again(bytes));
for (const levels of [31, 32, 33]) {
  const text = '['.repeat(levels) + '0' + ']'.repeat(levels);
  add('READ', hex(text), again(Buffer.from(text)));
}
// Use raw text so duplicate names reach the reader. The production record parser drops __proto__.
for (let i = 0; i < 128; ++i) {
  const names = ['z', '4294967295', '01', '4294967294', '10', '2', '0', '-0', 'a', 'z', '2', '__proto__'];
  const members = names.map((_, j) => JSON.stringify(names[(i + j) % names.length]) + ':' + below(10000));
  members.push('"\\u0061":42', '"\\u0030":43');
  const text = '{"record":0,"record":{' + members.join(',') + '}}';
  const {record} = JSON.parse(text);
  delete record.__proto__;
  add('MEMBERS', hex(text), JSON.stringify(record));
}
if (process.argv[4]) {
  for (const line of readFileSync(process.argv[4], 'utf8').split('\n').filter(Boolean)) add('READ', hex(line), again(Buffer.from(line)));
}

const refused = outputs.filter(answer => answer === 'ERR').length;
const report = {node: process.version, cases: inputs.length, coverage, refused};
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
