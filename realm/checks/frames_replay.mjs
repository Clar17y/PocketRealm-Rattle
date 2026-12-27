// Whole-buffer reference for RFC 6455 sections 5 and 7. No incremental state shared with the probe.
import {isUtf8} from 'node:buffer';
import {compare} from './live_compare.mjs';

function frame(op, data, masked = true, key = Buffer.from('37fa213d', 'hex')) {
  const bytes = Buffer.from(data);
  const n = bytes.length;
  const head = Buffer.alloc(n <= 125 ? 2 : n <= 65535 ? 4 : 10);
  head[0] = op;
  head[1] = head.length === 2 ? n : head.length === 4 ? 126 : 127;
  if (head.length === 4) head.writeUInt16BE(n, 2);
  if (head.length === 10) head.writeBigUInt64BE(BigInt(n), 2);
  if (!masked) return Buffer.concat([head, bytes]);
  head[1] |= 128;
  return Buffer.concat([head, key, bytes.map((v, i) => v ^ key[i & 3])]);
}

function read(wire, limit) {
  let out = '', open = 0, size = 0;
  const pieces = [];
  while (wire.length >= 2) {
    const fin = wire[0] >= 128, op = wire[0] & 127, tag = wire[1] & 127;
    if (wire[1] < 128 || ![0, 1, 2, 8, 9, 10].includes(op)) return out + '!1002';
    if (op < 8 ? (!op !== Boolean(open)) : (!fin || tag >= 126 || (op === 8 && tag === 1))) return out + '!1002';
    const h = tag === 127 ? 10 : tag === 126 ? 4 : 2;
    if (wire.length < h) break;
    const n = tag === 127 ? Number(wire.readBigUInt64BE(2)) : tag === 126 ? wire.readUInt16BE(2) : tag;
    if ((h === 10 && (wire[2] >= 128 || n <= 65535)) || (h === 4 && n <= 125)) return out + '!1002';
    if (op < 8 && size + n > limit) return out + '!1009';
    if (wire.length < h + 4 + n) break;
    const data = wire.subarray(h + 4, h + 4 + n).map((b, i) => b ^ wire[h + i % 4]);
    wire = wire.subarray(h + 4 + n);
    if (op === 8 && n) {
      const code = data.readUInt16BE();
      if (!(code >= 1000 && code <= 1014 && ![1004, 1005, 1006].includes(code) || code >= 3000 && code < 5000))
        return out + '!1002';
      if (!isUtf8(data.subarray(2))) return out + '!1007';
    }
    if (op >= 8) {
      out += frame(128 | op, data, false).toString('hex') + '.';
      if (op === 8) break;
    } else {
      open ||= op;
      size += n;
      pieces.push(data);
      if (fin) {
        const all = Buffer.concat(pieces);
        if (open === 1 && !isUtf8(all)) return out + '!1007';
        out += frame(128 | open, all, false).toString('hex') + '.';
        open = size = pieces.length = 0;
      }
    }
  }
  return out;
}

const rows = [];
function test(wire, limit = 1000000, splits = []) {
  const expected = read(wire, limit);
  const parts = [0, ...splits, wire.length];
  rows.push([[limit, ...parts.slice(1).map((end, i) => wire.subarray(parts[i], end).toString('hex'))].join(' '), expected]);
}
for (const mask of ['00000000', 'ffffffff', '00010203', '8055aa01']) {
  test(frame(129, 'split mask', true, Buffer.from(mask, 'hex')), 10, [2, 3, 5, 7, 11]);
}
for (let op = 0; op < 256; ++op) {
  for (const data of [[], [0xff], [3, 232], Buffer.alloc(126)]) test(frame(op, data));
  test(frame(op, 'hi', false));
}
for (const n of [0, 1, 125, 126, 127, 255, 256, 65535, 65536, 1000000, 1000001]) {
  const wire = frame(130, Buffer.alloc(n, 165));
  test(wire, 1000000, [1, 2, 3, 4, 5, 6]);
  if (n) test(wire, n - 1);
}
for (const op of [136, 137, 138]) for (const n of [5, 124, 125]) {
  const text = Buffer.alloc(n, 97);
  if (op === 136) text.writeUInt16BE(1000);
  test(frame(op, text));
}
for (const code of [0, 999, ...Array.from({length: 17}, (_, i) => 1000 + i), 2999, 3000, 4999, 5000, 65535]) {
  for (const reason of [[], [255], [0xc2, 0xab]]) test(frame(136, [code >> 8, code & 255, ...reason]));
}
for (const bad of ['81fe0000', '81ff000000000000ffff', '81ff8000000000000000', '81ff7fffffffffffffff']) {
  test(Buffer.from(bad, 'hex'));
}
for (const end of [frame(128, [0x82, 0xac]), frame(129, 'x'), frame(128, []), frame(136, [])]) {
  const wire = Buffer.concat([frame(1, [0xe2]), frame(137, 'hi'), frame(0, []), frame(138, []), end, frame(129, 'ok')]);
  for (let i = 0; i <= wire.length; ++i) {
    test(wire, 3, [i]);
    test(wire.subarray(0, i), 2);
  }
}
compare(rows);
