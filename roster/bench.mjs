// Node 24 benchmark worker for stable tier filtering and travel selection (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { travel, withPicker } from './game.mjs';

const ROWS = 50_000;
const MAX_TIERS = 64;
const MAX_MOBS = 4096;
const MAX_TIER_KEY = 1_000_000;
const U64_MAX = 0xffff_ffff_ffff_ffffn;

const modeArg = process.argv[2];
if ((modeArg !== 'game' && modeArg !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node roster/bench.mjs <game|numeric>');
}
const isGame = modeArg === 'game';

function parse() {
  const data = readFileSync('trip.in');
  const bitsView = new DataView(new ArrayBuffer(8));
  const progresses = new Float64Array(ROWS);
  const draws = new Float64Array(ROWS);
  const mobCounts = new Uint32Array(ROWS);
  const mobOffsets = new Uint32Array(ROWS);

  const configs = isGame ? new Array(ROWS) : null;
  const mobLists = isGame ? new Array(ROWS) : null;

  const tierCounts = isGame ? null : new Uint32Array(ROWS);
  const tierOffsets = isGame ? null : new Uint32Array(ROWS);
  let tierKeys = isGame ? null : new Uint32Array(ROWS * 8);
  let tierThresholds = isGame ? null : new Float64Array(ROWS * 8);
  let mobTiers = isGame ? null : new Uint32Array(1 << 20);
  let mobWeights = isGame ? null : new Float64Array(1 << 20);
  let totalTiers = 0;
  let totalMobs = 0;
  const seenKeys = new Uint32Array(MAX_TIERS);
  let at = 0;

  function uint32(delimiter, min, max) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > max) throw Error('Integer out of bounds in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter || n < min) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function uint32MobCount() {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_MOBS) throw Error('Integer out of bounds in TSV');
    }
    const expectedDelim = n === 0 ? 10 : 9;
    if (at === start || at >= data.length || data[at++] !== expectedDelim) {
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
    return val;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9, 1, ROWS) !== i + 1) throw Error('Invalid row ID');
    progresses[i] = float64Bits(9, -100, 200, false);
    draws[i] = float64Bits(9, 0, 1, true);
    const tCount = uint32(9, 0, MAX_TIERS);

    if (isGame) {
      const config = {};
      for (let t = 0; t < tCount; ++t) {
        const key = uint32(9, 1, MAX_TIER_KEY);
        for (let k = 0; k < t; ++k) {
          if (seenKeys[k] === key) throw Error('Duplicate tier key in row');
        }
        seenKeys[t] = key;
        config[key] = float64Bits(9, -100, 200, false);
      }
      configs[i] = config;
    } else {
      tierCounts[i] = tCount;
      tierOffsets[i] = totalTiers;
      while (totalTiers + tCount > tierKeys.length) {
        const nextK = new Uint32Array(tierKeys.length * 2);
        nextK.set(tierKeys);
        tierKeys = nextK;
        const nextT = new Float64Array(tierThresholds.length * 2);
        nextT.set(tierThresholds);
        tierThresholds = nextT;
      }
      for (let t = 0; t < tCount; ++t) {
        const key = uint32(9, 1, MAX_TIER_KEY);
        for (let k = 0; k < t; ++k) {
          if (seenKeys[k] === key) throw Error('Duplicate tier key in row');
        }
        seenKeys[t] = key;
        tierKeys[totalTiers] = key;
        tierThresholds[totalTiers] = float64Bits(9, -100, 200, false);
        totalTiers++;
      }
    }

    const mCount = uint32MobCount();
    mobCounts[i] = mCount;
    mobOffsets[i] = totalMobs;

    if (isGame) {
      const list = new Array(mCount);
      for (let j = 0; j < mCount; ++j) {
        const tier = uint32(9, 1, MAX_TIER_KEY);
        const weight = float64Bits(j + 1 === mCount ? 10 : 9, -1_000_000, 1_000_000, false);
        list[j] = { index: j + 1, explorationTier: tier, encounterWeight: weight };
      }
      mobLists[i] = list;
      totalMobs += mCount;
    } else {
      while (totalMobs + mCount > mobTiers.length) {
        const nextT = new Uint32Array(mobTiers.length * 2);
        nextT.set(mobTiers);
        mobTiers = nextT;
        const nextW = new Float64Array(mobWeights.length * 2);
        nextW.set(mobWeights);
        mobWeights = nextW;
      }
      for (let j = 0; j < mCount; ++j) {
        mobTiers[totalMobs] = uint32(9, 1, MAX_TIER_KEY);
        mobWeights[totalMobs] = float64Bits(j + 1 === mCount ? 10 : 9, -1_000_000, 1_000_000, false);
        totalMobs++;
      }
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');

  return isGame
    ? { progresses, draws, mobCounts, mobOffsets, configs, mobLists, totalMobs }
    : {
        progresses,
        draws,
        mobCounts,
        mobOffsets,
        tierCounts,
        tierOffsets,
        tierKeys: tierKeys.subarray(0, totalTiers),
        tierThresholds: tierThresholds.subarray(0, totalTiers),
        mobTiers: mobTiers.subarray(0, totalMobs),
        mobWeights: mobWeights.subarray(0, totalMobs),
        totalMobs,
      };
}

