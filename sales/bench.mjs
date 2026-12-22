// Node 24 benchmark worker for the bounded sale transition (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { quote } from './game.mjs';

const ROWS = 181_926;
const IN_STRIDE = 12;
const OUT_STRIDE = 7;
const INT_MAX = 2_147_483_647;
const MAX_GOLD = 1_000_000_000_000_000;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node sales/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [0, 1],         // owned
  [0, 1],         // equipped
  [0, 1],         // stashed
  [0, 1],         // bound
  [0, 1_000_000], // base
  [0, 4],         // rank
  [0, 65_536],    // current
  [0, 65_535],    // maximum
  [1, 1_000_000], // stock
  [0, 1_000_001], // quantity
  [0, 1],         // whole
  [0, MAX_GOLD],  // gold
];

function parse() {
  const inputs = new Float64Array(ROWS * IN_STRIDE);
  const data = readFileSync('sale.in');
  let at = 0;

  function integer(delimiter) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_GOLD) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (integer(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * IN_STRIDE;
    for (let f = 0; f < IN_STRIDE; ++f) {
      const value = integer(f + 1 === IN_STRIDE ? 10 : 9);
      const [min, max] = BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      inputs[base + f] = value;
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function numericQuote(base, rank, current, maximum) {
  if (base === 0) return 0;
  const scaled = base * (1 << rank);
  if (current * 2 < maximum) {
    const ratio = current / maximum;
    const truncated = Math.trunc(scaled * ratio);
    return truncated > 1 ? truncated : 1;
  }
  return scaled;
}

function runBatch(inputs, outputs, priceFn) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const owned = inputs[b];
    const equipped = inputs[b + 1];
    const stashed = inputs[b + 2];
    const bound = inputs[b + 3];
    const base = inputs[b + 4];
    const rank = inputs[b + 5];
    const current = inputs[b + 6];
    const maximum = inputs[b + 7];
    const stock = inputs[b + 8];
    const quantity = inputs[b + 9];
    const whole = inputs[b + 10];
    const gold = inputs[b + 11];

    const effective = whole !== 0 ? stock : quantity;
    let status = 0;
    if (owned === 0) status = 1;
    else if (equipped !== 0) status = 2;
    else if (stashed !== 0) status = 3;
    else if (bound !== 0) status = 4;
    else if (base === 0) status = 5;
    else if (effective === 0 || effective > stock) status = 6;

    let sold = 0;
    let remaining = stock;
    let earned = 0;
    let goldAfter = gold;
    let action = 0;

    if (status === 0) {
      const unitPrice = priceFn(base, rank, current, maximum);
      sold = effective;
      remaining = stock - effective;
      earned = sold * unitPrice;
      goldAfter = gold + earned;
      action = remaining > 0 ? 1 : 2;
    }

    const fits = goldAfter <= INT_MAX ? 1 : 0;
    const o = i * OUT_STRIDE;
    outputs[o] = status;
    outputs[o + 1] = sold;
    outputs[o + 2] = remaining;
    outputs[o + 3] = earned;
    outputs[o + 4] = goldAfter;
    outputs[o + 5] = action;
    outputs[o + 6] = fits;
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
  const fd = openSync('sale.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' + outputs[o + 4] + '\t' + outputs[o + 5] + '\t' +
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

const priceFn = mode === 'game' ? quote : numericQuote;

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
    runBatch(inputs, outputs, priceFn);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
