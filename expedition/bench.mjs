// Node 24 benchmark worker for expedition room & mob generation (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';

const ROWS = 24_000;
const OUT_STRIDE = 58;
const MAX_DRAWS = 36;
const DRAWS_BY_TIER = [18, 26, 36];
const NON_BOSS_LEN = [4, 5, 7];
const ROW_OUT_LEN = [33, 44, 58];
const COMPOSITIONS = [
  [0, 0, 0, 1],
  [0, 0, 0, 1, 2],
  [0, 0, 0, 1, 1, 2, 3],
];
const MAX_DRAW_BITS = 0x3ff0_0000_0000_0000n; // binary64 1.0 (exclusive upper bound)

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node expedition/bench.mjs <game|numeric>');
}

const game = mode === 'game' ? await import('./game.mjs') : null;

function parse() {
  const data = readFileSync('layout.in');
  const tiers = new Uint8Array(ROWS);
  const themes = mode === 'game' ? new Uint8Array(ROWS) : null;
  const draws = mode === 'numeric' ? new Float64Array(ROWS * MAX_DRAWS) : null;
  const rowDraws = mode === 'game' ? new Array(ROWS) : null;

  const bitsBuf = new ArrayBuffer(8);
  const bitsU64 = new BigUint64Array(bitsBuf);
  const bitsF64 = new Float64Array(bitsBuf);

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

  function drawFloat(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n >= MAX_DRAW_BITS) throw Error('Draw bits out of [0, 1) range');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsU64[0] = n;
    return bitsF64[0];
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const tier = uint32(9);
    if (tier > 2) throw Error(`Tier out of bounds: ${tier}`);
    tiers[i] = tier;

    const theme = uint32(9);
    if (theme > 3) throw Error(`Theme out of bounds: ${theme}`);
    if (themes !== null) themes[i] = theme;

    const drawCount = DRAWS_BY_TIER[tier];
    if (mode === 'numeric') {
      const base = i * MAX_DRAWS;
      for (let d = 0; d < drawCount; ++d) {
        draws[base + d] = drawFloat(d + 1 === drawCount ? 10 : 9);
      }
    } else {
      const tape = new Array(drawCount);
      for (let d = 0; d < drawCount; ++d) {
        tape[d] = drawFloat(d + 1 === drawCount ? 10 : 9);
      }
      rowDraws[i] = tape;
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { tiers, themes, draws, rowDraws };
}

function runGame(inputs, outputs) {
  const { tiers, themes, rowDraws } = inputs;
  const { build, codes, positions } = game;
  for (let i = 0; i < ROWS; ++i) {
    const theme = themes[i];
    const { rooms, used } = build(tiers[i], theme, rowDraws[i]);
    const posMap = positions[theme];
    let o = i * OUT_STRIDE;
    outputs[o++] = rooms.length;
    outputs[o++] = used;
    for (let r = 0; r < rooms.length; ++r) {
      const room = rooms[r];
      const mobs = room.mobs;
      outputs[o++] = codes.indexOf(room.roomType);
      outputs[o++] = mobs.length;
      outputs[o++] = room.roomType === 'event' ? 1 : 0;
      for (let m = 0; m < mobs.length; ++m) {
        outputs[o++] = posMap.get(mobs[m].name);
      }
    }
  }
}

function runNumeric(inputs, outputs, scratch) {
  const { tiers, draws } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const tier = tiers[i];
    const dBase = i * MAX_DRAWS;
    let dAt = dBase;

    const nonBossLen = NON_BOSS_LEN[tier];
    const init = COMPOSITIONS[tier];
    for (let k = 0; k < nonBossLen; ++k) {
      scratch[k] = init[k];
    }
    for (let k = nonBossLen - 1; k > 0; --k) {
      const j = Math.floor(draws[dAt++] * (k + 1));
      const tmp = scratch[k];
      scratch[k] = scratch[j];
      scratch[j] = tmp;
    }
    scratch[nonBossLen] = 4;

    const roomCount = nonBossLen + 1;
    let o = i * OUT_STRIDE;
    outputs[o++] = roomCount;
    const usedAt = o++;

    const high = tier > 0 ? 1 : 0;
    for (let r = 0; r < roomCount; ++r) {
      const kind = scratch[r];
      if (kind === 0) {
        const count = 4 + high;
        outputs[o++] = 0;
        outputs[o++] = count;
        outputs[o++] = 0;
        for (let m = 0; m < count; ++m) {
          outputs[o++] = Math.floor(draws[dAt++] * 2);
        }
      } else if (kind === 1) {
        const count = 3 + high;
        outputs[o++] = 1;
        outputs[o++] = count;
        outputs[o++] = 0;
        for (let m = 0; m < count; ++m) {
          outputs[o++] = 2 + Math.floor(draws[dAt++] * 2);
        }
      } else if (kind === 2) {
        const addCount = 2 + high;
        outputs[o++] = 2;
        outputs[o++] = 1 + addCount;
        outputs[o++] = 0;
        outputs[o++] = 4;
        for (let m = 0; m < addCount; ++m) {
          outputs[o++] = 5 + Math.floor(draws[dAt++] * 2);
        }
      } else if (kind === 3) {
        const count = 3 + high;
        outputs[o++] = 3;
        outputs[o++] = count;
        outputs[o++] = 1;
        for (let m = 0; m < count; ++m) {
          outputs[o++] = Math.floor(draws[dAt++] * 2);
        }
      } else {
        outputs[o++] = 4;
        outputs[o++] = 1;
        outputs[o++] = 0;
        outputs[o++] = 7;
      }
    }
    outputs[usedAt] = dAt - dBase;
  }
}

function checksum(outputs, tiers) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    const len = ROW_OUT_LEN[tiers[i]];
    for (let k = 0; k < len; ++k) {
      sum += outputs[o + k];
    }
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, tiers) {
  const fd = openSync('layout.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      const len = ROW_OUT_LEN[tiers[i]];
      let line = String(i + 1);
      for (let k = 0; k < len; ++k) {
        line += '\t' + outputs[o + k];
      }
      text += line + '\n';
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
const scratch = mode === 'numeric' ? new Uint8Array(8).fill(0xff) : null;
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    if (mode === 'game') {
      runGame(inputs, outputs);
    } else {
      runNumeric(inputs, outputs, scratch);
    }
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs, inputs.tiers) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, inputs.tiers);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
