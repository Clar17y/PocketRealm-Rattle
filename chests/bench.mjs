// Node 24 benchmark worker for encounter chest and conditional grants (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { project } from './game.mjs';

const ROWS = 120_000;
const IN_STRIDE = 12;
const OUT_STRIDE = 14;
const U64_MAX = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node chests/bench.mjs <game|numeric>');
}

const INT_BOUNDS = [
  [0, 1_000_000], // rooms
  [0, 1_000_000], // bonus (also checked <= rooms)
  [0, 1_000],     // elites
  [0, 1_000],     // bosses
  [0, 1],         // signature
  [0, 1],         // eligible
  [0, 1_000],     // count
  [0, 1_000],     // known (also checked <= count)
];

const bitsView = new DataView(new ArrayBuffer(8));

function parse() {
  const inputs = new Float64Array(ROWS * IN_STRIDE);
  const data = readFileSync('rewards.in');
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
      if (n > U64_MAX) throw Error('Draw bits overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, false);
    const value = bitsView.getFloat64(0, false);
    if (!Number.isFinite(value) || value < 0 || value >= 1) {
      throw Error(`Draw out of [0, 1) domain: ${value}`);
    }
    return value;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * IN_STRIDE;
    for (let f = 0; f < 8; ++f) {
      const value = uint32(9);
      const [min, max] = INT_BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      inputs[base + f] = value;
    }
    if (inputs[base + 1] > inputs[base]) {
      throw Error(`Bonus exceeds rooms on row ${i + 1}`);
    }
    if (inputs[base + 7] > inputs[base + 6]) {
      throw Error(`Known exceeds count on row ${i + 1}`);
    }
    inputs[base + 8] = drawBits(9);
    inputs[base + 9] = drawBits(9);
    inputs[base + 10] = drawBits(9);
    inputs[base + 11] = drawBits(10);
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function runGame(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const res = project(
      inputs[b],
      inputs[b + 1],
      inputs[b + 2],
      inputs[b + 3],
      inputs[b + 4],
      inputs[b + 5],
      inputs[b + 6],
      inputs[b + 7],
      inputs[b + 8],
      inputs[b + 9],
      inputs[b + 10],
      inputs[b + 11],
    );
    const o = i * OUT_STRIDE;
    outputs[o] = res[0];
    outputs[o + 1] = res[1];
    outputs[o + 2] = res[2];
    outputs[o + 3] = res[3];
    outputs[o + 4] = res[4];
    outputs[o + 5] = res[5];
    outputs[o + 6] = res[6];
    outputs[o + 7] = res[7];
    outputs[o + 8] = res[8];
    outputs[o + 9] = res[9];
    outputs[o + 10] = res[10];
    outputs[o + 11] = res[11];
    outputs[o + 12] = res[12];
    outputs[o + 13] = res[13];
  }
}

function runNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const rooms = inputs[b];
    const bonus = inputs[b + 1];
    const elites = inputs[b + 2];
    const bosses = inputs[b + 3];
    const signature = inputs[b + 4];
    const eligible = inputs[b + 5];
    const count = inputs[b + 6];
    const known = inputs[b + 7];
    const material = inputs[b + 8];
    const recipe = inputs[b + 9];
    const advanced = inputs[b + 10];
    const pick = inputs[b + 11];

    let tier;
    let minRoll;
    let options;
    let baseRecipe;
    let baseAdvanced;
    if (rooms <= 1) {
      tier = 0;
      minRoll = 1;
      options = 2;
      baseRecipe = 0.004;
      baseAdvanced = 0.01;
    } else if (rooms === 2) {
      tier = 1;
      minRoll = 2;
      options = 3;
      baseRecipe = 0.015;
      baseAdvanced = 0.03;
    } else if (rooms === 3) {
      tier = 2;
      minRoll = 3;
      options = 4;
      baseRecipe = 0.04;
      baseAdvanced = 0.08;
    } else {
      tier = 3;
      minRoll = 5;
      options = 5;
      baseRecipe = 0.06;
      baseAdvanced = 0.12;
    }

    const rolled = Math.floor(material * options) + minRoll;
    const factor = 1 + (rooms ? bonus / rooms : 0) * 0.5;
    const base = Math.ceil(rolled * factor);
    const reported = Math.ceil(rolled * (factor + (elites * 0.2 + bosses * 0.5)));
    const extra = eligible ? Math.max(0, reported - base) : 0;
    const signatures = signature ? 1 + elites + 2 * bosses : 0;
    const recipeChance = baseRecipe * factor;
    const advancedChance = baseAdvanced * factor;
    const passed = recipe < recipeChance;
    const unlocked = passed && known < count;
    const grant = unlocked ? 1 : advanced < advancedChance && count ? 2 : 0;
    const picked = unlocked
      ? 1 + known + Math.floor(pick * (count - known))
      : grant
        ? 1 + Math.floor(pick * count)
        : 0;

    const o = i * OUT_STRIDE;
    outputs[o] = tier;
    outputs[o + 1] = rolled;
    outputs[o + 2] = factor;
    outputs[o + 3] = base;
    outputs[o + 4] = reported;
    outputs[o + 5] = extra;
    outputs[o + 6] = signatures;
    outputs[o + 7] = recipeChance;
    outputs[o + 8] = advancedChance;
    outputs[o + 9] = passed ? 1 : 0;
    outputs[o + 10] = unlocked ? 1 : 0;
    outputs[o + 11] = grant;
    outputs[o + 12] = picked;
    outputs[o + 13] = unlocked ? 123 : grant ? 1245 : 124;
  }
}

function f64Checksum(val) {
  bitsView.setFloat64(0, val, false);
  return (bitsView.getUint32(0, false) ^ bitsView.getUint32(4, false)) >>> 0;
}

function checksum(outputs) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    sum +=
      outputs[o] +
      outputs[o + 1] +
      f64Checksum(outputs[o + 2]) +
      outputs[o + 3] +
      outputs[o + 4] +
      outputs[o + 5] +
      outputs[o + 6] +
      f64Checksum(outputs[o + 7]) +
      f64Checksum(outputs[o + 8]) +
      outputs[o + 9] +
      outputs[o + 10] +
      outputs[o + 11] +
      outputs[o + 12] +
      outputs[o + 13];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function f64Bits(val) {
  bitsView.setFloat64(0, val, false);
  return bitsView.getBigUint64(0, false);
}

function dump(outputs) {
  const fd = openSync('rewards.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
        outputs[o + 1] + '\t' +
        f64Bits(outputs[o + 2]) + '\t' +
        outputs[o + 3] + '\t' +
        outputs[o + 4] + '\t' +
        outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' +
        f64Bits(outputs[o + 7]) + '\t' +
        f64Bits(outputs[o + 8]) + '\t' +
        outputs[o + 9] + '\t' +
        outputs[o + 10] + '\t' +
        outputs[o + 11] + '\t' +
        outputs[o + 12] + '\t' +
        outputs[o + 13] + '\n';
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
