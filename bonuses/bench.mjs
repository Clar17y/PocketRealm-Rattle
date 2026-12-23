// Node 24 benchmark worker for equipment bonus selection and accumulation (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { project, replay } from './game.mjs';

const ROWS = 100_000;
const HEADER_STRIDE = 4;
const BASE_STRIDE = 10;
const DRAW_STRIDE = 8;
const OUT_STRIDE = 24;
const MAX_DRAW_BITS = 4607182418800017407n;
const MAX_EXPLICIT_DRAW = 0.999999999;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node bonuses/bench.mjs <game|numeric>');
}

const HEADER_BOUNDS = [
  [0, 2],  // kind
  [0, 12], // slot
  [0, 4],  // tier
  [0, 1],  // supplied
];

const STATIC_POOLS = [
  null,                   // 0: dynamic (offensive/defensive + 6,7,8)
  null,                   // 1: dynamic (offensive + 10,11,7,8)
  [4, 9, 6, 5, 8],        // 2: off_hand
  [4, 9, 5, 7, 8],        // 3: head
  [4, 9, 5, 8],           // 4: chest
  [4, 9, 5, 6, 8],        // 5: legs
  [6, 4, 9, 8],           // 6: boots
  [10, 7, 11, 1, 8],      // 7: gloves
  [5, 8, 7],              // 8: neck
  [4, 9, 5, 8, 12],       // 9: belt
  [8, 7, 10, 11, 6],      // 10: ring
  [8, 7, 6, 10, 11, 5],   // 11: charm
  [12, 8],                // 12: backpack
];

const bitsView = new DataView(new ArrayBuffer(8));

function parse() {
  const headers = new Uint32Array(ROWS * HEADER_STRIDE);
  const bases = new Uint32Array(ROWS * BASE_STRIDE);
  const draws = new Float64Array(ROWS * DRAW_STRIDE);
  const data = readFileSync('bonus.in');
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

  function uint64Draw(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > MAX_DRAW_BITS) throw Error('Draw bits out of bounds');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, false);
    return bitsView.getFloat64(0, false);
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const hb = i * HEADER_STRIDE;
    for (let f = 0; f < HEADER_STRIDE; ++f) {
      const value = uint32(9);
      const [min, max] = HEADER_BOUNDS[f];
      if (value < min || value > max) throw Error(`Header field ${f} out of bounds: ${value}`);
      headers[hb + f] = value;
    }
    const bb = i * BASE_STRIDE;
    for (let f = 0; f < BASE_STRIDE; ++f) {
      const value = uint32(9);
      if (value > 1_000_000) throw Error(`Base field ${f} out of bounds: ${value}`);
      bases[bb + f] = value;
    }
    const db = i * DRAW_STRIDE;
    for (let f = 0; f < DRAW_STRIDE; ++f) {
      draws[db + f] = uint64Draw(f + 1 === DRAW_STRIDE ? 10 : 9);
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { headers, bases, draws };
}

function runGame(inputs, outputs) {
  replay((reset, count) => {
    const { headers, bases, draws } = inputs;
    for (let i = 0; i < ROWS; ++i) {
      const hb = i * HEADER_STRIDE;
      const bb = i * BASE_STRIDE;
      const db = i * DRAW_STRIDE;
      const res = project(
        headers[hb],
        headers[hb + 1],
        headers[hb + 2],
        headers[hb + 3],
        bases.subarray(bb, bb + BASE_STRIDE),
        draws.subarray(db, db + DRAW_STRIDE), reset, count,
      );
      const o = i * OUT_STRIDE;
      for (let f = 0; f < OUT_STRIDE; ++f) {
        outputs[o + f] = res[f];
      }
    }
  });
}

const poolBuf = new Uint8Array(7);