function runGame(inputs, out) {
  const { progresses, draws, mobOffsets, configs, mobLists } = inputs;
  const { outTop, outCount, outTotal, outHit, outChosen, outUsed, outPairIndices, outPairWeights } = out;
  withPicker((pick) => {
    for (let i = 0; i < ROWS; ++i) {
      const res = travel(progresses[i], draws[i], configs[i], mobLists[i], pick);
      const kept = res.kept;
      const n = kept.length;
      outTop[i] = res.top;
      outCount[i] = n;
      outTotal[i] = res.total;
      outHit[i] = res.hit;
      outChosen[i] = res.chosen;
      outUsed[i] = res.used;
      const base = mobOffsets[i];
      for (let j = 0; j < n; ++j) {
        const m = kept[j];
        outPairIndices[base + j] = m.index;
        outPairWeights[base + j] = m.encounterWeight;
      }
    }
  });
}

function runNumeric(inputs, out) {
  const {
    progresses,
    draws,
    mobCounts,
    mobOffsets,
    tierCounts,
    tierOffsets,
    tierKeys,
    tierThresholds,
    mobTiers,
    mobWeights,
  } = inputs;
  const {
    outTop,
    outCount,
    outTotal,
    outHit,
    outChosen,
    outUsed,
    outPairIndices,
    outPairWeights,
    unlockedScratch,
  } = out;

  for (let i = 0; i < ROWS; ++i) {
    const progress = progresses[i];
    const tStart = tierOffsets[i];
    const tEnd = tStart + tierCounts[i];

    let top = 0;
    let unlockedCount = 0;
    for (let t = tStart; t < tEnd; ++t) {
      if (tierThresholds[t] <= progress) {
        const key = tierKeys[t];
        unlockedScratch[unlockedCount++] = key;
        if (key > top) top = key;
      }
    }

    const mCount = mobCounts[i];
    const mStart = mobOffsets[i];
    let n = 0;
    let hasOtherTier = false;

    if (unlockedCount > 0 && mCount > 0) {
      for (let j = 0; j < mCount; ++j) {
        const tier = mobTiers[mStart + j];
        let unlocked = false;
        for (let k = 0; k < unlockedCount; ++k) {
          if (unlockedScratch[k] === tier) {
            unlocked = true;
            break;
          }
        }
        if (unlocked) {
          if (tier !== top) hasOtherTier = true;
          outPairIndices[mStart + n] = j + 1;
          outPairWeights[mStart + n] = mobWeights[mStart + j];
          n++;
        }
      }
    }

    let total = 0;
    if (n > 0) {
      if (hasOtherTier) {
        for (let j = 0; j < n; ++j) {
          const origIdx = outPairIndices[mStart + j] - 1;
          if (mobTiers[mStart + origIdx] === top) {
            outPairWeights[mStart + j] *= 2;
          }
        }
      }
      for (let j = 0; j < n; ++j) {
        const w = outPairWeights[mStart + j];
        total += w > 0 ? w : 0;
      }
    }

    let hit = 0;
    let used = 0;
    if (total > 0) {
      used = 1;
      let remaining = draws[i] * total;
      hit = n;
      for (let j = 0; j < n; ++j) {
        const w = outPairWeights[mStart + j];
        remaining -= w > 0 ? w : 0;
        if (remaining <= 0) {
          hit = j + 1;
          break;
        }
      }
    }

    const chosen = hit !== 0 ? outPairIndices[mStart + hit - 1] : n > 0 ? outPairIndices[mStart] : 0;

    outTop[i] = top;
    outCount[i] = n;
    outTotal[i] = total;
    outHit[i] = hit;
    outChosen[i] = chosen;
    outUsed[i] = used;
  }
}

