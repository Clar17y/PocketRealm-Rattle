// Node 24 benchmark worker for resolved event-aware gathering batches (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { project } from './game.mjs';

const ROWS = 160_000;
const IN_STRIDE = 4;
const OUT_STRIDE = 10;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node events/bench.mjs <game|numeric>');
}

function parse() {
  const inputs = new Float64Array(ROWS * IN_STRIDE);
  const data = readFileSync('gather.in');
  const bitsView = new DataView(new ArrayBuffer(8));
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

  function float64Bits(delimiter, minVal, maxVal) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > 0xffff_ffff_ffff_ffffn) throw Error('U64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, true);
    const val = bitsView.getFloat64(0, true);
    if (!Number.isFinite(val) || val < minVal || val > maxVal) {
      throw Error(`Float field out of bounds: ${val}`);
    }
    return val;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const turns = uint32(9);
    if (turns > 95_040) throw Error(`Turns out of bounds: ${turns}`);
    const capacity = uint32(9);
    if (capacity < 1 || capacity > 1_000_000) throw Error(`Capacity out of bounds: ${capacity}`);
    const perAction = float64Bits(9, 0.1, 100_000);
    const event = float64Bits(10, 0.01, 16);

    const b = i * IN_STRIDE;
    inputs[b] = turns;
    inputs[b + 1] = capacity;
    inputs[b + 2] = perAction;
    inputs[b + 3] = event;
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function runGame(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const res = project(inputs[b], inputs[b + 1], inputs[b + 2], inputs[b + 3]);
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
  }
}

function runNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const turns = inputs[b];
    const capacity = inputs[b + 1];
    const perAction = inputs[b + 2];
    const event = inputs[b + 3];

    const cost = event >= 1 ? 30 : Math.ceil(30 / event);
    const actions = Math.min(Math.floor(turns / cost), Math.ceil(capacity / perAction));
    const o = i * OUT_STRIDE;

    if (actions === 0) {
      outputs[o] = cost;
      outputs[o + 1] = 0;
      outputs[o + 2] = 0;
      outputs[o + 3] = 0;
      outputs[o + 4] = 0;
      outputs[o + 5] = 0;
      outputs[o + 6] = 0;
      outputs[o + 7] = capacity;
      outputs[o + 8] = 0;
      outputs[o + 9] = 0;
    } else {
      const unclamped = Math.max(1, Math.floor(actions * perAction));
      const raw = Math.min(capacity, unclamped);
      const quantity = event > 1 ? Math.max(1, Math.floor(raw * event)) : raw;
      outputs[o] = cost;
      outputs[o + 1] = actions;
      outputs[o + 2] = 1;
      outputs[o + 3] = cost * actions;
      outputs[o + 4] = unclamped;
      outputs[o + 5] = raw;
      outputs[o + 6] = quantity;
      outputs[o + 7] = Math.max(0, capacity - quantity);
      outputs[o + 8] = Math.max(0, quantity - capacity);
      outputs[o + 9] = quantity >= capacity ? 1 : 0;
    }
  }
}

function checksum(outputs) {
  let sum = 0;
  for (let i = 0; i < outputs.length; ++i) {
    const v = outputs[i];
    if (!Number.isSafeInteger(v) || v < 0) throw Error(`Field overflow: ${v}`);
    sum += v;
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs) {
  const fd = openSync('gather.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' + outputs[o + 4] + '\t' + outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' + outputs[o + 7] + '\t' + outputs[o + 8] + '\t' +
        outputs[o + 9] + '\n';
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
