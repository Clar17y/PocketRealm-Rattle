// Node 24 benchmark worker for monster prefixes, stats, and generated spell summaries (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { keys, withPrefix } from './game.mjs';

const ROWS = 100_000;
const IN_U32_STRIDE = 9;
const OUT_U32_STRIDE = 14;
const MAX_STAT = 1_000_000;
const U64_MAX = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node prefixes/bench.mjs <game|numeric>');
}

// Weights in order: none(100), weak(15), frail(8), tough(8), gigantic(4),
// swift(6), ferocious(5), shaman(3), venomous(4), ancient(1), spectral(2).
const TOTAL_WEIGHT = 156.0;
const WEIGHTS = new Float64Array([100, 15, 8, 8, 4, 6, 5, 3, 4, 1]);

// Constant binary64 coefficient tables (hundredths divided by 100.0).
const rate = (n) => n / 100;
const HP_RATE = new Float64Array([100, 60, 80, 150, 200, 80, 120, 100, 110, 150, 70].map(rate));
const ACC_RATE = new Float64Array([100, 80, 100, 100, 100, 100, 140, 80, 100, 130, 100].map(rate));
const DEF_RATE = new Float64Array([100, 70, 50, 130, 120, 80, 90, 80, 100, 130, 50].map(rate));
const MDEF_RATE = new Float64Array([100, 70, 50, 130, 120, 80, 90, 130, 100, 130, 150].map(rate));
const EVA_RATE = new Float64Array([100, 100, 50, 100, 50, 200, 100, 100, 100, 130, 300].map(rate));
const DMG_RATE = new Float64Array([100, 70, 100, 110, 130, 95, 140, 80, 100, 130, 60].map(rate));
const XP_RATE = new Float64Array([100, 60, 90, 130, 160, 120, 140, 150, 130, 200, 170].map(rate));
const DROP_RATE = new Float64Array([100, 80, 100, 120, 130, 100, 120, 130, 120, 200, 150].map(rate));

const SPELL_START = new Uint32Array([0, 0, 0, 0, 0, 0, 0, 3, 2, 0, 2]);
const SPELL_INTERVAL = new Uint32Array([0, 0, 0, 0, 0, 0, 0, 3, 4, 0, 2]);
const SPELL_IS_MAX = new Uint8Array([0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0]);
const SPELL_RATE = new Float64Array([0, 0, 0, 0, 0, 0, 0, 120, 90, 0, 80].map(rate));

function parse() {
  const draws = new Float64Array(ROWS);
  const stats = new Uint32Array(ROWS * IN_U32_STRIDE);
  const data = readFileSync('stats.in');
  const view = new DataView(new ArrayBuffer(8));
  let at = 0;

  function uint32(delimiter, max) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > 0xffff_ffff) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    if (n > max) throw Error(`Field out of bounds: ${n}`);
    return n;
  }

  function drawBits(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > U64_MAX) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    view.setBigUint64(0, n);
    const val = view.getFloat64(0);
    if (!Number.isFinite(val) || val < 0 || val >= 1) {
      throw Error(`Draw out of [0,1): ${val}`);
    }
    return val;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9, 0xffff_ffff) !== i + 1) throw Error('Invalid row ID');
    draws[i] = drawBits(9);
    const base = i * IN_U32_STRIDE;
    for (let f = 0; f < 8; ++f) {
      stats[base + f] = uint32(9, MAX_STAT);
    }
    stats[base + 8] = uint32(10, 1);
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { draws, stats };
}

function runGame(inputs, outU32, outDrop) {
  const { draws, stats } = inputs;
  withPrefix((apply) => {
    for (let i = 0; i < ROWS; ++i) {
      const b = i * IN_U32_STRIDE;
      const mob = {
        id: 'm',
        name: 'Probe',
        level: 3,
        hp: stats[b],
        accuracy: stats[b + 1],
        defence: stats[b + 2],
        magicDefence: stats[b + 3],
        evasion: stats[b + 4],
        damageMin: stats[b + 5],
        damageMax: stats[b + 6],
        damageType: stats[b + 8] ? 'magic' : 'physical',
        xpReward: stats[b + 7],
        spellPattern: [],
      };
      const p = apply(mob, draws[i]);
      const k = keys.indexOf(p.mobPrefix);
      if (k < 0) throw Error(`Unknown prefix key: ${p.mobPrefix}`);
      const pattern = p.spellPattern;
      const count = pattern.length;
      const first = count ? pattern[0].round : 0;
      const last = count ? pattern[count - 1].round : 0;
      const spellDamage = count ? pattern[0].damage : 0;

      const o = i * OUT_U32_STRIDE;
      outU32[o] = k;
      outU32[o + 1] = p.hp;
      outU32[o + 2] = p.accuracy;
      outU32[o + 3] = p.defence;
      outU32[o + 4] = p.magicDefence;
      outU32[o + 5] = p.evasion;
      outU32[o + 6] = p.damageMin;
      outU32[o + 7] = p.damageMax;
      outU32[o + 8] = p.xpReward;
      outU32[o + 9] = p.damageType === 'magic' ? 1 : 0;
      outU32[o + 10] = count;
      outU32[o + 11] = first;
      outU32[o + 12] = last;
      outU32[o + 13] = spellDamage;
      outDrop[i] = p.dropChanceMultiplier;
    }
  });
}

