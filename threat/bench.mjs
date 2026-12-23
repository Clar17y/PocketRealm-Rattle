// Node 24 benchmark worker for four-entry threat actions and stable target selection (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { step } from './game.mjs';

const ROWS = 100_000;
const IN_STRIDE = 19; // actor, action, amount, 4 * (id, half, timer, mask)
const OUT_STRIDE = 19; // before, after, ticked, 4 * (u_half, u_timer, t_half, t_timer)
const U32_MAX = 0xffff_ffff;
const TAUNT_BONUS = 17_179_869_184; // 2^34

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node threat/bench.mjs <game|numeric>');
}

function parse() {
  const inputs = new Uint32Array(ROWS * IN_STRIDE);
  const data = readFileSync('party.in');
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
    const actor = uint32(9);
    if (actor === 0) throw Error('Invalid actor ID');
    const action = uint32(9);
    if (action > 3) throw Error(`Invalid action: ${action}`);
    const amount = uint32(9);
    const n = uint32(9);
    if (n !== 4) throw Error(`Invalid tuple count: ${n}`);

    const base = i * IN_STRIDE;
    inputs[base] = actor;
    inputs[base + 1] = action;
    inputs[base + 2] = amount;

    for (let j = 0; j < 4; ++j) {
      const id = uint32(9);
      if (id === 0) throw Error('Invalid player ID');
      const half = uint32(9);
      const timer = uint32(9);
      const mask = uint32(j === 3 ? 10 : 9);
      if (mask > 7) throw Error(`Invalid alive mask: ${mask}`);
      const off = base + 3 + j * 4;
      inputs[off] = id;
      inputs[off + 1] = half;
      inputs[off + 2] = timer;
      inputs[off + 3] = mask;
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function runGame(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const rows = [
      [inputs[b + 3], inputs[b + 4], inputs[b + 5], inputs[b + 6]],
      [inputs[b + 7], inputs[b + 8], inputs[b + 9], inputs[b + 10]],
      [inputs[b + 11], inputs[b + 12], inputs[b + 13], inputs[b + 14]],
      [inputs[b + 15], inputs[b + 16], inputs[b + 17], inputs[b + 18]],
    ];
    const res = step(inputs[b], inputs[b + 1], inputs[b + 2], rows);
    const o = i * OUT_STRIDE;
    for (let k = 0; k < OUT_STRIDE; ++k) {
      outputs[o + k] = res[k];
    }
  }
}

function selectTarget(
  bit,
  id0, h0, t0, e0,
  id1, h1, t1, e1,
  id2, h2, t2, e2,
  id3, h3, t3, e3
) {
  let bestId = 0;
  let bestScore = 0;

  if ((e0 & bit) !== 0) {
    const s = 1 + h0 + (t0 > 0 ? TAUNT_BONUS : 0);
    if (s > bestScore) { bestScore = s; bestId = id0; }
  }
  if ((e1 & bit) !== 0) {
    const s = 1 + h1 + (t1 > 0 ? TAUNT_BONUS : 0);
    if (s > bestScore) { bestScore = s; bestId = id1; }
  }
  if ((e2 & bit) !== 0) {
    const s = 1 + h2 + (t2 > 0 ? TAUNT_BONUS : 0);
    if (s > bestScore) { bestScore = s; bestId = id2; }
  }
  if ((e3 & bit) !== 0) {
    const s = 1 + h3 + (t3 > 0 ? TAUNT_BONUS : 0);
    if (s > bestScore) { bestScore = s; bestId = id3; }
  }

  return bestId;
}

function runNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const actor = inputs[b];
    const action = inputs[b + 1];
    const amount = inputs[b + 2];

    const id0 = inputs[b + 3];
    let h0 = inputs[b + 4];
    let t0 = inputs[b + 5];
    const m0 = inputs[b + 6];

    const id1 = inputs[b + 7];
    let h1 = inputs[b + 8];
    let t1 = inputs[b + 9];
    const m1 = inputs[b + 10];

    const id2 = inputs[b + 11];
    let h2 = inputs[b + 12];
    let t2 = inputs[b + 13];
    const m2 = inputs[b + 14];

    const id3 = inputs[b + 15];
    let h3 = inputs[b + 16];
    let t3 = inputs[b + 17];
    const m3 = inputs[b + 18];

    // Merged live masks across duplicate player IDs.
    const e0 = m0 | (id1 === id0 ? m1 : 0) | (id2 === id0 ? m2 : 0) | (id3 === id0 ? m3 : 0);
    const e1 = m1 | (id0 === id1 ? m0 : 0) | (id2 === id1 ? m2 : 0) | (id3 === id1 ? m3 : 0);
    const e2 = m2 | (id0 === id2 ? m0 : 0) | (id1 === id2 ? m1 : 0) | (id3 === id2 ? m3 : 0);
    const e3 = m3 | (id0 === id3 ? m0 : 0) | (id1 === id3 ? m1 : 0) | (id2 === id3 ? m2 : 0);

    const before = selectTarget(
      1,
      id0, h0, t0, e0,
      id1, h1, t1, e1,
      id2, h2, t2, e2,
      id3, h3, t3, e3
    );

    if (action !== 0) {
      if (id0 === actor) {
        if (action === 1) h0 += 2 * amount;
        else if (action === 2) h0 += amount;
        else { h0 += 1000; t0 = amount; }
      } else if (id1 === actor) {
        if (action === 1) h1 += 2 * amount;
        else if (action === 2) h1 += amount;
        else { h1 += 1000; t1 = amount; }
      } else if (id2 === actor) {
        if (action === 1) h2 += 2 * amount;
        else if (action === 2) h2 += amount;
        else { h2 += 1000; t2 = amount; }
      } else if (id3 === actor) {
        if (action === 1) h3 += 2 * amount;
        else if (action === 2) h3 += amount;
        else { h3 += 1000; t3 = amount; }
      }
    }

    const after = selectTarget(
      2,
      id0, h0, t0, e0,
      id1, h1, t1, e1,
      id2, h2, t2, e2,
      id3, h3, t3, e3
    );

    const uh0 = h0, ut0 = t0;
    const uh1 = h1, ut1 = t1;
    const uh2 = h2, ut2 = t2;
    const uh3 = h3, ut3 = t3;

    if (t0 === 1) { t0 = 0; h0 = h0 > 1000 ? h0 - 1000 : 0; }
    else if (t0 > 1) { t0 -= 1; }

    if (t1 === 1) { t1 = 0; h1 = h1 > 1000 ? h1 - 1000 : 0; }
    else if (t1 > 1) { t1 -= 1; }

    if (t2 === 1) { t2 = 0; h2 = h2 > 1000 ? h2 - 1000 : 0; }
    else if (t2 > 1) { t2 -= 1; }

    if (t3 === 1) { t3 = 0; h3 = h3 > 1000 ? h3 - 1000 : 0; }
    else if (t3 > 1) { t3 -= 1; }

    const ticked = selectTarget(
      4,
      id0, h0, t0, e0,
      id1, h1, t1, e1,
      id2, h2, t2, e2,
      id3, h3, t3, e3
    );

    const o = i * OUT_STRIDE;
    outputs[o] = before;
    outputs[o + 1] = after;
    outputs[o + 2] = ticked;
    outputs[o + 3] = uh0;
    outputs[o + 4] = ut0;
    outputs[o + 5] = h0;
    outputs[o + 6] = t0;
    outputs[o + 7] = uh1;
    outputs[o + 8] = ut1;
    outputs[o + 9] = h1;
    outputs[o + 10] = t1;
    outputs[o + 11] = uh2;
    outputs[o + 12] = ut2;
    outputs[o + 13] = h2;
    outputs[o + 14] = t2;
    outputs[o + 15] = uh3;
    outputs[o + 16] = ut3;
    outputs[o + 17] = h3;
    outputs[o + 18] = t3;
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
  const fd = openSync('party.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' + outputs[o + 4] + '\t' + outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' + outputs[o + 7] + '\t' + outputs[o + 8] + '\t' +
        outputs[o + 9] + '\t' + outputs[o + 10] + '\t' + outputs[o + 11] + '\t' +
        outputs[o + 12] + '\t' + outputs[o + 13] + '\t' + outputs[o + 14] + '\t' +
        outputs[o + 15] + '\t' + outputs[o + 16] + '\t' + outputs[o + 17] + '\t' +
        outputs[o + 18] + '\n';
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
