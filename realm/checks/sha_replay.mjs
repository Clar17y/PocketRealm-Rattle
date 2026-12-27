import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {compare} from './live_compare.mjs';

// FIPS 180-4 section 6.1, using a full message schedule and a single loop over the rounds.
function reference(input) {
  const data = Buffer.from(input);
  const message = Buffer.alloc(64 * Math.ceil((data.length + 9) / 64));
  data.copy(message);
  message[data.length] = 128;
  message.writeBigUInt64BE(8n * BigInt(data.length), message.length - 8);
  const rot = (x, n) => (x << n) | (x >>> (32 - n));
  const h = new Uint32Array([0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0]);
  const w = new Uint32Array(80);
  for (let block = 0; block < message.length; block += 64) {
    for (let t = 0; t < 16; ++t) w[t] = message.readUInt32BE(block + 4 * t);
    for (let t = 16; t < 80; ++t) w[t] = rot(w[t - 3] ^ w[t - 8] ^ w[t - 14] ^ w[t - 16], 1);
    let [a, b, c, d, e] = h;
    for (let t = 0; t < 80; ++t) {
      const f = t < 20 ? (b & c) | (~b & d) : t >= 40 && t < 60 ? (b & c) | (b & d) | (c & d) : b ^ c ^ d;
      const k = [0x5a827999, 0x6ed9eba1, 0x8f1bbcdc, 0xca62c1d6][Math.floor(t / 20)];
      const next = (rot(a, 5) + f + e + k + w[t]) >>> 0;
      [a, b, c, d, e] = [next, a, rot(b, 30), c, d];
    }
    [a, b, c, d, e].forEach((word, i) => { h[i] += word; });
  }
  const out = Buffer.alloc(20);
  h.forEach((word, i) => out.writeUInt32BE(word, i * 4));
  return out;
}

function hash(data, format) {
  const expected = createHash('sha1').update(data).digest(format);
  assert.equal(reference(data).toString(format), expected);
  return expected;
}
const rows = [];
for (let n = 0; n <= 1024; ++n) {
  const data = Buffer.alloc(n);
  for (let i = 0; i < n; ++i) data[i] = (n * 17 + i * 129 + (i >>> 2)) & 255;
  rows.push([data.toString('hex'), hash(data, 'hex')]);
  if (n === 16) for (let j = 0; j < 256; ++j) {
    data[15] = j;
    const key = data.toString('base64');
    rows.push(['key ' + key, hash(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11', 'base64')]);
  }
}
for (const bad of ['', 'x', 'A'.repeat(24), 'A'.repeat(21) + 'B==', '_'.repeat(22) + '==']) rows.push(['key ' + bad, '']);
compare(rows);
