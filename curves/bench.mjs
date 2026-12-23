// Node 24 benchmark worker for exploration probability estimation (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { estimate } from './game.mjs';

const ROWS = 100_000;
const IN_U32_STRIDE = 7;
const IN_F64_STRIDE = 6;
const OUT_F64_STRIDE = 7;
const MAX_U64 = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node curves/bench.mjs <game|numeric>');
}

function parse() {
  const inU32 = new Uint32Array(ROWS * IN_U32_STRIDE);
  const inF64 = new Float64Array(ROWS * IN_F64_STRIDE);
  const data = readFileSync('estimate.in');
  const bitsBuf = new ArrayBuffer(8);
  const bitsView = new DataView(bitsBuf);
  let at = 0;

  function parseUint(delimiter, max) {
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

  function parseUintBounded(delimiter, min, max) {
    const val = parseUint(delimiter, max);
    if (val < min) throw Error(`Field below minimum ${min}: ${val}`);
    return val;
  }

  function parseF64Bits(delimiter, min, max) {
    let bits = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      bits = bits * 10n + BigInt(data[at++] - 48);
      if (bits > MAX_U64) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, bits, true);
    const val = bitsView.getFloat64(0, true);
    if (!Number.isFinite(val) || Object.is(val, -0) || val < min || val > max) {
      throw Error(`Float field out of bounds or invalid: ${val} (bits=${bits})`);
    }
    return val;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (parseUint(9, ROWS) !== i + 1) throw Error('Invalid row ID');
    const u = i * IN_U32_STRIDE;
    const f = i * IN_F64_STRIDE;

    inU32[u] = parseUintBounded(9, 0, 2500);          // n
    inF64[f] = parseF64Bits(9, -1, 400);              // exit
    inU32[u + 1] = parseUintBounded(9, 0, 1);         // numeric
    inU32[u + 2] = parseUintBounded(9, 0, 1);         // sp
    inF64[f + 1] = parseF64Bits(9, 0, 1000);          // spawn
    inU32[u + 3] = parseUintBounded(9, 0, 1);         // sip
    inF64[f + 2] = parseF64Bits(9, 0, 1000);          // site
    inU32[u + 4] = parseUintBounded(9, 0, 1);         // rp
    inF64[f + 3] = parseF64Bits(9, 0, 1000);          // resource
    inU32[u + 5] = parseUintBounded(9, 0, 1);         // cp
    inF64[f + 4] = parseF64Bits(9, -1, 20);           // cache
    inU32[u + 6] = parseUintBounded(9, 0, 1);         // lp
    inF64[f + 5] = parseF64Bits(10, -1, 20);          // legacy
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { inU32, inF64 };
}

function cumulative(p, n) {
  if (n === 0 || p <= 0) return 0;
  if (p >= 1) return 1;
  return 1 - Math.pow(1 - p, n);
}

function runGame(inU32, inF64, outN, outF) {
  for (let i = 0; i < ROWS; ++i) {
    const u = i * IN_U32_STRIDE;
    const f = i * IN_F64_STRIDE;
    const v = estimate(
      inU32[u],
      inF64[f],
      inU32[u + 1],
      inU32[u + 2],
      inF64[f + 1],
      inU32[u + 3],
      inF64[f + 2],
      inU32[u + 4],
      inF64[f + 3],
      inU32[u + 5],
      inF64[f + 4],
      inU32[u + 6],
      inF64[f + 5]
    );
    outN[i] = v.turns;
    const o = i * OUT_F64_STRIDE;
    outF[o] = v.ambushChance;
    outF[o + 1] = v.encounterSiteChance;
    outF[o + 2] = v.resourceNodeChance;
    outF[o + 3] = v.hiddenCacheChance;
    outF[o + 4] = v.zoneExitChance;
    outF[o + 5] = v.expectedAmbushes;
    outF[o + 6] = v.expectedEncounterSites;
  }
}

function runNumeric(inU32, inF64, outN, outF) {
  for (let i = 0; i < ROWS; ++i) {
    const u = i * IN_U32_STRIDE;
    const f = i * IN_F64_STRIDE;
    const n = inU32[u];
    const numeric = inU32[u + 1];
    const sp = inU32[u + 2];
    const sip = inU32[u + 3];
    const rp = inU32[u + 4];
    const cp = inU32[u + 5];
    const lp = inU32[u + 6];

    const exit = inF64[f];
    const spawn = sp !== 0 ? inF64[f + 1] : 1;
    const site = numeric === 0 && sip !== 0 ? inF64[f + 2] : 1;
    const resource = numeric === 0 && rp !== 0 ? inF64[f + 3] : 1;
    const cache = numeric !== 0
      ? (lp !== 0 ? inF64[f + 5] : 0.0002)
      : (cp !== 0 ? inF64[f + 4] : 0.0002);

    const ambushRate = 0.005 * spawn;
    const siteRate = 0.0015 * spawn * site;
    const resourceRate = 0.0005 * resource;

    outN[i] = n;
    const o = i * OUT_F64_STRIDE;
    outF[o] = cumulative(ambushRate, n);
    outF[o + 1] = cumulative(siteRate, n);
    outF[o + 2] = cumulative(resourceRate, n);
    outF[o + 3] = cumulative(cache, n);
    outF[o + 4] = cumulative(exit, n);
    outF[o + 5] = ambushRate * n;
    outF[o + 6] = siteRate * n;
  }
}

function checksum(outN, outU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const b = i * 14;
    sum += outN[i] +
      ((outU32[b] ^ outU32[b + 1]) >>> 0) +
      ((outU32[b + 2] ^ outU32[b + 3]) >>> 0) +
      ((outU32[b + 4] ^ outU32[b + 5]) >>> 0) +
      ((outU32[b + 6] ^ outU32[b + 7]) >>> 0) +
      ((outU32[b + 8] ^ outU32[b + 9]) >>> 0) +
      ((outU32[b + 10] ^ outU32[b + 11]) >>> 0) +
      ((outU32[b + 12] ^ outU32[b + 13]) >>> 0);
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outN, outU64) {
  const fd = openSync('estimate.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_F64_STRIDE;
      text += (i + 1) + '\t' +
        outN[i] + '\t' +
        outU64[o] + '\t' +
        outU64[o + 1] + '\t' +
        outU64[o + 2] + '\t' +
        outU64[o + 3] + '\t' +
        outU64[o + 4] + '\t' +
        outU64[o + 5] + '\t' +
        outU64[o + 6] + '\n';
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
const { inU32, inF64 } = parse();
const parseNs = hrtime.bigint() - start;
const outN = new Uint32Array(ROWS).fill(0xffff_ffff);
const outF = new Float64Array(ROWS * OUT_F64_STRIDE).fill(-1);
const outU32 = new Uint32Array(outF.buffer, outF.byteOffset, outF.length * 2);
const outU64 = new BigUint64Array(outF.buffer, outF.byteOffset, outF.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inU32, inF64, outN, outF);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outN, outU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outN, outU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
