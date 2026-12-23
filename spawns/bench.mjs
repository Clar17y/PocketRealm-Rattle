// Node 24 benchmark worker for ordered weighted selection (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { withPicker } from './game.mjs';

const ROWS = 100_000;
const OUT_STRIDE = 2;
const U64_MAX = 0xffff_ffff_ffff_ffffn;

const modeArg = process.argv[2];
if ((modeArg !== 'game' && modeArg !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node spawns/bench.mjs <game|numeric>');
}
const isGame = modeArg === 'game';

function parse() {
  const data = readFileSync('pick.in');
  const bitsView = new DataView(new ArrayBuffer(8));
  const counts = isGame ? null : new Uint32Array(ROWS);
  const draws = new Float64Array(ROWS);
  const offsets = isGame ? null : new Uint32Array(ROWS);
  let weights = isGame ? null : new Float64Array(1 << 20);
  const itemLists = isGame ? new Array(ROWS) : null;
  let totalWeights = 0;
  let at = 0;

  function uint32(delimiter, max) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > max) throw Error('Integer out of bounds in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function float64Bits(delimiter, min, max, strictMax = false) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > U64_MAX) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, true);
    const val = bitsView.getFloat64(0, true);
    if (!Number.isFinite(val) || val < min || (strictMax ? val >= max : val > max)) {
      throw Error(`Float out of bounds: ${val}`);
    }
    return val === 0 ? 0 : val;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9, ROWS) !== i + 1) throw Error('Invalid row ID');
    const count = uint32(9, 0xffff_ffff);
    draws[i] = float64Bits(count === 0 ? 10 : 9, 0, 1, true);
    if (2 * count > data.length - at) throw Error('Incomplete weights');

    if (isGame) {
      const list = new Array(count);
      for (let j = 0; j < count; ++j) {
        const w = float64Bits(j + 1 === count ? 10 : 9, -1_000_000, 1_000_000, false);
        list[j] = { index: j + 1, encounterWeight: w };
      }
      itemLists[i] = list;
    } else {
      counts[i] = count;
      offsets[i] = totalWeights;
      while (totalWeights + count > weights.length) {
        const next = new Float64Array(weights.length * 2);
        next.set(weights);
        weights = next;
      }
      for (let j = 0; j < count; ++j) {
        weights[totalWeights++] = float64Bits(j + 1 === count ? 10 : 9, -1_000_000, 1_000_000, false);
      }
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');

  return isGame ? {draws, itemLists} : {counts, draws, offsets, weights:weights.subarray(0,totalWeights)};
}

function runGame(inputs, outputs) {
  const { draws, itemLists } = inputs;
  withPicker((pick) => {
    for (let i = 0; i < ROWS; ++i) {
      const { index, used } = pick(itemLists[i], draws[i]);
      const o = i * OUT_STRIDE;
      outputs[o] = index;
      outputs[o + 1] = used;
    }
  });
}

function runNumeric(inputs, outputs) {
  const { counts, draws, offsets, weights } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const count = counts[i];
    let index = 0;
    let used = 0;
    if (count > 0) {
      const start = offsets[i];
      const end = start + count;
      let total = 0;
      for (let j = start; j < end; ++j) {
        const w = weights[j];
        total += w > 0 ? w : 0;
      }
      if (total > 0) {
        used = 1;
        let remaining = draws[i] * total;
        index = count;
        for (let j = start; j < end; ++j) {
          const w = weights[j];
          remaining -= w > 0 ? w : 0;
          if (remaining <= 0) {
            index = j - start + 1;
            break;
          }
        }
      }
    }
    const o = i * OUT_STRIDE;
    outputs[o] = index;
    outputs[o + 1] = used;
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
  const fd = openSync('pick.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' + outputs[o] + '\t' + outputs[o + 1] + '\n';
      if (text.length >= 65536 || i + 1 === ROWS) {
        if (writeSync(fd, text) !== text.length) throw Error('Short write');
        text = '';
      }
    }
  } finally {
    closeSync(fd);
  }
}

const runBatch = isGame ? runGame : runNumeric;

writeSync(1, 'START\n');
const start = hrtime.bigint();
const inputs = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Uint32Array(ROWS * OUT_STRIDE).fill(0xffff_ffff);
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
