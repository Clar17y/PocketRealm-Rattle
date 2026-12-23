// Node 24 benchmark worker for ordered encounter site role assignment (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { assign } from './game.mjs';

const ROWS = 50_000;
const IN_STRIDE = 6;
const OUT_STRIDE = 6;
const MAX_U32 = 0xffff_ffff;
const MAX_U64 = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node roles/bench.mjs <game|numeric>');
}

function parse() {
  const inputs = new Uint32Array(ROWS * IN_STRIDE);
  const draws = new Float64Array(ROWS);
  const view = new DataView(new ArrayBuffer(8));
  const data = readFileSync('site.in');
  let at = 0;

  function uint32(delimiter) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_U32) throw Error('Integer overflow in TSV');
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
      if (n > MAX_U64) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const count = uint32(9);
    if (count > 4) throw Error(`Room count out of bounds: ${count}`);
    const a = uint32(9);
    const b = uint32(9);
    const c = uint32(9);
    const d = uint32(9);
    if (a > 20 || b > 20 || c > 20 || d > 20) throw Error('Room mob count out of bounds');
    if ((count < 1 && a !== 0) || (count < 2 && b !== 0) || (count < 3 && c !== 0) || (count < 4 && d !== 0)) {
      throw Error(`Non-zero padding on row ${i + 1}`);
    }
    const n = a + b + c + d;
    if (n > 20) throw Error(`Total mob count out of bounds: ${n}`);
    const mask = uint32(9);
    if (mask >= (1 << n)) throw Error(`Invalid mask bits on row ${i + 1}`);

    const drawBits = uint64(10);
    view.setBigUint64(0, drawBits);
    const draw = view.getFloat64(0);
    if ((drawBits >> 63n) !== 0n || !Number.isFinite(draw) || draw < 0 || draw >= 1) {
      throw Error(`Invalid draw bits on row ${i + 1}`);
    }

    const base = i * IN_STRIDE;
    inputs[base] = count;
    inputs[base + 1] = a;
    inputs[base + 2] = b;
    inputs[base + 3] = c;
    inputs[base + 4] = d;
    inputs[base + 5] = mask;
    draws[i] = draw;
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { inputs, draws };
}

function popcnt(x) {
  x = x - ((x >>> 1) & 0x55555555);
  x = (x & 0x33333333) + ((x >>> 2) & 0x33333333);
  return (((x + (x >>> 4)) & 0x0f0f0f0f) * 0x01010101) >>> 24;
}

function runGame(inputs, draws, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const res = assign(
      inputs[b],
      inputs[b + 1],
      inputs[b + 2],
      inputs[b + 3],
      inputs[b + 4],
      inputs[b + 5],
      draws[i],
    );
    const o = i * OUT_STRIDE;
    outputs[o] = res[0];
    outputs[o + 1] = res[1];
    outputs[o + 2] = res[2];
    outputs[o + 3] = res[3];
    outputs[o + 4] = res[4];
    outputs[o + 5] = res[5];
  }
}

function runNumeric(inputs, draws, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const count = inputs[b];
    const r0 = inputs[b + 1];
    const r1 = inputs[b + 2];
    const r2 = inputs[b + 3];
    const r3 = inputs[b + 4];
    const mask = inputs[b + 5];
    const draw = draws[i];

    const n = r0 + r1 + r2 + r3;
    const finalSize = count === 0 ? 0 : count === 1 ? r0 : count === 2 ? r1 : count === 3 ? r2 : r3;
    const earlySize = n - finalSize;
    const earlyFull = (1 << earlySize) - 1;

    let earlyBits = mask & earlyFull;
    let finalBits = mask >>> earlySize;
    let used = n;
    let bosses = 0;
    let earlyCnt = popcnt(earlyBits);
    let finalCnt = popcnt(finalBits);

    if (count >= 3 && n > 0) {
      used = n + 1;
      const hasBoss = finalSize >= 2 && draw < 0.35;
      let finalAvail = finalSize;
      if (hasBoss) {
        bosses = 1 << (n - 1);
        finalAvail = finalSize - 1;
        finalBits &= ~(1 << finalAvail);
        finalCnt = popcnt(finalBits);
      }

      if (finalSize > 0) {
        if (finalCnt === 0) {
          finalBits |= 1 << (finalAvail - 1);
          finalCnt = 1;
          if (!hasBoss && earlyCnt === 1) {
            earlyBits = 0;
            earlyCnt = 0;
          }
        }
      } else {
        const earlyTrash = earlyFull & ~earlyBits;
        if (earlyTrash !== 0) {
          earlyBits |= 1 << (31 - Math.clz32(earlyTrash));
          earlyCnt++;
        }
      }

      let finalTrash = ((1 << finalAvail) - 1) & ~finalBits;
      if (count === 4) {
        const avail = earlySize + finalAvail;
        const target = avail < 2 ? avail : 2;
        let total = earlyCnt + finalCnt;
        while (total < target) {
          if (finalTrash !== 0) {
            const bit = 1 << (31 - Math.clz32(finalTrash));
            finalBits |= bit;
            finalTrash &= ~bit;
            finalCnt++;
          } else {
            const earlyTrash = earlyFull & ~earlyBits;
            if (earlyTrash !== 0) {
              earlyBits |= 1 << (31 - Math.clz32(earlyTrash));
              earlyCnt++;
            }
          }
          total++;
        }
      }

      while (earlyBits !== 0 && finalTrash !== 0) {
        const eBit = 1 << (31 - Math.clz32(earlyBits));
        const fBit = 1 << (31 - Math.clz32(finalTrash));
        earlyBits &= ~eBit;
        finalBits |= fBit;
        finalTrash &= ~fBit;
        earlyCnt--;
        finalCnt++;
      }
    }

    const o = i * OUT_STRIDE;
    outputs[o] = used;
    outputs[o + 1] = earlyBits | (finalBits << earlySize);
    outputs[o + 2] = bosses;
    outputs[o + 3] = earlyCnt;
    outputs[o + 4] = finalCnt;
    outputs[o + 5] = earlyCnt + finalCnt;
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
  const fd = openSync('site.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
        outputs[o + 1] + '\t' +
        outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' +
        outputs[o + 4] + '\t' +
        outputs[o + 5] + '\n';
      if (text.length >= 65536 || i + 1 === ROWS) {
        if (writeSync(fd, text) !== text.length) throw Error('Short write');
        text = '';
      }
    }
  } finally {
    closeSync(fd);
  }
}

const runBatch = mode === 'game' ? runGame : runNumeric;

writeSync(1, 'START\n');
const start = hrtime.bigint();
const { inputs, draws } = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Uint32Array(ROWS * OUT_STRIDE).fill(1);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inputs, draws, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
