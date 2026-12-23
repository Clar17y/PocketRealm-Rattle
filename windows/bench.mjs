// Node 24 benchmark worker for rolling XP windows and shared boost uses (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { groups, history } from './game.mjs';

const ROWS = 12_000;
const MAX_N = 256;
const MAX_TS = 31_536_000_999;
const MAX_BAL = 1_000_000_000;
const MAX_RAW = 1_000_000;
const WINDOW_MS = 43_200_000;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node windows/bench.mjs <game|numeric>');
}

function growArray(arr, newCap) {
  const next = new arr.constructor(newCap);
  next.set(arr);
  return next;
}

function parse(isGame) {
  const data = readFileSync('grants.in');
  let at = 0;

  function uintBounded(delimiter, min, max, label) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_TS) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    if (n < min || n > max) throw Error(`${label} out of bounds: ${n}`);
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

  const rows = isGame ? new Array(ROWS) : null;
  const caArr = isGame ? null : new Uint8Array(ROWS);
  const cbArr = isGame ? null : new Uint8Array(ROWS);
  const guildArr = isGame ? null : new Uint8Array(ROWS);
  const shopArr = isGame ? null : new Uint8Array(ROWS);
  const usesArr = isGame ? null : new Uint16Array(ROWS);
  const anchorAArr = isGame ? null : new Float64Array(ROWS);
  const balanceAArr = isGame ? null : new Uint32Array(ROWS);
  const anchorBArr = isGame ? null : new Float64Array(ROWS);
  const balanceBArr = isGame ? null : new Uint32Array(ROWS);
  const nArr = isGame ? null : new Uint16Array(ROWS);

  let capacity = isGame ? 0 : 65_536;
  let evWhichArr = isGame ? null : new Uint8Array(capacity);
  let evNowArr = isGame ? null : new Float64Array(capacity);
  let evRawArr = isGame ? null : new Uint32Array(capacity);

  let totalEvents = 0;
  let totalOutputs = 0;

  for (let i = 0; i < ROWS; ++i) {
    if (uintBounded(9, 1, ROWS, 'id') !== i + 1) throw Error('Invalid row ID');
    const ca = uintBounded(9, 0, 3, 'ca');
    const cb = uintBounded(9, 0, 3, 'cb');
    const guild = uintBounded(9, 0, 100, 'guild');
    const shop = uintBounded(9, 0, 100, 'shop');
    const uses = uintBounded(9, 0, 4096, 'uses');
    const anchorA = uintBounded(9, 0, MAX_TS, 'anchorA');
    const balanceA = uintBounded(9, 0, MAX_BAL, 'balanceA');
    const anchorB = uintBounded(9, 0, MAX_TS, 'anchorB');
    const balanceB = uintBounded(9, 0, MAX_BAL, 'balanceB');
    const n = parseN();

    totalOutputs += 9 + 10 * n;

    if (!isGame) {
      caArr[i] = ca;
      cbArr[i] = cb;
      guildArr[i] = guild;
      shopArr[i] = shop;
      usesArr[i] = uses;
      anchorAArr[i] = anchorA;
      balanceAArr[i] = balanceA;
      anchorBArr[i] = anchorB;
      balanceBArr[i] = balanceB;
      nArr[i] = n;
      while (totalEvents + n > capacity) {
        capacity *= 2;
        evWhichArr = growArray(evWhichArr, capacity);
        evNowArr = growArray(evNowArr, capacity);
        evRawArr = growArray(evRawArr, capacity);
      }
    }

    const events = isGame ? new Array(n) : null;
    for (let j = 0; j < n; ++j) {
      const lastDelim = j + 1 === n ? 10 : 9;
      const which = uintBounded(9, 0, 1, 'which');
      const now = uintBounded(9, 0, MAX_TS, 'now');
      const raw = uintBounded(lastDelim, 0, MAX_RAW, 'raw');
      if (isGame) {
        events[j] = { which, now, raw };
      } else {
        const idx = totalEvents++;
        evWhichArr[idx] = which;
        evNowArr[idx] = now;
        evRawArr[idx] = raw;
      }
    }

    if (isGame) {
      rows[i] = {
        a: { type: groups[ca][0], anchor: anchorA, balance: balanceA },
        b: { type: groups[cb][1], anchor: anchorB, balance: balanceB },
        guild,
        shop,
        uses,
        events,
      };
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');

  if (isGame) {
    return { rows, totalOutputs };
  }
  return {
    ca: caArr,
    cb: cbArr,
    guild: guildArr,
    shop: shopArr,
    uses: usesArr,
    anchorA: anchorAArr,
    balanceA: balanceAArr,
    anchorB: anchorBArr,
    balanceB: balanceBArr,
    n: nArr,
    evWhich: evWhichArr,
    evNow: evNowArr,
    evRaw: evRawArr,
    totalOutputs,
  };
}

function runGame(state, outputs) {
  const { rows } = state;
  let offset = 0;
  for (let i = 0; i < ROWS; ++i) {
    const input = rows[i];
    history(input, outputs, offset);
    offset += 9 + 10 * input.events.length;
  }
}

function runNumeric(state, outputs) {
  const {
    ca: inCa,
    cb: inCb,
    guild: inGuild,
    shop: inShop,
    uses: inUses,
    anchorA: inAnchorA,
    balanceA: inBalanceA,
    anchorB: inAnchorB,
    balanceB: inBalanceB,
    n: inN,
    evWhich,
    evNow,
    evRaw,
  } = state;

  let evIdx = 0;
  let outOffset = 0;

  for (let i = 0; i < ROWS; ++i) {
    const windowsPerDay = 24 / 12;
    const capA = (inCa[i] === 0 ? 14_000 : 20_000) / windowsPerDay;
    const capB = (inCb[i] === 0 ? 14_000 : 20_000) / windowsPerDay;
    const guild = inGuild[i];
    const shop = inShop[i];
    const n = inN[i];

    let anchorA = inAnchorA[i];
    let balanceA = inBalanceA[i];
    let anchorB = inAnchorB[i];
    let balanceB = inBalanceB[i];
    let remaining = inUses[i];

    outputs[outOffset++] = windowsPerDay;
    outputs[outOffset++] = capA;
    outputs[outOffset++] = capB;
    outputs[outOffset++] = n;

    for (let j = 0; j < n; ++j) {
      const which = evWhich[evIdx];
      const now = evNow[evIdx];
      const raw = evRaw[evIdx];
      evIdx++;

      const spent = remaining > 0 ? 1 : 0;
      remaining -= spent;

      let anchor = which !== 0 ? anchorB : anchorA;
      let balance = which !== 0 ? balanceB : balanceA;
      const cap = which !== 0 ? capB : capA;

      const reset = now - anchor >= WINDOW_MS ? 1 : 0;
      if (reset !== 0) {
        anchor = now;
        balance = 0;
      }

      let efficiency = 0;
      let base = 0;
      if (balance < cap) {
        const ratio = balance / cap;
        const decayed = 1 - ratio * ratio;
        efficiency = decayed > 0 ? decayed : 0;
        base = Math.round(raw * efficiency);
      }

      const sumBoost = guild / 100 + (spent !== 0 ? shop / 100 : 0);
      const bonus = sumBoost < 0.5 ? sumBoost : 0.5;
      const adjusted = bonus > 0 ? Math.floor(base * (1 + bonus)) : base;
      const charXp = Math.floor(adjusted * 0.3);

      balance += base;
      const atCap = balance >= cap ? 1 : 0;

      if (which !== 0) {
        anchorB = anchor;
        balanceB = balance;
      } else {
        anchorA = anchor;
        balanceA = balance;
      }

      outputs[outOffset++] = reset;
      outputs[outOffset++] = anchor;
      outputs[outOffset++] = balance;
      outputs[outOffset++] = base;
      outputs[outOffset++] = adjusted;
      outputs[outOffset++] = charXp;
      outputs[outOffset++] = atCap;
      outputs[outOffset++] = spent;
      outputs[outOffset++] = remaining;
      outputs[outOffset++] = efficiency;
    }

    outputs[outOffset++] = anchorA;
    outputs[outOffset++] = balanceA;
    outputs[outOffset++] = anchorB;
    outputs[outOffset++] = balanceB;
    outputs[outOffset++] = remaining;
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  let offset = 0;
  for (let i = 0; i < ROWS; ++i) {
    sum +=
      outputs[offset] +
      outputs[offset + 1] +
      outputs[offset + 2] +
      outputs[offset + 3];
    const n = outputs[offset + 3];
    offset += 4;
    for (let j = 0; j < n; ++j) {
      const effPos = offset + 9;
      const u = effPos * 2;
      const effChk = (outputU32[u] ^ outputU32[u + 1]) >>> 0;
      sum +=
        outputs[offset] +
        outputs[offset + 1] +
        outputs[offset + 2] +
        outputs[offset + 3] +
        outputs[offset + 4] +
        outputs[offset + 5] +
        outputs[offset + 6] +
        outputs[offset + 7] +
        outputs[offset + 8] +
        effChk;
      offset += 10;
    }
    sum +=
      outputs[offset] +
      outputs[offset + 1] +
      outputs[offset + 2] +
      outputs[offset + 3] +
      outputs[offset + 4];
    offset += 5;
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('grants.node.tsv', 'w');
  let text = '';
  let offset = 0;
  try {
    for (let i = 0; i < ROWS; ++i) {
      const n = outputs[offset + 3];
      let line =
        (i + 1) + '\t' +
        outputs[offset] + '\t' +
        outputs[offset + 1] + '\t' +
        outputs[offset + 2] + '\t' +
        n;
      offset += 4;
      for (let j = 0; j < n; ++j) {
        line +=
          '\t' + outputs[offset] +
          '\t' + outputs[offset + 1] +
          '\t' + outputs[offset + 2] +
          '\t' + outputs[offset + 3] +
          '\t' + outputs[offset + 4] +
          '\t' + outputs[offset + 5] +
          '\t' + outputs[offset + 6] +
          '\t' + outputs[offset + 7] +
          '\t' + outputs[offset + 8] +
          '\t' + outputU64[offset + 9];
        offset += 10;
      }
      line +=
        '\t' + outputs[offset] +
        '\t' + outputs[offset + 1] +
        '\t' + outputs[offset + 2] +
        '\t' + outputs[offset + 3] +
        '\t' + outputs[offset + 4] + '\n';
      offset += 5;
      text += line;
      if (text.length >= 65536 || i + 1 === ROWS) {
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
const outputs = new Float64Array(state.totalOutputs).fill(-1);
const outputU32 = new Uint32Array(outputs.buffer, outputs.byteOffset, outputs.length * 2);
const outputU64 = new BigUint64Array(outputs.buffer, outputs.byteOffset, outputs.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    if (isGame) {
      runGame(state, outputs);
    } else {
      runNumeric(state, outputs);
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