function checksum(inputs, out) {
  const { mobOffsets } = inputs;
  const { outTop, outCount, outTotalU32, outHit, outChosen, outUsed, outPairIndices, outPairWeightsU32 } = out;
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const n = outCount[i];
    const tu = i * 2;
    const totalXor = (outTotalU32[tu] ^ outTotalU32[tu + 1]) >>> 0;
    sum += outTop[i] + n + totalXor + outHit[i] + outChosen[i] + outUsed[i];
    const base = mobOffsets[i];
    for (let j = 0; j < n; ++j) {
      const idx = base + j;
      const wu = idx * 2;
      const wXor = (outPairWeightsU32[wu] ^ outPairWeightsU32[wu + 1]) >>> 0;
      sum += outPairIndices[idx] + wXor;
    }
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(inputs, out) {
  const { mobOffsets } = inputs;
  const { outTop, outCount, outTotalU64, outHit, outChosen, outUsed, outPairIndices, outPairWeightsU64 } = out;
  const fd = openSync('trip.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const n = outCount[i];
      text +=
        (i + 1) + '\t' +
        outTop[i] + '\t' +
        n + '\t' +
        outTotalU64[i] + '\t' +
        outHit[i] + '\t' +
        outChosen[i] + '\t' +
        outUsed[i];
      const base = mobOffsets[i];
      for (let j = 0; j < n; ++j) {
        const idx = base + j;
        text += '\t' + outPairIndices[idx] + '\t' + outPairWeightsU64[idx];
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

const runBatch = isGame ? runGame : runNumeric;

writeSync(1, 'START\n');
const start = hrtime.bigint();
const inputs = parse();
const parseNs = hrtime.bigint() - start;

const outTotal = new Float64Array(ROWS).fill(-1);
const outPairWeights = new Float64Array(inputs.totalMobs).fill(-1);
const out = {
  outTop: new Uint32Array(ROWS).fill(0xffff_ffff),
  outCount: new Uint32Array(ROWS).fill(0xffff_ffff),
  outTotal,
  outTotalU32: new Uint32Array(outTotal.buffer, outTotal.byteOffset, outTotal.length * 2),
  outTotalU64: new BigUint64Array(outTotal.buffer, outTotal.byteOffset, outTotal.length),
  outHit: new Uint32Array(ROWS).fill(0xffff_ffff),
  outChosen: new Uint32Array(ROWS).fill(0xffff_ffff),
  outUsed: new Uint32Array(ROWS).fill(0xffff_ffff),
  outPairIndices: new Uint32Array(inputs.totalMobs).fill(0xffff_ffff),
  outPairWeights,
  outPairWeightsU32: new Uint32Array(outPairWeights.buffer, outPairWeights.byteOffset, outPairWeights.length * 2),
  outPairWeightsU64: new BigUint64Array(outPairWeights.buffer, outPairWeights.byteOffset, outPairWeights.length),
  unlockedScratch: new Uint32Array(MAX_TIERS).fill(0xffff_ffff),
};

writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inputs, out);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(inputs, out) + '\n');
  } else if (command === 'DUMP') {
    dump(inputs, out);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
