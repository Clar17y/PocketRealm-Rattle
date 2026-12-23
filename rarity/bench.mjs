// Node 24 benchmark worker for the numeric forge transaction projection (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { project } from './game.mjs';

const ROWS = 200_000;
const IN_INT_STRIDE = 7;
const OUT_INT_STRIDE = 11;
const OUT_F64_STRIDE = 2;
const MAX_DRAW_BITS = 4_607_182_418_800_017_407n;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node rarity/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [0, 4],         // k
  [0, 1_000_000], // luck
  [0, 100],       // skill
  [0, 100],       // need
  [0, 1],         // known
  [0, 1_000],     // buff
  [0, 1],         // protected
];

const UPGRADE_COST = [100, 250, 500, 1000, 0];
const REROLL_COST = [0, 75, 150, 300, 600];
const BASE_CHANCE = [0.60, 0.35, 0.15, 0.05, 0.0];

function parse() {
  const inInts = new Uint32Array(ROWS * IN_INT_STRIDE);
  const inDraws = new Float64Array(ROWS);
  const bitsView = new DataView(new ArrayBuffer(8));
  const data = readFileSync('forge.in');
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

  function drawBits(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > MAX_DRAW_BITS) throw Error('drawBits out of bounds');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, false);
    return bitsView.getFloat64(0, false);
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * IN_INT_STRIDE;
    for (let f = 0; f < IN_INT_STRIDE; ++f) {
      const value = uint32(9);
      const [min, max] = BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      inInts[base + f] = value;
    }
    inDraws[i] = drawBits(10);
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { inInts, inDraws };
}

function runGame(inInts, inDraws, outInts, outFloats) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_INT_STRIDE;
    const res = project(
      inInts[b],
      inInts[b + 1],
      inInts[b + 2],
      inInts[b + 3],
      inInts[b + 4],
      inInts[b + 5],
      inInts[b + 6],
      inDraws[i],
    );

    const oi = i * OUT_INT_STRIDE;
    outInts[oi] = res[0];
    outInts[oi + 1] = res[1];
    outInts[oi + 2] = res[2];
    outInts[oi + 3] = res[3];
    outInts[oi + 4] = res[4];
    outInts[oi + 5] = res[7];
    outInts[oi + 6] = res[8];
    outInts[oi + 7] = res[9];
    outInts[oi + 8] = res[10];
    outInts[oi + 9] = res[11];
    outInts[oi + 10] = res[12];

    const of = i * OUT_F64_STRIDE;
    outFloats[of] = res[5];
    outFloats[of + 1] = res[6];
  }
}

function runNumeric(inInts, inDraws, outInts, outFloats) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_INT_STRIDE;
    const k = inInts[b];
    const luck = inInts[b + 1];
    const skill = inInts[b + 2];
    const need = inInts[b + 3];
    const known = inInts[b + 4];
    const buff = inInts[b + 5];
    const protection = inInts[b + 6];
    const draw = inDraws[i];

    const next = k < 4 ? k + 1 : 5;
    const base = UPGRADE_COST[k];
    const reroll = REROLL_COST[k];

    let cost = base;
    if (known !== 0 && base !== 0 && skill > need) {
      const surplus = skill - need;
      cost = surplus >= 5 ? 0 : Math.floor(base * (1 - surplus * 0.20) + 0.000000001);
    }

    const chance = k < 4
      ? Math.min(1, Math.max(0, BASE_CHANCE[k] + Math.min(0.1, luck * 0.001)))
      : 0;
    const adjusted = buff !== 0 ? Math.min(1, chance * (buff / 100)) : chance;

    const code = k === 4 ? 0 : draw < adjusted ? 1 : protection !== 0 ? 2 : 3;
    const after = code === 3 ? 5 : k + (code === 1 ? 1 : 0);
    const sacrifice = code !== 0 ? 1 : 0;
    const draws = code === 1 ? 3 : sacrifice;
    const consumed = code !== 0 ? (buff > 0 ? 1 : 0) + (code === 2 ? 2 : 0) : 0;
    const reported = code === 0 ? 0 : code === 2 ? 2 : buff !== 0 ? 1 : 2 * protection;

    const oi = i * OUT_INT_STRIDE;
    outInts[oi] = k;
    outInts[oi + 1] = next;
    outInts[oi + 2] = base;
    outInts[oi + 3] = reroll;
    outInts[oi + 4] = cost;
    outInts[oi + 5] = code;
    outInts[oi + 6] = after;
    outInts[oi + 7] = sacrifice;
    outInts[oi + 8] = draws;
    outInts[oi + 9] = consumed;
    outInts[oi + 10] = reported;

    const of = i * OUT_F64_STRIDE;
    outFloats[of] = chance;
    outFloats[of + 1] = adjusted;
  }
}

function checksum(outInts, outFloatU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const oi = i * OUT_INT_STRIDE;
    const u = i * OUT_F64_STRIDE * 2;
    const chanceXor = (outFloatU32[u] ^ outFloatU32[u + 1]) >>> 0;
    const adjustedXor = (outFloatU32[u + 2] ^ outFloatU32[u + 3]) >>> 0;
    sum +=
      outInts[oi] +
      outInts[oi + 1] +
      outInts[oi + 2] +
      outInts[oi + 3] +
      outInts[oi + 4] +
      chanceXor +
      adjustedXor +
      outInts[oi + 5] +
      outInts[oi + 6] +
      outInts[oi + 7] +
      outInts[oi + 8] +
      outInts[oi + 9] +
      outInts[oi + 10];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outInts, outFloatU64) {
  const fd = openSync('forge.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const oi = i * OUT_INT_STRIDE;
      const of = i * OUT_F64_STRIDE;
      text += (i + 1) + '\t' +
        outInts[oi] + '\t' +
        outInts[oi + 1] + '\t' +
        outInts[oi + 2] + '\t' +
        outInts[oi + 3] + '\t' +
        outInts[oi + 4] + '\t' +
        outFloatU64[of] + '\t' +
        outFloatU64[of + 1] + '\t' +
        outInts[oi + 5] + '\t' +
        outInts[oi + 6] + '\t' +
        outInts[oi + 7] + '\t' +
        outInts[oi + 8] + '\t' +
        outInts[oi + 9] + '\t' +
        outInts[oi + 10] + '\n';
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
const { inInts, inDraws } = parse();
const parseNs = hrtime.bigint() - start;
const outInts = new Uint32Array(ROWS * OUT_INT_STRIDE).fill(0xffff_ffff);
const outFloats = new Float64Array(ROWS * OUT_F64_STRIDE).fill(-1);
const outFloatU32 = new Uint32Array(outFloats.buffer, outFloats.byteOffset, outFloats.length * 2);
const outFloatU64 = new BigUint64Array(outFloats.buffer, outFloats.byteOffset, outFloats.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inInts, inDraws, outInts, outFloats);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outInts, outFloatU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outInts, outFloatU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
