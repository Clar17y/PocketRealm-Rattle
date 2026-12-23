// Node 24 benchmark worker for crafting crit + rarity bonus chain (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { chain, input, replay } from './game.mjs';

const ROWS = 100_000;
const HEADER_STRIDE = 2;
const BASE_STRIDE = 10;
const ROLL_STRIDE = 4;
const DRAW_STRIDE = 9;
const OUT_STRIDE = 22;
const MAX_DRAW_BITS = 4607182418800017407n;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node craft/bench.mjs <game|numeric>');
}

const HEADER_BOUNDS = [
  [0, 2],  // kind
  [0, 12], // slot
];

const ROLL_BOUNDS = [
  [0, 100],       // skill
  [0, 100],       // need
  [0, 1_000_000], // luck
  [0, 1],         // champion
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
  const rolls = new Uint32Array(ROWS * ROLL_STRIDE);
  const draws = new Float64Array(ROWS * DRAW_STRIDE);
  const data = readFileSync('chain.in');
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
    const rb = i * ROLL_STRIDE;
    for (let f = 0; f < ROLL_STRIDE; ++f) {
      const value = uint32(9);
      const [min, max] = ROLL_BOUNDS[f];
      if (value < min || value > max) throw Error(`Roll field ${f} out of bounds: ${value}`);
      rolls[rb + f] = value;
    }
    const db = i * DRAW_STRIDE;
    for (let f = 0; f < DRAW_STRIDE; ++f) {
      draws[db + f] = uint64Draw(f + 1 === DRAW_STRIDE ? 10 : 9);
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { headers, bases, rolls, draws };
}

function prepareGame(inputs) {
  const { headers, bases, rolls, draws } = inputs;
  const gameInputs = new Array(ROWS);
  const tapes = new Array(ROWS);
  for (let i = 0; i < ROWS; ++i) {
    const hb = i * HEADER_STRIDE;
    const bb = i * BASE_STRIDE;
    const rb = i * ROLL_STRIDE;
    const db = i * DRAW_STRIDE;
    gameInputs[i] = input(
      headers[hb],
      headers[hb + 1],
      bases.subarray(bb, bb + BASE_STRIDE),
      rolls[rb],
      rolls[rb + 1],
      rolls[rb + 2],
      rolls[rb + 3],
    );
    tapes[i] = draws.subarray(db, db + DRAW_STRIDE);
  }
  return { gameInputs, tapes };
}

function runGame(prepared, outputs) {
  const { gameInputs, tapes } = prepared;
  replay((reset, count) => {
    for (let i = 0; i < ROWS; ++i) {
      chain(gameInputs[i], tapes[i], reset, count, outputs, i * OUT_STRIDE);
    }
  });
}

const poolBuf = new Uint8Array(7);

function fillPool(kind, slot, bases, bb) {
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
  return width;
}

function rollAmount(key, amtDraw, bases, bb) {
  if (key === 10) {
    const pct = 0.03 + amtDraw * (0.05 - 0.03);
    return Math.round(pct * 100) / 100;
  }
  if (key === 11) {
    const pct = 0.10 + amtDraw * (0.20 - 0.10);
    return Math.round(pct * 100) / 100;
  }
  const pct = 0.10 + amtDraw * (0.30 - 0.10);
  const statBase = bases[bb + (key <= 9 ? key - 1 : 9)];
  const rounded = Math.round(statBase * pct);
  return rounded > 1 ? rounded : 1;
}

function runNumeric(inputs, outputs) {
  const { headers, bases, rolls, draws } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const hb = i * HEADER_STRIDE;
    const bb = i * BASE_STRIDE;
    const rb = i * ROLL_STRIDE;
    const db = i * DRAW_STRIDE;

    const kind = headers[hb];
    const slot = headers[hb + 1];
    const skill = rolls[rb];
    const need = rolls[rb + 1];
    const luck = rolls[rb + 2];
    const champion = rolls[rb + 3];
    const factor = champion !== 0 ? 1.1 : 1;

    const delta = skill - need;
    const preCrit = Math.max(0.01, Math.min(0.5, (0.05 + delta * 0.01) + luck * 0.002));
    const preRare = Math.max(0, Math.min(0.04, (0.005 + delta * 0.001) + luck * 0.0005));
    const preEpic = Math.max(0, Math.min(0.004, (0.0005 + delta * 0.0001) + luck * 0.00005));

    const finalCrit = Math.max(0.01, Math.min(0.5, preCrit * factor));
    const finalRare = Math.max(0, Math.min(0.04, preRare * factor));
    const finalEpic = Math.max(0, Math.min(0.004, preEpic * factor));

    const width = fillPool(kind, slot, bases, bb);

    let tier = 0;
    let isCrit = 0;
    let initKey = 0;
    let initAmt = 0;
    let initialDraws = 0;
    let totalDraws = 0;

    if (width > 0) {
      const critDraw = draws[db];
      if (critDraw < finalCrit) {
        isCrit = 1;
        if (critDraw < finalEpic) tier = 3;
        else if (critDraw < finalRare) tier = 2;
        else tier = 1;
        initKey = poolBuf[Math.floor(draws[db + 1] * width)];
        initAmt = rollAmount(initKey, draws[db + 2], bases, bb);
        initialDraws = 3;
        totalDraws = 3 + 2 * tier;
      } else {
        initialDraws = 1;
        totalDraws = 1;
      }
    }

    const o = i * OUT_STRIDE;
    outputs[o] = tier;
    outputs[o + 1] = isCrit;
    outputs[o + 2] = finalCrit;
    outputs[o + 3] = finalRare;
    outputs[o + 4] = finalEpic;
    outputs[o + 5] = initKey;
    outputs[o + 6] = initAmt;
    outputs[o + 7] = initialDraws;
    outputs[o + 8] = totalDraws;
    outputs[o + 9] = tier;
    for (let k = 10; k < OUT_STRIDE; ++k) {
      outputs[o + k] = 0;
    }

    for (let p = 0; p < tier; ++p) {
      const key = poolBuf[Math.floor(draws[db + 3 + 2 * p] * width)];
      const value = rollAmount(key, draws[db + 3 + 2 * p + 1], bases, bb);
      outputs[o + 9 + key] += value;
    }
  }
}

