// Node 24. node realm/checks/digest_replay.mjs (PROBE | --reference-only)
// Compare the native hash functions with OpenSSL's, as Node offers them.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash,createHmac,pbkdf2Sync} from 'node:crypto';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
// The end of a block and the last length whose padding still fits into it.
const edges = [0,1,2,15,16,54,55,56,57,62,63,64,65,66,118,119,120,121,127,128,129,183,184,191,192,193,1000,4096,65536];

// The published answers of FIPS 180-4, RFC 4231 and RFC 7914.
const published = [
  [['SHA256',Buffer.from('abc')],'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'],
  [['SHA256',Buffer.from('abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq')],
    '248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1'],
  [['HMAC',Buffer.alloc(20,0x0b),Buffer.from('Hi There')],'b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7'],
  [['HMAC',Buffer.alloc(131,0xaa),Buffer.from('Test Using Larger Than Block-Size Key - Hash Key First')],
    '60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54'],
  [['PBKDF2',Buffer.from('passwd'),Buffer.from('salt'),1],'55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc'],
  [['PBKDF2',Buffer.from('Password'),Buffer.from('NaCl'),80000],'4ddcd8f60b98be21830cee5ef22701f9641a4418d04c0414aeff08876b34ab56'],
];

function corpus() {
  const inputs = [], outputs = [], coverage = {};
  let seed = 7;
  const bytes = n => Buffer.from(Array.from({length:n},() => (seed = (seed*1103515245+12345)%2**31) >> 16 & 255));
  function add([kind,...fields]) {
    coverage[kind.toLowerCase()] = (coverage[kind.toLowerCase()] ?? 0)+1;
    inputs.push([kind,...fields.map(f => typeof f === 'number' ? f : f.toString('hex'))].join('\t'));
    const [a,b,rounds] = fields;
    const value = kind === 'SHA256' ? createHash('sha256').update(a).digest()
      : kind === 'HMAC' ? createHmac('sha256',a).update(b).digest() : pbkdf2Sync(a,b,rounds,32,'sha256');
    outputs.push('OK\t'+value.toString('hex'));
  }
  for (const [row,answer] of published) {
    add(row);
    assert.equal(outputs.at(-1),'OK\t'+answer);
  }
  for (let n = 0; n <= 260; n++) add(['SHA256',bytes(n)]);
  for (const n of edges) {
    for (const fill of [0,0x80,0xff]) add(['SHA256',Buffer.alloc(n,fill)]);
    for (const m of edges) if (n+m < 10000) add(['HMAC',bytes(n),bytes(m)]);
  }
  for (const n of edges.filter(n => n <= 1000)) {
    for (const salt of [0,1,16,51,52,59,60,61,64,123,124]) for (const rounds of [1,2,3,10]) add(['PBKDF2',bytes(n),bytes(salt),rounds]);
  }
  // One password as the game stores it.
  add(['PBKDF2',Buffer.from('a disposable password'),bytes(16),1000000]);
  return {inputs,outputs,coverage};
}

function compare(inputs,expected,actual) {
  if (expected.equals(actual)) return;
  const want = expected.toString('latin1').split('\n'), got = actual.toString('latin1').split('\n');
  const line = want.findIndex((row,i) => row !== got[i]);
  throw Error('Probe mismatch at line '+(line < 0 ? want.length : line+1));
}

function controls(inputs,outputs) {
  const expected = encode(outputs), labels = [];
  compare(inputs,expected,encode(outputs));
  function reject(name,line,bytes) {
    assert.throws(() => compare(inputs,expected,bytes),new RegExp('at line '+line+'$'));
    labels.push(name);
  }
  const swap = (row,value) => encode(outputs.with(row,'OK\t'+value.toString('hex')));
  const last = inputs.length-1, [,password,salt] = inputs[last].split('\t').map(f => Buffer.from(f,'hex'));
  reject('oneBit',1,swap(0,Buffer.from(outputs[0].slice(3).replace('ba78','ba79'),'hex')));
  reject('oneRoundLess',last+1,swap(last,pbkdf2Sync(password,salt,999999,32,'sha256')));
  reject('noSalt',last+1,swap(last,pbkdf2Sync(password,'',1000000,32,'sha256')));
  reject('missingLine',last+1,encode(outputs.slice(0,-1)));
  reject('extraLine',last+2,encode([...outputs,'']));
  return labels;
}

const [mode,...extra] = process.argv.slice(2);
if (!mode || extra.length) throw Error('Usage: node realm/checks/digest_replay.mjs PROBE|--reference-only');
const {inputs,outputs,coverage} = corpus();
const requests = encode(inputs), expected = encode(outputs);
const negativeControls = controls(inputs,outputs);
const hashes = {input_sha256:hash(requests),output_sha256:hash(expected)};
// Freeze both streams before invoking the independent probe.
assert.deepEqual(hashes,{input_sha256:'69c8d533f11ae61e27b0f05309a26015728db0e16d35b55606a49201aa25696e',
  output_sha256:'ec9dee7dfb88998ffe8970b6551e734b1e52ba0bc12a14dd182b65e2e2d99abc'});
if (mode !== '--reference-only') {
  const result = spawnSync(mode,[],{env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536});
  if (result.error) throw result.error;
  assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
  assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
  compare(inputs,expected,result.stdout);
}
console.log(JSON.stringify({compared:mode !== '--reference-only',rows:inputs.length,published:published.length,...coverage,
  negativeControls,...hashes,observed:'OpenSSL through Node. The original hashes passwords with bcrypt instead.',
  supplied:'Generated bytes and the published test vectors.'}));
