// Node 24 benchmark worker for roulette bet validation, slot color, and settlement (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { input, decide } from './game.mjs';

const ROWS = 120_000;
const IN_STRIDE = 9;
const OUT_STRIDE = 4;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node roulette/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [0, 9],    // kind
  [0, 1001], // amount
  [0, 1],    // integer
  [0, 1],    // shape
  [0, 37],   // a
  [0, 37],   // b
  [0, 37],   // c
  [0, 37],   // d
  [0, 36],   // n
];

function parse() {
  const game = mode === 'game';
  const inputs = game ? new Array(ROWS) : new Uint32Array(ROWS * IN_STRIDE);
  const row = game ? new Uint32Array(IN_STRIDE) : inputs;
  const data = readFileSync('bet.in');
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
    const base = game ? 0 : i * IN_STRIDE;
    for (let f = 0; f < IN_STRIDE; ++f) {
      const value = uint32(f + 1 === IN_STRIDE ? 10 : 9);
      const [min, max] = BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      row[base + f] = value;
    }
    if (game) inputs[i] = input(...row);
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function runGame(prepared, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const args = prepared[i];
    const res = decide(args[0], args[1], args[2], args[3]);
    const o = i * OUT_STRIDE;
    outputs[o] = res[0];
    outputs[o + 1] = res[1];
    outputs[o + 2] = res[2];
    outputs[o + 3] = res[3];
  }
}

function slotColor(n) {
  if (n === 0) return 0;
  if ((n <= 10) || (n >= 19 && n <= 28)) {
    return (n & 1) === 1 ? 1 : 2;
  }
  return (n & 1) === 0 ? 1 : 2;
}

function runNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const kind = inputs[b];
    const amount = inputs[b + 1];
    const integer = inputs[b + 2];
    const shape = inputs[b + 3];
    const pa = inputs[b + 4];
    const pb = inputs[b + 5];
    const pc = inputs[b + 6];
    const pd = inputs[b + 7];
    const n = inputs[b + 8];

    const color = slotColor(n);
    let reason = 0;
    let won = 0;
    let payout = 0;

    if (integer === 0 || amount < 1) {
      reason = 1;
    } else if (amount > 1000) {
      reason = 2;
    } else {
      switch (kind) {
        case 0: {
          if (pa > 36) {
            reason = 3;
          } else if (n === pa) {
            won = 1;
            payout = amount * 36;
          }
          break;
        }
        case 1: {
          if (shape === 0) {
            reason = 4;
          } else if (pa > 36 || pb > 36) {
            reason = 5;
          } else {
            const lo = pa < pb ? pa : pb;
            const hi = pa < pb ? pb : pa;
            const adjacent = lo !== hi && (
              lo === 0
                ? hi <= 3
                : hi === lo + 3 || (hi === lo + 1 && lo % 3 !== 0)
            );
            if (!adjacent) {
              reason = 5;
            } else if (n === pa || n === pb) {
              won = 1;
              payout = amount * 18;
            }
          }
          break;
        }
        case 2: {
          if (color === 1) {
            won = 1;
            payout = amount * 2;
          }
          break;
        }
        case 3: {
          if (color === 2) {
            won = 1;
            payout = amount * 2;
          }
          break;
        }
        case 4: {
          if (n > 0 && (n & 1) === 1) {
            won = 1;
            payout = amount * 2;
          }
          break;
        }
        case 5: {
          if (n > 0 && (n & 1) === 0) {
            won = 1;
            payout = amount * 2;
          }
          break;
        }
        case 6: {
          if (pa < 1 || pa > 3) {
            reason = 6;
          } else if (n > 0 && n > (pa - 1) * 12 && n <= pa * 12) {
            won = 1;
            payout = amount * 3;
          }
          break;
        }
        case 7: {
          if (pa < 1 || pa > 3) {
            reason = 7;
          } else if (n > 0 && ((n - 1) % 3) + 1 === pa) {
            won = 1;
            payout = amount * 3;
          }
          break;
        }
        case 8: {
          if (shape === 0) {
            reason = 8;
          } else if (pa > 36 || pb > 36 || pc > 36 || pd > 36) {
            reason = 9;
          } else {
            const minAb = pa < pb ? pa : pb;
            const minCd = pc < pd ? pc : pd;
            const minV = minAb < minCd ? minAb : minCd;
            const maxAb = pa > pb ? pa : pb;
            const maxCd = pc > pd ? pc : pd;
            const maxV = maxAb > maxCd ? maxAb : maxCd;
            const validCorner =
              minV >= 1 &&
              minV <= 32 &&
              minV % 3 !== 0 &&
              maxV - minV === 4 &&
              (((1 << (pa - minV)) | (1 << (pb - minV)) | (1 << (pc - minV)) | (1 << (pd - minV))) === 27);
            if (!validCorner) {
              reason = 9;
            } else if (n === pa || n === pb || n === pc || n === pd) {
              won = 1;
              payout = amount * 9;
            }
          }
          break;
        }
        default: {
          reason = 10;
          break;
        }
      }
    }

    const o = i * OUT_STRIDE;
    outputs[o] = reason;
    outputs[o + 1] = color;
    outputs[o + 2] = won;
    outputs[o + 3] = payout;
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
  const fd = openSync('bet.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
        outputs[o + 1] + '\t' +
        outputs[o + 2] + '\t' +
        outputs[o + 3] + '\n';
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
const outputs = new Uint32Array(ROWS * OUT_STRIDE).fill(0xffff_ffff);
const runBatch = mode === 'game' ? runGame : runNumeric;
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
