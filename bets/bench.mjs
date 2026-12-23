// Node 24 benchmark worker for raw wheel value validation (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { reason } from './game.mjs';

const ROWS = 120_000;
const MAX_UNITS = 32;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node bets/bench.mjs <game|numeric>');
}

function parse() {
  const kinds = new Uint8Array(ROWS);
  const amounts = new Float64Array(ROWS);
  const texts = new Array(ROWS);
  const data = readFileSync('value.in');
  const dv = new DataView(new ArrayBuffer(8));
  const units = new Uint16Array(MAX_UNITS);
  let at = 0;

  function uint32(delimiter) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > 0xffff_ffff) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function uint64(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > 0xffff_ffff_ffff_ffffn) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const kind = uint32(9);
    if (kind > 9) throw Error(`Kind out of bounds: ${kind}`);
    kinds[i] = kind;

    const rawBits = uint64(9);
    dv.setBigUint64(0, rawBits, true);
    amounts[i] = dv.getFloat64(0, true);

    let len = 0;
    const lenStart = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      len = len * 10 + (data[at++] - 48);
      if (len > MAX_UNITS) throw Error(`Length out of bounds: ${len}`);
    }
    const lenDelim = len === 0 ? 10 : 9;
    if (at === lenStart || at >= data.length || data[at++] !== lenDelim) {
      throw Error('Malformed TSV');
    }
    for (let j = 0; j < len; ++j) {
      const u = uint32(j + 1 === len ? 10 : 9);
      if (u > 0xffff) throw Error(`Code unit out of bounds: ${u}`);
      units[j] = u;
    }
    texts[i] = len === 0 ? '' : String.fromCharCode(...units.subarray(0, len));
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { kinds, amounts, texts };
}

function runGame(inputs, outputs) {
  const { kinds, amounts, texts } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    outputs[i] = reason(kinds[i], texts[i], amounts[i]);
  }
}

function runNumeric(inputs, outputs) {
  const { kinds, amounts, texts } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const amount = amounts[i];
    let res = 0;

    if (!Number.isInteger(amount) || amount < 1) {
      res = 1;
    } else if (amount > 1000) {
      res = 2;
    } else {
      const kind = kinds[i];
      const text = texts[i];
      switch (kind) {
        case 0: {
          const n = parseInt(text, 10);
          if (Number.isNaN(n) || n < 0 || n > 36) {
            res = 3;
          }
          break;
        }
        case 1: {
          const c1 = text.indexOf(',');
          if (c1 < 0 || text.indexOf(',', c1 + 1) >= 0) {
            res = 4;
          } else {
            const a = Number(text.slice(0, c1));
            const b = Number(text.slice(c1 + 1));
            if (Number.isNaN(a) || Number.isNaN(b)) {
              res = 4;
            } else if (!Number.isInteger(a) || !Number.isInteger(b) || a < 0 || a > 36 || b < 0 || b > 36) {
              res = 5;
            } else {
              const lo = a < b ? a : b;
              const hi = a < b ? b : a;
              const adjacent = lo !== hi && (
                lo === 0
                  ? hi <= 3
                  : hi === lo + 3 || (hi === lo + 1 && lo % 3 !== 0)
              );
              if (!adjacent) res = 5;
            }
          }
          break;
        }
        case 2:
        case 3:
        case 4:
        case 5:
          break;
        case 6:
          if (text !== '1-12' && text !== '13-24' && text !== '25-36') res = 6;
          break;
        case 7:
          if (text !== 'col1' && text !== 'col2' && text !== 'col3') res = 7;
          break;
        case 8: {
          const c1 = text.indexOf(',');
          const c2 = c1 >= 0 ? text.indexOf(',', c1 + 1) : -1;
          const c3 = c2 >= 0 ? text.indexOf(',', c2 + 1) : -1;
          if (c3 < 0 || text.indexOf(',', c3 + 1) >= 0) {
            res = 8;
          } else {
            const a = Number(text.slice(0, c1));
            const b = Number(text.slice(c1 + 1, c2));
            const c = Number(text.slice(c2 + 1, c3));
            const d = Number(text.slice(c3 + 1));
            if (Number.isNaN(a) || Number.isNaN(b) || Number.isNaN(c) || Number.isNaN(d)) {
              res = 8;
            } else if (
              !Number.isInteger(a) || !Number.isInteger(b) || !Number.isInteger(c) || !Number.isInteger(d) ||
              a < 0 || a > 36 || b < 0 || b > 36 || c < 0 || c > 36 || d < 0 || d > 36
            ) {
              res = 9;
            } else {
              const minAb = a < b ? a : b;
              const minCd = c < d ? c : d;
              const minV = minAb < minCd ? minAb : minCd;
              const maxAb = a > b ? a : b;
              const maxCd = c > d ? c : d;
              const maxV = maxAb > maxCd ? maxAb : maxCd;
              const validCorner =
                minV >= 1 &&
                minV <= 32 &&
                minV % 3 !== 0 &&
                maxV - minV === 4 &&
                (((1 << (a - minV)) | (1 << (b - minV)) | (1 << (c - minV)) | (1 << (d - minV))) === 27);
              if (!validCorner) res = 9;
            }
          }
          break;
        }
        default:
          res = 10;
          break;
      }
    }
    outputs[i] = res;
  }
}

function checksum(outputs) {
  let sum = 0;
  for (let i = 0; i < outputs.length; ++i) {
    sum += outputs[i];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs) {
  const fd = openSync('value.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      text += (i + 1) + '\t' + outputs[i] + '\n';
      if (text.length >= 65536 || i + 1 === ROWS) {
        if (writeSync(fd, text) !== text.length) throw Error('Short write');
        text = '';
      }
    }
  } finally {
    closeSync(fd);
  }
}

writeSync(1, 'START\n');
const start = hrtime.bigint();
const inputs = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Uint32Array(ROWS).fill(0xffff_ffff);
const runBatch = mode === 'game' ? runGame : runNumeric;
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inputs, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
