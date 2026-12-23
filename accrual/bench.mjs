// Node 24 benchmark worker for uncapped signed millisecond accrual (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { instant, project } from './game.mjs';

const ROWS = 200_000;
const OUT_STRIDE = 3;
const MAX_ELAPSED = 31_536_000_999;
const MAX_U64 = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node accrual/bench.mjs <game|numeric>');
}

const bitsView = new DataView(new ArrayBuffer(8));

function parse() {
  const data = readFileSync('time.in');
  let at = 0;

  function integer(max, delimiter) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > max) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function u64Bits(delimiter) {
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
    const value = bitsView.getFloat64(0, false);
    if (!Number.isFinite(value) || value < 0 || value > 1000) {
      throw Error(`Rate out of bounds: ${value}`);
    }
    return value;
  }

  const dates = mode === 'game' ? new Array(ROWS) : null;
  const backwards = dates ? null : new Uint8Array(ROWS);
  const elapseds = dates ? null : new Float64Array(ROWS);
  const carries = new Uint8Array(ROWS);
  const rates = new Float64Array(ROWS);
  for (let i = 0; i < ROWS; ++i) {
    if (integer(ROWS, 9) !== i + 1) throw Error('Invalid row ID');
    const backward = integer(1, 9);
    const elapsed = integer(MAX_ELAPSED, 9);
    carries[i] = integer(99, 9);
    rates[i] = u64Bits(10);
    if (dates) dates[i] = instant(backward, elapsed);
    else {
      backwards[i] = backward;
      elapseds[i] = elapsed;
    }
  }
  if (at !== data.length) throw Error('Unexpected trailing data');
  return { dates, backwards, elapseds, carries, rates };
}

function runGame(inputs, outputs) {
  const { dates, carries, rates } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const [plus, minus, fraction] = project(dates[i], carries[i], rates[i]);
    const o = i * OUT_STRIDE;
    outputs[o] = plus;
    outputs[o + 1] = minus;
    outputs[o + 2] = fraction;
  }
}

function runNumeric(inputs, outputs) {
  const { backwards, elapseds, carries, rates } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const backward = backwards[i];
    const elapsed = elapseds[i];
    const carry = carries[i];
    const rate = rates[i];

    const ticks = backward ? -Math.ceil(elapsed / 1000) : Math.floor(elapsed / 1000);
    const roundedRate = Math.round(rate * 100);
    const hundredths = carry + ticks * roundedRate;
    const whole = Math.floor(hundredths / 100);
    const progress = hundredths - whole * 100;

    const o = i * OUT_STRIDE;
    outputs[o] = whole > 0 ? whole : 0;
    outputs[o + 1] = whole < 0 ? -whole : 0;
    outputs[o + 2] = progress;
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
  const fd = openSync('time.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
        outputs[o + 1] + '\t' +
        outputs[o + 2] + '\n';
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