function runNumeric(inputs, outU32, outDrop) {
  const { draws, stats } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    let rem = draws[i] * TOTAL_WEIGHT;
    let k = 10;
    for (let j = 0; j < 10; ++j) {
      rem -= WEIGHTS[j];
      if (rem < 0) {
        k = j;
        break;
      }
    }

    const b = i * IN_U32_STRIDE;
    const rawHp = stats[b];
    const rawAcc = stats[b + 1];
    const rawDef = stats[b + 2];
    const rawMdef = stats[b + 3];
    const rawEva = stats[b + 4];
    const rawMin = stats[b + 5];
    const rawMax = stats[b + 6];
    const rawXp = stats[b + 7];
    const rawMagic = stats[b + 8];

    const o = i * OUT_U32_STRIDE;
    if (k === 0) {
      outU32[o] = 0;
      outU32[o + 1] = rawHp;
      outU32[o + 2] = rawAcc;
      outU32[o + 3] = rawDef;
      outU32[o + 4] = rawMdef;
      outU32[o + 5] = rawEva;
      outU32[o + 6] = rawMin;
      outU32[o + 7] = rawMax;
      outU32[o + 8] = rawXp;
      outU32[o + 9] = rawMagic;
      outU32[o + 10] = 0;
      outU32[o + 11] = 0;
      outU32[o + 12] = 0;
      outU32[o + 13] = 0;
      outDrop[i] = 1.0;
      continue;
    }

    const hp = Math.max(1, Math.floor(rawHp * HP_RATE[k]));
    const acc = Math.floor(rawAcc * ACC_RATE[k]);
    const def = Math.floor(rawDef * DEF_RATE[k]);
    const mdef = Math.floor(rawMdef * MDEF_RATE[k]);
    const eva = Math.floor(rawEva * EVA_RATE[k]);
    const dRate = DMG_RATE[k];
    const dmgMin = Math.max(1, Math.floor(rawMin * dRate));
    const dmgMax = Math.max(dmgMin, Math.max(1, Math.floor(rawMax * dRate)));
    const xp = Math.max(1, Math.floor(rawXp * XP_RATE[k]));
    const magic = (k === 7 || k === 10) ? 1 : rawMagic;

    const start = SPELL_START[k];
    let count = 0;
    let first = 0;
    let last = 0;
    let spellDamage = 0;
    if (start !== 0) {
      const interval = SPELL_INTERVAL[k];
      count = 1 + Math.trunc((100 - start) / interval);
      first = start;
      last = start + (count - 1) * interval;
      const base = SPELL_IS_MAX[k] ? dmgMax : ((dmgMin + dmgMax) >>> 1);
      spellDamage = Math.max(1, Math.floor(base * SPELL_RATE[k]));
    }

    outU32[o] = k;
    outU32[o + 1] = hp;
    outU32[o + 2] = acc;
    outU32[o + 3] = def;
    outU32[o + 4] = mdef;
    outU32[o + 5] = eva;
    outU32[o + 6] = dmgMin;
    outU32[o + 7] = dmgMax;
    outU32[o + 8] = xp;
    outU32[o + 9] = magic;
    outU32[o + 10] = count;
    outU32[o + 11] = first;
    outU32[o + 12] = last;
    outU32[o + 13] = spellDamage;
    outDrop[i] = DROP_RATE[k];
  }
}

function checksum(outU32, dropU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_U32_STRIDE;
    const d = i * 2;
    const dropXor = (dropU32[d] ^ dropU32[d + 1]) >>> 0;
    sum += outU32[o] + outU32[o + 1] + outU32[o + 2] + outU32[o + 3] +
      outU32[o + 4] + outU32[o + 5] + outU32[o + 6] + outU32[o + 7] +
      outU32[o + 8] + outU32[o + 9] + outU32[o + 10] + outU32[o + 11] +
      outU32[o + 12] + outU32[o + 13] + dropXor;
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outU32, dropU64) {
  const fd = openSync('stats.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_U32_STRIDE;
      text += (i + 1) + '\t' +
        outU32[o] + '\t' + outU32[o + 1] + '\t' + outU32[o + 2] + '\t' +
        outU32[o + 3] + '\t' + outU32[o + 4] + '\t' + outU32[o + 5] + '\t' +
        outU32[o + 6] + '\t' + outU32[o + 7] + '\t' + outU32[o + 8] + '\t' +
        outU32[o + 9] + '\t' + dropU64[i] + '\t' + outU32[o + 10] + '\t' +
        outU32[o + 11] + '\t' + outU32[o + 12] + '\t' + outU32[o + 13] + '\n';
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
const outU32 = new Uint32Array(ROWS * OUT_U32_STRIDE).fill(1);
const outDrop = new Float64Array(ROWS).fill(-1);
const dropU32 = new Uint32Array(outDrop.buffer, outDrop.byteOffset, outDrop.length * 2);
const dropU64 = new BigUint64Array(outDrop.buffer, outDrop.byteOffset, outDrop.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inputs, outU32, outDrop);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outU32, dropU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outU32, dropU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
