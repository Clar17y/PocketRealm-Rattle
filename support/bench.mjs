// Node 24 benchmark worker for ordered group healing and threat (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { prepare, project } from './game.mjs';

const ROWS = 30_000;
const MAX_N = 4096;
const OUT_STRIDE = 6;
const U64_MAX = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node support/bench.mjs <game|numeric>');
}

const bitsBuf = new ArrayBuffer(8);
const bitsView = new DataView(bitsBuf);

function bitsToFloat(bits) {
  bitsView.setBigUint64(0, bits, true);
  const value = bitsView.getFloat64(0, true);
  if (!Number.isFinite(value) || value < 0 || value > 10) {
    throw Error(`Fraction out of bounds: ${value}`);
  }
  return value;
}

function growArray(arr, newCap) {
  const next = new arr.constructor(newCap);
  next.set(arr);
  return next;
}

function parse(isGame) {
  const data = readFileSync('group.in');
  let at = 0;

  function uintBounded(delimiter, min, max, label) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > 0xffff_ffff) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    if (n < min || n > max) throw Error(`${label} out of bounds: ${n}`);
    return n;
  }

  function u64(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > U64_MAX) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function parseN() {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_N) throw Error(`n out of bounds: ${n}`);
    }
    if (at === start || at >= data.length) throw Error('Malformed TSV');
    const expectedDelim = n === 0 ? 10 : 9;
    if (data[at++] !== expectedDelim) throw Error('Malformed TSV');
    return n;
  }

  const groups = isGame ? new Array(ROWS) : null;
  const groupCounts = isGame ? null : new Uint32Array(ROWS);

  let capacity = isGame ? 0 : 262_144;
  let hpArr = isGame ? null : new Uint32Array(capacity);
  let capArr = isGame ? null : new Uint32Array(capacity);
  let supportiveArr = isGame ? null : new Uint8Array(capacity);
  let kindArr = isGame ? null : new Uint8Array(capacity);
  let manualArr = isGame ? null : new Uint32Array(capacity);
  let flatArr = isGame ? null : new Uint32Array(capacity);
  let fractionArr = isGame ? null : new Float64Array(capacity);
  let matchedArr = isGame ? null : new Uint8Array(capacity);
  let priorArr = isGame ? null : new Uint32Array(capacity);

  let totalParticipants = 0;
  let totalOutputs = 0;
  let maxN = 0;

  for (let g = 0; g < ROWS; ++g) {
    if (uintBounded(9, 1, ROWS, 'id') !== g + 1) throw Error('Invalid row ID');
    const n = parseN();
    totalOutputs += 1 + n * OUT_STRIDE;
    if (n > maxN) maxN = n;

    if (!isGame) {
      groupCounts[g] = n;
      while (totalParticipants + n > capacity) {
        capacity *= 2;
        hpArr = growArray(hpArr, capacity);
        capArr = growArray(capArr, capacity);
        supportiveArr = growArray(supportiveArr, capacity);
        kindArr = growArray(kindArr, capacity);
        manualArr = growArray(manualArr, capacity);
        flatArr = growArray(flatArr, capacity);
        fractionArr = growArray(fractionArr, capacity);
        matchedArr = growArray(matchedArr, capacity);
        priorArr = growArray(priorArr, capacity);
      }
    }

    const rows = isGame ? new Array(n) : null;
    for (let i = 0; i < n; ++i) {
      const lastDelim = i + 1 === n ? 10 : 9;
      const hp = uintBounded(9, 0, 1_000_000, 'hp');
      const cap = uintBounded(9, 1, 1_000_000, 'cap');
      const supportive = uintBounded(9, 0, 1, 'supportive');
      const kind = uintBounded(9, 0, 3, 'kind');
      const manual = uintBounded(9, 0, n + 1, 'manual');
      const flat = uintBounded(9, 0, 1_000_000, 'flat');
      const fraction = bitsToFloat(u64(9));
      const matched = uintBounded(9, 0, 1, 'matched');
      const prior = uintBounded(lastDelim, 0, 1_000_000_000, 'prior');

      if (isGame) {
        rows[i] = [hp, cap, supportive, kind, manual, flat, fraction, matched, prior];
      } else {
        const idx = totalParticipants++;
        hpArr[idx] = hp;
        capArr[idx] = cap;
        supportiveArr[idx] = supportive;
        kindArr[idx] = kind;
        manualArr[idx] = manual;
        flatArr[idx] = flat;
        fractionArr[idx] = fraction;
        matchedArr[idx] = matched;
        priorArr[idx] = prior;
      }
    }

    if (isGame) {
      groups[g] = prepare(rows);
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');

  if (isGame) {
    return { groups, totalOutputs, maxN };
  }
  return {
    groupCounts,
    hp: hpArr,
    cap: capArr,
    supportive: supportiveArr,
    kind: kindArr,
    manual: manualArr,
    flat: flatArr,
    fraction: fractionArr,
    matched: matchedArr,
    prior: priorArr,
    totalOutputs,
    maxN,
  };
}

function runGame(state, outputs) {
  const { groups } = state;
  let offset = 0;
  for (let g = 0; g < ROWS; ++g) {
    const group = groups[g];
    project(group, outputs, offset);
    offset += 1 + group.rows.length * OUT_STRIDE;
  }
}

function runNumeric(state, outputs, work) {
  const {
    groupCounts,
    hp: inHp,
    cap: inCap,
    supportive: inSupportive,
    kind: inKind,
    manual: inManual,
    flat: inFlat,
    fraction: inFraction,
    matched: inMatched,
    prior: inPrior,
  } = state;
  const { curHp, healingDone, recordedTarget } = work;
  let p = 0;
  let outOffset = 0;

  for (let g = 0; g < ROWS; ++g) {
    const n = groupCounts[g];
    for (let i = 0; i < n; ++i) {
      curHp[i] = inHp[p + i];
      healingDone[i] = 0;
      recordedTarget[i] = 0;
    }

    for (let i = 0; i < n; ++i) {
      if (curHp[i] === 0 || inSupportive[p + i] === 0) continue;
      const k = inKind[p + i];
      if (k !== 1 && k !== 2) continue;

      const amount = inFlat[p + i] + Math.floor(inFraction[p + i] * inCap[p + i]);
      let target = i;
      if (k === 2) {
        const m = inManual[p + i];
        if (m >= 1 && m <= n && curHp[m - 1] > 0) {
          target = m - 1;
        } else {
          let bestHp = 0x7fff_ffff;
          let bestIdx = -1;
          for (let j = 0; j < n; ++j) {
            if (j === i) continue;
            const h = curHp[j];
            if (h > 0 && h < bestHp) {
              bestHp = h;
              bestIdx = j;
            }
          }
          if (bestIdx !== -1) target = bestIdx;
        }
        recordedTarget[i] = target + 1;
      }

      const before = curHp[target];
      const sumHp = before + amount;
      const targetCap = inCap[p + target];
      const after = sumHp < targetCap ? sumHp : targetCap;
      curHp[target] = after;
      healingDone[i] += after - before;
    }

    outputs[outOffset++] = n;
    for (let i = 0; i < n; ++i) {
      const done = healingDone[i];
      const half = inPrior[p + i] + (inMatched[p + i] ? done : 0);
      outputs[outOffset++] = curHp[i];
      outputs[outOffset++] = recordedTarget[i];
      outputs[outOffset++] = done > 0 ? done : 0;
      outputs[outOffset++] = done < 0 ? -done : 0;
      outputs[outOffset++] = half > 0 ? half : 0;
      outputs[outOffset++] = half < 0 ? -half : 0;
    }

    p += n;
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
  const fd = openSync('group.node.tsv', 'w');
  let text = '';
  let offset = 0;
  try {
    for (let g = 0; g < ROWS; ++g) {
      const n = outputs[offset++];
      let line = (g + 1) + '\t' + n;
      const end = offset + n * OUT_STRIDE;
      while (offset < end) {
        line += '\t' + outputs[offset++];
      }
      text += line + '\n';
      if (text.length >= 65536 || g + 1 === ROWS) {
        if (writeSync(fd, text) !== text.length) throw Error('Short write');
        text = '';
      }
    }
  } finally {
    closeSync(fd);
  }
}

const isGame = mode === 'game';

writeSync(1, 'START\n');
const start = hrtime.bigint();
const state = parse(isGame);
const parseNs = hrtime.bigint() - start;

const outputs = new Uint32Array(state.totalOutputs).fill(1);
const work = isGame
  ? null
  : {
      curHp: new Int32Array(state.maxN).fill(1),
      healingDone: new Int32Array(state.maxN).fill(1),
      recordedTarget: new Uint32Array(state.maxN).fill(1),
    };

writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    if (isGame) {
      runGame(state, outputs);
    } else {
      runNumeric(state, outputs, work);
    }
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
