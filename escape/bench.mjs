// Node 24 benchmark worker for PvE player defeat outcomes and debit traces (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { flee, outcomes } from './game.mjs';

const ROWS = 200_000;
const INT_IN_STRIDE = 4;
const OUT_STRIDE = 7;
const MAX_DRAW_BITS = 4_607_182_418_800_017_407n;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node escape/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [0, 1_000_000],     // evasion
  [0, 1_000_000],     // level
  [1, 1_000_000],     // max_hp
  [0, 2_147_483_647], // gold
];

function parse() {
  const intInputs = new Uint32Array(ROWS * INT_IN_STRIDE);
  const rolls = new Float64Array(ROWS);
  const view = new DataView(new ArrayBuffer(8));
  const data = readFileSync('defeat.in');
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
      if (n > MAX_DRAW_BITS) throw Error('Draw bits out of bounds');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * INT_IN_STRIDE;
    for (let f = 0; f < INT_IN_STRIDE; ++f) {
      const value = uint32(9);
      const [min, max] = BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      intInputs[base + f] = value;
    }
    const bits = uint64(10);
    view.setBigUint64(0, bits, false);
    rolls[i] = view.getFloat64(0, false);
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { intInputs, rolls };
}

function runGame(inputs, outputs) {
  const { intInputs, rolls } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const b = i * INT_IN_STRIDE;
    const evasionLevel = intInputs[b];
    const mobLevel = intInputs[b + 1];
    const maxHp = intInputs[b + 2];
    const currentGold = intInputs[b + 3];
    const roll = rolls[i];

    const chance = flee.calculateFleeChance(evasionLevel, mobLevel);
    const res = flee.calculateFleeResult({ evasionLevel, mobLevel, maxHp, currentGold }, roll);
    const code = outcomes.indexOf(res.outcome);
    const hp = res.remainingHp;
    const cost = res.recoveryCost ?? 0;
    const lost = res.goldLost;
    const remaining = currentGold - lost;
    const trace = (lost > 0 ? 123 : 12) * (code === 0 ? 1000 : 10) + (code === 0 ? 567 : 4);

    const o = i * OUT_STRIDE;
    outputs[o] = chance;
    outputs[o + 1] = code;
    outputs[o + 2] = hp;
    outputs[o + 3] = cost;
    outputs[o + 4] = lost;
    outputs[o + 5] = remaining;
    outputs[o + 6] = trace;
  }
}

function runNumeric(inputs, outputs) {
  const { intInputs, rolls } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const b = i * INT_IN_STRIDE;
    const evasion = intInputs[b];
    const level = intInputs[b + 1];
    const maxHp = intInputs[b + 2];
    const gold = intInputs[b + 3];
    const roll = rolls[i];

    const levelDiff = evasion - level;
    const rawChance = 0.5 + levelDiff * 0.03;
    const chance = Math.max(0.05, Math.min(0.95, rawChance));

    let code;
    let hp;
    let cost;
    let goldLossPercent;
    if (roll >= chance) {
      code = 0;
      hp = 0;
      cost = maxHp;
      goldLossPercent = 0.3;
    } else {
      const normalizedRoll = roll / chance;
      if (normalizedRoll >= 0.8) {
        code = 2;
        hp = Math.max(1, Math.floor(maxHp * 0.15));
        cost = 0;
        goldLossPercent = 0.05;
      } else {
        code = 1;
        hp = 1;
        cost = 0;
        goldLossPercent = 0.15;
      }
    }

    const lost = Math.floor(gold * goldLossPercent);
    const remaining = gold - lost;
    const trace = (lost > 0 ? 123 : 12) * (code === 0 ? 1000 : 10) + (code === 0 ? 567 : 4);

    const o = i * OUT_STRIDE;
    outputs[o] = chance;
    outputs[o + 1] = code;
    outputs[o + 2] = hp;
    outputs[o + 3] = cost;
    outputs[o + 4] = lost;
    outputs[o + 5] = remaining;
    outputs[o + 6] = trace;
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    const u = o * 2;
    const chanceXor = (outputU32[u] ^ outputU32[u + 1]) >>> 0;
    sum += chanceXor +
      outputs[o + 1] +
      outputs[o + 2] +
      outputs[o + 3] +
      outputs[o + 4] +
      outputs[o + 5] +
      outputs[o + 6];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('defeat.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputU64[o] + '\t' +
        outputs[o + 1] + '\t' +
        outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' +
        outputs[o + 4] + '\t' +
        outputs[o + 5] + '\t' +
        outputs[o + 6] + '\n';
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