function runNumeric(inputs, outputs) {
  const { headers, bases, draws } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const hb = i * HEADER_STRIDE;
    const bb = i * BASE_STRIDE;
    const db = i * DRAW_STRIDE;
    const kind = headers[hb];
    const slot = headers[hb + 1];
    const tier = headers[hb + 2];
    const supplied = headers[hb + 3];

    let width = 0;
    if (kind !== 0) {
      if (slot === 0) {
        if (kind === 1) {
          if (bases[bb] > 0) poolBuf[width++] = 1;
          if (bases[bb + 1] > 0) poolBuf[width++] = 2;
          if (bases[bb + 2] > 0) poolBuf[width++] = 3;
          if (width === 0) {
            poolBuf[0] = 1;
            poolBuf[1] = 2;
            poolBuf[2] = 3;
            width = 3;
          }
        } else {
          if (bases[bb + 3] > 0) poolBuf[width++] = 4;
          if (bases[bb + 4] > 0) poolBuf[width++] = 5;
          if (width === 0) {
            poolBuf[0] = 4;
            poolBuf[1] = 5;
            width = 2;
          }
        }
        poolBuf[width++] = 6;
        poolBuf[width++] = 7;
        poolBuf[width++] = 8;
      } else if (slot === 1) {
        if (bases[bb] > 0) poolBuf[width++] = 1;
        if (bases[bb + 1] > 0) poolBuf[width++] = 2;
        if (bases[bb + 2] > 0) poolBuf[width++] = 3;
        if (width === 0) {
          poolBuf[0] = 1;
          poolBuf[1] = 2;
          poolBuf[2] = 3;
          width = 3;
        }
        poolBuf[width++] = 10;
        poolBuf[width++] = 11;
        poolBuf[width++] = 7;
        poolBuf[width++] = 8;
      } else {
        const sp = STATIC_POOLS[slot];
        width = sp.length;
        for (let k = 0; k < width; ++k) {
          poolBuf[k] = sp[k];
        }
      }
    }

    let code = 0;
    for (let k = width - 1; k >= 0; --k) {
      code = code * 16 + poolBuf[k];
    }

    const n = width > 0 ? tier : 0;
    const used = supplied !== 0 ? 0 : 2 * n;

    const o = i * OUT_STRIDE;
    outputs[o] = code;
    outputs[o + 1] = width;
    outputs[o + 2] = n;
    outputs[o + 3] = used;
    for (let f = 4; f < OUT_STRIDE; ++f) {
      outputs[o + f] = 0;
    }

    for (let p = 0; p < n; ++p) {
      let statDraw = draws[db + 2 * p];
      let amtDraw = draws[db + 2 * p + 1];
      if (supplied !== 0) {
        if (statDraw > MAX_EXPLICIT_DRAW) statDraw = MAX_EXPLICIT_DRAW;
        if (amtDraw > MAX_EXPLICIT_DRAW) amtDraw = MAX_EXPLICIT_DRAW;
      }
      const key = poolBuf[Math.floor(statDraw * width)];
      let value;
      if (key === 10) {
        const pct = 0.03 + amtDraw * (0.05 - 0.03);
        value = Math.round(pct * 100) / 100;
      } else if (key === 11) {
        const pct = 0.10 + amtDraw * (0.20 - 0.10);
        value = Math.round(pct * 100) / 100;
      } else {
        const pct = 0.10 + amtDraw * (0.30 - 0.10);
        const statBase = bases[bb + (key <= 9 ? key - 1 : 9)];
        const rounded = Math.round(statBase * pct);
        value = rounded > 1 ? rounded : 1;
      }
      outputs[o + 4 + 2 * p] = key;
      outputs[o + 5 + 2 * p] = value;
      outputs[o + 11 + key] += value;
    }
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    const u = o * 2;
    let rowSum = outputs[o] + outputs[o + 1] + outputs[o + 2] + outputs[o + 3] +
      outputs[o + 4] + outputs[o + 6] + outputs[o + 8] + outputs[o + 10];
    rowSum += (outputU32[u + 10] ^ outputU32[u + 11]) >>> 0;
    rowSum += (outputU32[u + 14] ^ outputU32[u + 15]) >>> 0;
    rowSum += (outputU32[u + 18] ^ outputU32[u + 19]) >>> 0;
    rowSum += (outputU32[u + 22] ^ outputU32[u + 23]) >>> 0;
    for (let f = 12; f < 24; ++f) {
      rowSum += (outputU32[u + 2 * f] ^ outputU32[u + 2 * f + 1]) >>> 0;
    }
    sum += rowSum;
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('bonus.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' + outputs[o + 3] + '\t' +
        outputs[o + 4] + '\t' + outputU64[o + 5] + '\t' +
        outputs[o + 6] + '\t' + outputU64[o + 7] + '\t' +
        outputs[o + 8] + '\t' + outputU64[o + 9] + '\t' +
        outputs[o + 10] + '\t' + outputU64[o + 11] + '\t' +
        outputU64[o + 12] + '\t' + outputU64[o + 13] + '\t' + outputU64[o + 14] + '\t' +
        outputU64[o + 15] + '\t' + outputU64[o + 16] + '\t' + outputU64[o + 17] + '\t' +
        outputU64[o + 18] + '\t' + outputU64[o + 19] + '\t' + outputU64[o + 20] + '\t' +
        outputU64[o + 21] + '\t' + outputU64[o + 22] + '\t' + outputU64[o + 23] + '\n';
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
const inputs = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Float64Array(ROWS * OUT_STRIDE).fill(-1);
const outputU32 = new Uint32Array(outputs.buffer, outputs.byteOffset, outputs.length * 2);
const outputU64 = new BigUint64Array(outputs.buffer, outputs.byteOffset, outputs.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inputs, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs, outputU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, outputU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
