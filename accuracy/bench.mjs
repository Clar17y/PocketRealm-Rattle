// Node 24 benchmark worker for the bounded hit projection (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { resolve } from './game.mjs';

const ROWS = 200_000;
const IN_STRIDE = 3;
const OUT_STRIDE = 4;
const U64_MAX = 0xffff_ffff_ffff_ffffn;
const MAX_SCORE = 1_000_000;
const MAX_ROLL = 2;

const MIN_CHANCE = new Float64Array([0.10, 0.25, 0.20, 0.35]);
const MAX_CHANCE = new Float64Array([0.95, 0.95, 0.95, 0.98]);
const BIAS = new Float64Array([5, 3, 3, 4]);
const EXPONENT = new Float64Array([2.4, 1.5, 1.8, 1.35]);

const modeArg = process.argv[2];
if ((modeArg !== 'game' && modeArg !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node accuracy/bench.mjs <game|numeric>');
}

function parse() {
  const modes = new Uint8Array(ROWS);
  const scores = new Float64Array(ROWS * IN_STRIDE);
  const bitsView = new DataView(new ArrayBuffer(8));
  const data = readFileSync('hit.in');
  let at = 0;

  function uint32(delimiter, max) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > max) throw Error('Integer out of bounds in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function float64Bits(delimiter, min, max) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > U64_MAX) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, true);
    const val = bitsView.getFloat64(0, true);
    if (!Number.isFinite(val) || val < min || val > max) {
      throw Error(`Float out of bounds: ${val}`);
    }
    return val;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9, ROWS) !== i + 1) throw Error('Invalid row ID');
    modes[i] = uint32(9, 3);
    const b = i * IN_STRIDE;
    scores[b] = float64Bits(9, -MAX_SCORE, MAX_SCORE);
    scores[b + 1] = float64Bits(9, -MAX_SCORE, MAX_SCORE);
    scores[b + 2] = float64Bits(10, -MAX_ROLL, MAX_ROLL);
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { modes, scores };
}

function runGame(inputs, outputs) {
  const { modes, scores } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const res = resolve(modes[i], scores[b], scores[b + 1], scores[b + 2]);
    const o = i * OUT_STRIDE;
    outputs[o] = res.hitScore;
    outputs[o + 1] = res.avoidScore;
    outputs[o + 2] = res.hitRollValue;
    outputs[o + 3] = res.didHit ? 1 : 0;
  }
}

function runNumeric(inputs, outputs) {
  const { modes, scores } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const m = modes[i];
    const b = i * IN_STRIDE;
    const h = scores[b];
    const a = scores[b + 1];
    const roll = scores[b + 2];

    const safeHit = h >= 1 ? h : 1;
    const safeAvoid = a > 0 ? a : 0;
    const clampedRoll = roll <= 0 ? 0 : roll >= 1 ? 1 : roll;

    const ratio = (safeAvoid + BIAS[m]) / safeHit;
    const power = ratio ** EXPONENT[m];
    const normalized = 1 / (1 + power);
    const maxClamped = normalized < MAX_CHANCE[m] ? normalized : MAX_CHANCE[m];
    const hitChance = maxClamped > MIN_CHANCE[m] ? maxClamped : MIN_CHANCE[m];
    const didHit = clampedRoll < hitChance ? 1 : 0;

    const o = i * OUT_STRIDE;
    outputs[o] = safeHit;
    outputs[o + 1] = safeAvoid;
    outputs[o + 2] = clampedRoll;
    outputs[o + 3] = didHit;
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    const u = o * 2;
    const hitXor = (outputU32[u] ^ outputU32[u + 1]) >>> 0;
    const avoidXor = (outputU32[u + 2] ^ outputU32[u + 3]) >>> 0;
    const rollXor = (outputU32[u + 4] ^ outputU32[u + 5]) >>> 0;
    sum += hitXor + avoidXor + rollXor + outputs[o + 3];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('hit.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputU64[o] + '\t' +
        outputU64[o + 1] + '\t' +
        outputU64[o + 2] + '\t' +
        outputs[o + 3] + '\n';
      if (text.length >= 65536 || i + 1 === ROWS) {
        if (writeSync(fd, text) !== text.length) throw Error('Short write');
        text = '';
      }
    }
  } finally {
    closeSync(fd);
  }
}

const runBatch = modeArg === 'game' ? runGame : runNumeric;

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
