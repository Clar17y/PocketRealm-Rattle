// Node 24 benchmark worker for combat rolls and damage (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { withRolls } from './game.mjs';

const ROWS = 200_000;
const U32_STRIDE = 5;
const F64_STRIDE = 7;
const OUT_STRIDE = 9;
const MAX_U32_INPUT = 1_000_000;
const MAX_U64 = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node damage/bench.mjs <game|numeric>');
}

const F64_BOUNDS = [
  [-1_000_000, 1_000_000, true], // defence
  [-10, 10, true],               // chance_bonus
  [-10, 10, true],               // crit_damage_bonus
  [0, 1, false],                 // draw_die
  [0, 1, false],                 // draw_init
  [0, 1, false],                 // draw_raw
  [0, 1, false],                 // draw_crit
];

const bitsView = new DataView(new ArrayBuffer(8));

function parse() {
  const u32Inputs = new Uint32Array(ROWS * U32_STRIDE);
  const f64Inputs = new Float64Array(ROWS * F64_STRIDE);
  const data = readFileSync('strike.in');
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

  function float64Bits(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > MAX_U64) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, false);
    return bitsView.getFloat64(0, false);
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const u = i * U32_STRIDE;
    for (let f = 0; f < U32_STRIDE; ++f) {
      const value = uint32(9);
      if (value > MAX_U32_INPUT) throw Error(`Field ${f} out of bounds: ${value}`);
      u32Inputs[u + f] = value;
    }
    if (u32Inputs[u] > u32Inputs[u + 1]) {
      throw Error(`low exceeds high on row ${i + 1}`);
    }

    const fb = i * F64_STRIDE;
    for (let f = 0; f < F64_STRIDE; ++f) {
      const value = float64Bits(f + 1 === F64_STRIDE ? 10 : 9);
      const [min, max, maxInclusive] = F64_BOUNDS[f];
      if (
        !Number.isFinite(value) ||
        value < min ||
        (maxInclusive ? value > max : value >= max)
      ) {
        throw Error(`Float field ${f + U32_STRIDE} out of bounds: ${value}`);
      }
      f64Inputs[fb + f] = value;
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { u32Inputs, f64Inputs };
}

function runGame(u32Inputs, f64Inputs, outputs) {
  withRolls((project) => {
    for (let i = 0; i < ROWS; ++i) {
      const u = i * U32_STRIDE;
      const f = i * F64_STRIDE;
      const res = project(
        u32Inputs[u],
        u32Inputs[u + 1],
        u32Inputs[u + 2],
        u32Inputs[u + 3],
        u32Inputs[u + 4],
        f64Inputs[f],
        f64Inputs[f + 1],
        f64Inputs[f + 2],
        f64Inputs[f + 3],
        f64Inputs[f + 4],
        f64Inputs[f + 5],
        f64Inputs[f + 6],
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
    }
  });
}

function runNumeric(u32Inputs, f64Inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const u = i * U32_STRIDE;
    const low = u32Inputs[u];
    const high = u32Inputs[u + 1];
    const speed = u32Inputs[u + 2];
    const dodge = u32Inputs[u + 3];
    const evasion = u32Inputs[u + 4];

    const f = i * F64_STRIDE;
    const defence = f64Inputs[f];
    const chanceBonus = f64Inputs[f + 1];
    const critDamageBonus = f64Inputs[f + 2];
    const drawDie = f64Inputs[f + 3];
    const drawInit = f64Inputs[f + 4];
    const drawRaw = f64Inputs[f + 5];
    const drawCrit = f64Inputs[f + 6];

    const die = Math.floor(drawDie * 20) + 1;
    const initiative = Math.floor(drawInit * 20) + 1 + speed;
    const raw = Math.floor(drawRaw * (high - low + 1)) + low;
    const critChance = Math.min(Math.max(0.05 + chanceBonus, 0), 1);
    const crit = drawCrit < critChance ? 1 : 0;

    const actualMultiplier = crit !== 0 ? Math.max(0, 1.5 + critDamageBonus) : 1;
    const critRaw = crit !== 0 ? Math.floor(raw * actualMultiplier) : raw;

    const safeDefence = Math.max(0, defence);
    const reduction = safeDefence / (safeDefence + 100);
    const oneMinusReduction = 1 - reduction;

    const avoid = dodge + evasion;
    const normal = Math.max(1, Math.floor(raw * oneMinusReduction));
    const hit = Math.max(1, Math.floor(critRaw * oneMinusReduction));

    const o = i * OUT_STRIDE;
    outputs[o] = die;
    outputs[o + 1] = initiative;
    outputs[o + 2] = raw;
    outputs[o + 3] = crit;
    outputs[o + 4] = actualMultiplier;
    outputs[o + 5] = reduction;
    outputs[o + 6] = avoid;
    outputs[o + 7] = normal;
    outputs[o + 8] = hit;
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    const u = o * 2;
    const multXor = (outputU32[u + 8] ^ outputU32[u + 9]) >>> 0;
    const redXor = (outputU32[u + 10] ^ outputU32[u + 11]) >>> 0;
    sum +=
      outputs[o] +
      outputs[o + 1] +
      outputs[o + 2] +
      outputs[o + 3] +
      multXor +
      redXor +
      outputs[o + 6] +
      outputs[o + 7] +
      outputs[o + 8];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('strike.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
        outputs[o + 1] + '\t' +
        outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' +
        outputU64[o + 4] + '\t' +
        outputU64[o + 5] + '\t' +
        outputs[o + 6] + '\t' +
        outputs[o + 7] + '\t' +
        outputs[o + 8] + '\n';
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
const { u32Inputs, f64Inputs } = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Float64Array(ROWS * OUT_STRIDE).fill(-1);
const outputU32 = new Uint32Array(outputs.buffer, outputs.byteOffset, outputs.length * 2);
const outputU64 = new BigUint64Array(outputs.buffer, outputs.byteOffset, outputs.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(u32Inputs, f64Inputs, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs, outputU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, outputU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
