// Node 24 benchmark worker for the bounded conditional turn write slice (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { calculator } from './game.mjs';

const ROWS = 313_584;
const IN_STRIDE = 18;
const OUT_STRIDE = 8;
const MAX_MS = 31_536_000_999;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node bench.mjs <game|numeric>');
}

// Each of three snapshots has the same shape and unsigned bounds.
const snapshot = [[0, 1], [0, 95_041], [0, 99], [0, MAX_MS], [0, 1]];
const BOUNDS = [[0, 1], [0, 1], [0, 95_042], ...snapshot, ...snapshot, ...snapshot];

function parse() {
  const inputs = new Float64Array(ROWS * IN_STRIDE);
  const data = readFileSync('calls.in');
  let at = 0;

  function integer(delimiter) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_MS) throw Error('Integer overflow in TSV');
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

function writeFail(outputs, o, code, reads, updates) {
  outputs[o] = code;
  outputs[o + 1] = reads;
  outputs[o + 2] = updates;
  outputs[o + 3] = 0;
  outputs[o + 4] = 0;
  outputs[o + 5] = 0;
  outputs[o + 6] = 0;
  outputs[o + 7] = -1;
}

const lastRegenAt = new Date(0);
const now = new Date(0);

function batch(inputs, outputs) {
  calls: for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const o = i * OUT_STRIDE;
    const tier = inputs[b];
    const refund = inputs[b + 1];
    const amount = inputs[b + 2];
    if (!amount) {
      writeFail(outputs, o, 1, 0, 0);
      continue;
    }

    const cap = tier ? 95_040 : 64_800;
    const rate = tier ? 1.1 : 1;
    const speed = tier ? 110 : 100;
    for (let s = 0; s < 3; ++s) {
      // Every earlier attempt issued a conditional update that did not match.
      const offset = b + 3 + s * 5;
      if (!inputs[offset]) {
        writeFail(outputs, o, 2, s + 1, s);
        continue calls;
      }
      const stored = inputs[offset + 1];
      const carry = inputs[offset + 2];
      const elapsed = inputs[offset + 3];
      let previous, progress;
      if (mode === 'game') {
        now.setTime(elapsed);
        previous = calculator.calculateCurrentTurns(stored, lastRegenAt, now, rate, cap, carry);
        progress = calculator.calculateTurnProgress(lastRegenAt, now, rate, carry);
      } else {
        const total = 100 * stored + carry + Math.floor(elapsed / 1000) * speed;
        previous = Math.min(cap, Math.floor(total / 100));
        progress = total % 100;
      }

      const after = refund ? Math.min(cap, previous + amount)
        : mode === 'game' ? calculator.spendTurns(previous, amount)
        : previous < amount ? null : previous - amount;
      if (after === null) {
        writeFail(outputs, o, 3, s + 1, s);
        continue calls;
      }
      if (!inputs[offset + 4]) continue;

      const saved = after === cap ? 0 : progress;
      const gap = (cap - after) * 100 - saved;
      outputs[o] = 0;
      outputs[o + 1] = outputs[o + 2] = s + 1;
      outputs[o + 3] = previous;
      outputs[o + 4] = after;
      outputs[o + 5] = saved;
      outputs[o + 6] = amount;
      outputs[o + 7] = mode === 'game'
        ? calculator.calculateTimeToCapMs(after, rate, cap, saved) ?? -1
        : gap === 0 ? -1 : Math.ceil(gap / speed) * 1000;
      continue calls;
    }
    writeFail(outputs, o, 4, 3, 3);
  }
}

function checksum(outputs) {
  let sum = 0;
  for (let i = 0; i < outputs.length; ++i) {
    sum += outputs[i] + 1;
  }
  return sum;
}

function dump(outputs) {
  const fd = openSync('calls.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' + outputs[o + 4] + '\t' + outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' + outputs[o + 7] + '\n';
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
const outputs = new Int32Array(ROWS * OUT_STRIDE).fill(-1);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    batch(inputs, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
