// Node 24 benchmark worker for HP, stamina, and mana rest (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { hp, stamina, mana } from './game.mjs';

const ROWS = 362_994;
const IN_STRIDE = 5;
const OUT_STRIDE = 3;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node resources/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [0, 2],         // kind
  [0, 100],       // level
  [1, 1_000_000], // maximum
  [0, 1_000_000], // current (also checked <= maximum)
  [0, 95_042],    // turns
];

function parse() {
  const inputs = new Uint32Array(ROWS * IN_STRIDE);
  const data = readFileSync('rest.in');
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

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * IN_STRIDE;
    for (let f = 0; f < IN_STRIDE; ++f) {
      const value = uint32(f + 1 === IN_STRIDE ? 10 : 9);
      const [min, max] = BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      inputs[base + f] = value;
    }
    if (inputs[base + 3] > inputs[base + 2]) {
      throw Error(`Current exceeds maximum on row ${i + 1}`);
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function runGame(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const kind = inputs[b];
    const level = inputs[b + 1];
    const maximum = inputs[b + 2];
    const current = inputs[b + 3];
    const turns = inputs[b + 4];

    let used;
    let credit;
    let restored;
    if (kind === 0) {
      const rate = hp.calculateHealPerTurn(level);
      const res = hp.calculateRestHealing(current, maximum, rate, turns);
      used = res.turnsUsed;
      credit = res.healedAmount;
      restored = res.newHp;
    } else if (kind === 1) {
      const rate = stamina.calculateStaminaRestHealPerTurn(level, level, level);
      const res = stamina.calculateStaminaRestHealing(current, maximum, turns, rate);
      used = res.turnsUsed;
      credit = res.healedAmount;
      restored = res.newStamina;
    } else {
      const rate = mana.calculateManaRestHealPerTurn(level);
      const res = mana.calculateManaRestHealing(current, maximum, turns, rate);
      used = res.turnsUsed;
      credit = res.healedAmount;
      restored = res.newMana;
    }

    const o = i * OUT_STRIDE;
    outputs[o] = used;
    outputs[o + 1] = credit;
    outputs[o + 2] = restored;
  }
}

function runNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const kind = inputs[b];
    const level = inputs[b + 1];
    const maximum = inputs[b + 2];
    const current = inputs[b + 3];
    const turns = inputs[b + 4];

    const rate = kind === 0
      ? 2 + level * 0.2
      : kind === 1
        ? 5 + level * 0.3
        : 3 + level * 0.2;

    const needed = maximum - current;
    const maxHealAmount = rate * turns;
    const capped = Math.min(needed, maxHealAmount);
    const actualHealAmount = kind === 0 ? capped : Math.floor(capped);
    const turnsUsed = Math.ceil(actualHealAmount / rate);
    const used = Math.max(turnsUsed, turns > 0 ? 1 : 0);
    const restored = Math.min(current + actualHealAmount, maximum);

    const o = i * OUT_STRIDE;
    outputs[o] = used;
    outputs[o + 1] = actualHealAmount;
    outputs[o + 2] = restored;
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    const u = o * 2;
    const creditXor = (outputU32[u + 2] ^ outputU32[u + 3]) >>> 0;
    const restoredXor = (outputU32[u + 4] ^ outputU32[u + 5]) >>> 0;
    sum += outputs[o] + creditXor + restoredXor;
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('rest.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
        outputU64[o + 1] + '\t' +
        outputU64[o + 2] + '\n';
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
