// Node 24 benchmark worker for conditional action slots, guarded affordability, and pin fallback.
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { project } from './game.mjs';

const ROWS = 160_000;
const IN_STRIDE = 14;
const OUT_STRIDE = 7;
const U32_MAX = 0xffff_ffff;
const MAX_STAT = 1_000_000;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node actions/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [1, U32_MAX],  // round
  [1, 64],       // count
  [0, 1],        // conditional
  [0, 1],        // met
  [0, 1],        // pin
  [0, 1],        // present
  [0, MAX_STAT], // s
  [0, MAX_STAT], // m
  [0, 2],        // ak
  [0, MAX_STAT], // asc
  [0, MAX_STAT], // amc
  [0, 2],        // bk
  [0, MAX_STAT], // bsc
  [0, MAX_STAT], // bmc
];

function parse() {
  const inputs = new Uint32Array(ROWS * IN_STRIDE);
  const data = readFileSync('choose.in');
  let at = 0;

  function uint32(delimiter) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > U32_MAX) throw Error('Integer overflow in TSV');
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
      inputs[b + 12],
      inputs[b + 13],
    );
    const o = i * OUT_STRIDE;
    outputs[o] = res[0];
    outputs[o + 1] = res[1];
    outputs[o + 2] = res[2];
    outputs[o + 3] = res[3];
    outputs[o + 4] = res[4];
    outputs[o + 5] = res[5];
    outputs[o + 6] = res[6];
  }
}

function runNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const round = inputs[b];
    const count = inputs[b + 1];
    const conditional = inputs[b + 2];
    const met = inputs[b + 3];
    const pin = inputs[b + 4];
    const present = inputs[b + 5];
    const s = inputs[b + 6];
    const m = inputs[b + 7];
    const ak = inputs[b + 8];
    const asc = inputs[b + 9];
    const amc = inputs[b + 10];
    const bk = inputs[b + 11];
    const bsc = inputs[b + 12];
    const bmc = inputs[b + 13];

    const selected = (round - 1) % count;
    const intended = present !== 0 && conditional !== 0 && met !== 0 ? 1 : 0;

    let actual = 2;
    let forced = 0;
    let exhausted = 0;
    let reason = 0;
    let alternate = 0;

    if (pin !== 0) {
      forced = 1;
    } else {
      const ik = intended === 0 ? ak : bk;
      const isc = intended === 0 ? asc : bsc;
      const imc = intended === 0 ? amc : bmc;

      if (ik === 0) {
        exhausted = 1;
        reason = 4;
      } else {
        const staminaOk = ik === 2 || s >= isc;
        const manaOk = m >= imc;
        if (staminaOk && manaOk) {
          actual = intended;
          if (conditional !== 0 && present !== 0) {
            const ok = intended === 0 ? bk : ak;
            const osc = intended === 0 ? bsc : asc;
            const omc = intended === 0 ? bmc : amc;
            if (ok !== 0 && (ok === 2 || s >= osc) && m >= omc) {
              alternate = intended === 0 ? 2 : 1;
            }
          }
        } else {
          exhausted = 1;
          reason = (s < isc ? 1 : 0) | (m < imc ? 2 : 0);
        }
      }
    }

    const o = i * OUT_STRIDE;
    outputs[o] = selected;
    outputs[o + 1] = intended;
    outputs[o + 2] = actual;
    outputs[o + 3] = forced;
    outputs[o + 4] = exhausted;
    outputs[o + 5] = reason;
    outputs[o + 6] = alternate;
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
  const fd = openSync('choose.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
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
const outputs = new Uint32Array(ROWS * OUT_STRIDE).fill(1);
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