function xorBits(outputU32, index) {
  const u = index * 2;
  return (outputU32[u] ^ outputU32[u + 1]) >>> 0;
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    let rowSum =
      outputs[o] +
      outputs[o + 1] +
      xorBits(outputU32, o + 2) +
      xorBits(outputU32, o + 3) +
      xorBits(outputU32, o + 4) +
      outputs[o + 5] +
      xorBits(outputU32, o + 6) +
      outputs[o + 7] +
      outputs[o + 8] +
      outputs[o + 9];
    for (let f = 10; f < OUT_STRIDE; ++f) {
      rowSum += xorBits(outputU32, o + f);
    }
    sum += rowSum;
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('chain.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' +
        outputU64[o + 2] + '\t' + outputU64[o + 3] + '\t' + outputU64[o + 4] + '\t' +
        outputs[o + 5] + '\t' + outputU64[o + 6] + '\t' +
        outputs[o + 7] + '\t' + outputs[o + 8] + '\t' + outputs[o + 9] + '\t' +
        outputU64[o + 10] + '\t' + outputU64[o + 11] + '\t' + outputU64[o + 12] + '\t' +
        outputU64[o + 13] + '\t' + outputU64[o + 14] + '\t' + outputU64[o + 15] + '\t' +
        outputU64[o + 16] + '\t' + outputU64[o + 17] + '\t' + outputU64[o + 18] + '\t' +
        outputU64[o + 19] + '\t' + outputU64[o + 20] + '\t' + outputU64[o + 21] + '\n';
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
const batchData = mode === 'game' ? prepareGame(inputs) : inputs;
const runBatch = mode === 'game' ? runGame : runNumeric;
const outputs = new Float64Array(ROWS * OUT_STRIDE).fill(-1);
const outputU32 = new Uint32Array(outputs.buffer, outputs.byteOffset, outputs.length * 2);
const outputU64 = new BigUint64Array(outputs.buffer, outputs.byteOffset, outputs.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(batchData, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs, outputU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, outputU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
