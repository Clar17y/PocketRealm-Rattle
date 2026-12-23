// Node 24 benchmark worker for monster prefix stats and ordered spellbook (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { apply, prepare } from './game.mjs';

const ROWS = 20_000;
const MAX_SPELLS = 128;
const MAX_OUT_SPELLS = 178;
const IN_STRIDE = 12 + MAX_SPELLS * 2;
const OUT_STRIDE = 13 + MAX_OUT_SPELLS * 3;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node spellbook/bench.mjs <game|numeric>');
}

// Prefix multipliers indexed by k (0..10):
// [hp, accuracy, defence, magicDefence, evasion, damageMin, damageMax, xpReward, drop]
const MULT = [
  [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
  [0.6, 0.8, 0.7, 0.7, 1.0, 0.7, 0.7, 0.6, 0.8],
  [0.8, 1.0, 0.5, 0.5, 0.5, 1.0, 1.0, 0.9, 1.0],
  [1.5, 1.0, 1.3, 1.3, 1.0, 1.1, 1.1, 1.3, 1.2],
  [2.0, 1.0, 1.2, 1.2, 0.5, 1.3, 1.3, 1.6, 1.3],
  [0.8, 1.0, 0.8, 0.8, 2.0, 0.95, 0.95, 1.2, 1.0],
  [1.2, 1.4, 0.9, 0.9, 1.0, 1.4, 1.4, 1.4, 1.2],
  [1.0, 0.8, 0.8, 1.3, 1.0, 0.8, 0.8, 1.5, 1.3],
  [1.1, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.3, 1.2],
  [1.5, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 2.0, 2.0],
  [0.7, 1.0, 0.5, 1.5, 3.0, 0.6, 0.6, 1.7, 1.5],
];

function parse() {
  const inputs = new Uint32Array(ROWS * IN_STRIDE);
  const data = readFileSync('list.in');
  let at = 0;

  function uint32Digits() {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > 0xffff_ffff) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || (data[start] === 48 && at - start > 1)) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function uint32(delimiter) {
    const n = uint32Digits();
    if (data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * IN_STRIDE;

    const k = uint32(9);
    if (k > 10) throw Error(`Prefix code out of bounds: ${k}`);
    inputs[base] = k;

    for (let f = 0; f < 10; ++f) {
      const value = uint32(9);
      const max = f === 8 ? 1 : 1_000_000;
      if (value > max) throw Error(`Stat ${f} out of bounds: ${value}`);
      inputs[base + 1 + f] = value;
    }

    const n = uint32Digits();
    if (n > MAX_SPELLS) throw Error(`Spell count out of bounds: ${n}`);
    const nDelim = n === 0 ? 10 : 9;
    if (data[at++] !== nDelim) throw Error('Malformed TSV');
    inputs[base + 11] = n;

    for (let s = 0; s < n; ++s) {
      const round = uint32(9);
      const damage = uint32(s + 1 === n ? 10 : 9);
      if (round > 1_000_000 || damage > 1_000_000) {
        throw Error(`Spell ${s} out of bounds`);
      }
      const sb = base + 12 + s * 2;
      inputs[sb] = round;
      inputs[sb + 1] = damage;
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function prepareGameRows(inputs) {
  const prepared = new Array(ROWS);
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const stats = [
      inputs[b + 1], inputs[b + 2], inputs[b + 3], inputs[b + 4], inputs[b + 5],
      inputs[b + 6], inputs[b + 7], inputs[b + 8], inputs[b + 9], inputs[b + 10],
    ];
    const n = inputs[b + 11];
    const rows = new Array(n);
    for (let s = 0; s < n; ++s) {
      const sb = b + 12 + s * 2;
      rows[s] = [inputs[sb], inputs[sb + 1]];
    }
    prepared[i] = prepare(stats, rows);
  }
  return prepared;
}

function runGame(inputs, outputs, preparedRows) {
  for (let i = 0; i < ROWS; ++i) {
    apply(inputs[i * IN_STRIDE], preparedRows[i], outputs, i * OUT_STRIDE);
  }
}

const baseKey = new Uint32Array(MAX_SPELLS);
const baseDmg = new Uint32Array(MAX_SPELLS);

function runNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const o = i * OUT_STRIDE;
    const k = inputs[b];
    const n = inputs[b + 11];

    if (k === 0) {
      for (let f = 0; f < 10; ++f) {
        outputs[o + f] = inputs[b + 1 + f];
      }
      outputs[o + 10] = 1.0;
      outputs[o + 11] = n;
      outputs[o + 12] = 1;
      let outAt = o + 13;
      for (let s = 0; s < n; ++s) {
        const sb = b + 12 + s * 2;
        outputs[outAt] = inputs[sb];
        outputs[outAt + 1] = s + 1;
        outputs[outAt + 2] = inputs[sb + 1];
        outAt += 3;
      }
      continue;
    }

    const m = MULT[k];
    const hp = Math.max(1, Math.floor(inputs[b + 1] * m[0]));
    const acc = Math.floor(inputs[b + 2] * m[1]);
    const def = Math.floor(inputs[b + 3] * m[2]);
    const mdef = Math.floor(inputs[b + 4] * m[3]);
    const eva = Math.floor(inputs[b + 5] * m[4]);
    const dmin = Math.max(1, Math.floor(inputs[b + 6] * m[5]));
    let dmax = Math.max(1, Math.floor(inputs[b + 7] * m[6]));
    if (dmax < dmin) dmax = dmin;
    const xp = Math.max(1, Math.floor(inputs[b + 8] * m[7]));
    const mflag = k === 7 || k === 10 ? 1 : inputs[b + 9];

    outputs[o] = hp;
    outputs[o + 1] = acc;
    outputs[o + 2] = def;
    outputs[o + 3] = mdef;
    outputs[o + 4] = eva;
    outputs[o + 5] = dmin;
    outputs[o + 6] = dmax;
    outputs[o + 7] = xp;
    outputs[o + 8] = mflag;
    outputs[o + 9] = inputs[b + 10];
    outputs[o + 10] = m[8];

    // Filter non-positive rounds and insertion-sort base spells by (round, source).
    let bLen = 0;
    for (let s = 0; s < n; ++s) {
      const sb = b + 12 + s * 2;
      const round = inputs[sb];
      if (round === 0) continue;
      const key = (round << 8) | (s + 1);
      const dmg = inputs[sb + 1];
      let j = bLen;
      while (j > 0 && baseKey[j - 1] > key) {
        baseKey[j] = baseKey[j - 1];
        baseDmg[j] = baseDmg[j - 1];
        --j;
      }
      baseKey[j] = key;
      baseDmg[j] = dmg;
      ++bLen;
    }

    // Deduplicate base spells by round, keeping the earliest source.
    let uLen = 0;
    let prevRound = 0;
    for (let j = 0; j < bLen; ++j) {
      const key = baseKey[j];
      const round = key >>> 8;
      if (round !== prevRound) {
        baseKey[uLen] = key;
        baseDmg[uLen] = baseDmg[j];
        prevRound = round;
        ++uLen;
      }
    }

    let gStart = 101;
    let gStep = 0;
    let gDmg = 0;
    if (k === 7) {
      gStart = 3;
      gStep = 3;
      gDmg = Math.max(1, Math.floor(Math.floor((dmin + dmax) / 2) * 1.2));
    } else if (k === 8) {
      gStart = 2;
      gStep = 4;
      gDmg = Math.max(1, Math.floor(dmax * 0.9));
    } else if (k === 10) {
      gStart = 2;
      gStep = 2;
      gDmg = Math.max(1, Math.floor(Math.floor((dmin + dmax) / 2) * 0.8));
    }

    let count = 0;
    let outAt = o + 13;
    let gRound = gStart;
    let bi = 0;

    while (gRound <= 100 && bi < uLen) {
      const key = baseKey[bi];
      const bRound = key >>> 8;
      if (gRound <= bRound) {
        outputs[outAt] = gRound;
        outputs[outAt + 1] = 0;
        outputs[outAt + 2] = gDmg;
        outAt += 3;
        ++count;
        if (gRound === bRound) ++bi;
        gRound += gStep;
      } else {
        outputs[outAt] = bRound;
        outputs[outAt + 1] = key & 0xff;
        outputs[outAt + 2] = baseDmg[bi];
        outAt += 3;
        ++count;
        ++bi;
      }
    }

    while (gRound <= 100) {
      outputs[outAt] = gRound;
      outputs[outAt + 1] = 0;
      outputs[outAt + 2] = gDmg;
      outAt += 3;
      ++count;
      gRound += gStep;
    }

    while (bi < uLen) {
      const key = baseKey[bi];
      outputs[outAt] = key >>> 8;
      outputs[outAt + 1] = key & 0xff;
      outputs[outAt + 2] = baseDmg[bi];
      outAt += 3;
      ++count;
      ++bi;
    }

    outputs[o + 11] = count;
    outputs[o + 12] = 1;
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    for (let f = 0; f < 10; ++f) {
      sum += outputs[o + f];
    }
    const u = (o + 10) * 2;
    sum += (outputU32[u] ^ outputU32[u + 1]) >>> 0;
    const count = outputs[o + 11];
    sum += count + outputs[o + 12];
    const end = o + 13 + count * 3;
    for (let p = o + 13; p < end; ++p) {
      sum += outputs[p];
    }
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('list.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      const count = outputs[o + 11];
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' + outputs[o + 4] + '\t' + outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' + outputs[o + 7] + '\t' + outputs[o + 8] + '\t' +
        outputs[o + 9] + '\t' + outputU64[o + 10] + '\t' +
        count + '\t' + outputs[o + 12];
      const end = o + 13 + count * 3;
      for (let p = o + 13; p < end; ++p) {
        text += '\t' + outputs[p];
      }
      text += '\n';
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
const preparedRows = mode === 'game' ? prepareGameRows(inputs) : null;
const outputs = new Float64Array(ROWS * OUT_STRIDE).fill(-1);
const outputU32 = new Uint32Array(outputs.buffer, outputs.byteOffset, outputs.length * 2);
const outputU64 = new BigUint64Array(outputs.buffer, outputs.byteOffset, outputs.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    if (mode === 'game') {
      runGame(inputs, outputs, preparedRows);
    } else {
      runNumeric(inputs, outputs);
    }
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs, outputU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, outputU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
