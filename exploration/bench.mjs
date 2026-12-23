// Node 24 benchmark worker for whole linked exploration tapes (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { engine, getScaledZoneExitChance } from './game.mjs';

const ROWS = 4096;
const MAX_TURNS = 2500;
const FLOAT_STRIDE = 6;
const U64_MAX = 0xffff_ffff_ffff_ffffn;

const OUTCOME_BITS = {
  ambush: 1,
  encounter_site: 2,
  resource_node: 4,
  hidden_cache: 8,
  zone_exit: 16,
  event_discovery: 32,
};

const modeArg = process.argv[2];
if ((modeArg !== 'game' && modeArg !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node exploration/bench.mjs <game|numeric>');
}

function parse() {
  const data = readFileSync('tours.in');
  const bitsView = new DataView(new ArrayBuffer(8));
  const turns = new Uint32Array(ROWS);
  const cachePresent = new Uint8Array(ROWS);
  const floats = new Float64Array(ROWS * FLOAT_STRIDE);
  const drawOffsets = new Uint32Array(ROWS);
  const outOffsets = new Uint32Array(ROWS);
  let draws = new Float64Array(1 << 20);
  let totalDraws = 0;
  let totalOutputs = 0;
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
    const n = uint32(9, MAX_TURNS);
    turns[i] = n;

    const f = i * FLOAT_STRIDE;
    floats[f] = float64Bits(9, 0, 1000);
    floats[f + 1] = float64Bits(9, 0, 1000);
    floats[f + 2] = float64Bits(9, 0, 1000);
    cachePresent[i] = uint32(9, 1);
    floats[f + 3] = float64Bits(9, -1, 20);
    floats[f + 4] = float64Bits(9, -1, 20);
    floats[f + 5] = float64Bits(n === 0 ? 10 : 9, -100, 200);

    const drawCount = 6 * n;
    drawOffsets[i] = totalDraws;
    while (totalDraws + drawCount > draws.length) {
      const next = new Float64Array(draws.length * 2);
      next.set(draws);
      draws = next;
    }
    for (let d = 0; d < drawCount; ++d) {
      draws[totalDraws++] = float64Bits(d + 1 === drawCount ? 10 : 9, 0, 1, true);
    }

    outOffsets[i] = totalOutputs;
    totalOutputs += 3 + n;
  }

  if (at !== data.length) throw Error('Unexpected trailing data');

  return {
    turns,
    cachePresent,
    floats,
    drawOffsets,
    outOffsets,
    draws: draws.subarray(0, totalDraws),
    totalOutputs,
  };
}

function runGame(inputs, outputs) {
  const { turns, cachePresent, floats, drawOffsets, outOffsets, draws } = inputs;
  const originalRandom = Math.random;
  const options = {
    spawnRateMultiplier: 1,
    encounterSiteRateMultiplier: 1,
    resourceNodeRateMultiplier: 1,
    hiddenCacheChanceOverride: null,
  };
  let cursor = 0;
  let cursorLimit = 0;

  Math.random = () => {
    if (cursor >= cursorLimit) throw Error('Tape exhausted');
    return draws[cursor++];
  };

  try {
    for (let i = 0; i < ROWS; ++i) {
      const n = turns[i];
      const f = i * FLOAT_STRIDE;
      options.spawnRateMultiplier = floats[f];
      options.encounterSiteRateMultiplier = floats[f + 1];
      options.resourceNodeRateMultiplier = floats[f + 2];
      options.hiddenCacheChanceOverride = cachePresent[i] ? floats[f + 3] : null;

      const scaledExit = getScaledZoneExitChance(floats[f + 4], floats[f + 5]);
      const drawStart = drawOffsets[i];
      cursor = drawStart;
      cursorLimit = drawStart + 6 * n;

      const outcomes = engine.simulateExploration(n, scaledExit || null, options);
      const used = cursor - drawStart;

      const o = outOffsets[i];
      const maskStart = o + 3;
      outputs.fill(0, maskStart, maskStart + n);

      let exitOccurred = false;
      let eventOccurred = false;
      for (let j = 0; j < outcomes.length; ++j) {
        const entry = outcomes[j];
        const bit = OUTCOME_BITS[entry.type];
        if (bit === 16) exitOccurred = true;
        else if (bit === 32) eventOccurred = true;
        outputs[maskStart + entry.turnOccurred - 1] |= bit;
      }

      outputs[o] = used;
      outputs[o + 1] = scaledExit > 0 && !exitOccurred ? 1 : 0;
      outputs[o + 2] = eventOccurred ? 0 : 1;
    }
  } finally {
    Math.random = originalRandom;
  }
}

function runNumeric(inputs, outputs) {
  const { turns, cachePresent, floats, drawOffsets, outOffsets, draws } = inputs;
  for (let i = 0; i < ROWS; ++i) {
    const n = turns[i];
    const f = i * FLOAT_STRIDE;
    const spawn = floats[f];
    const siteFactor = floats[f + 1];
    const resourceFactor = floats[f + 2];
    const cacheChance = cachePresent[i] ? floats[f + 3] : 0.0002;
    const baseExit = floats[f + 4];
    const percent = floats[f + 5];

    let exitChance = 0;
    if (baseExit > 0) {
      if (percent <= 50) {
        exitChance = baseExit;
      } else {
        const rawProgress = (percent - 50) / 50;
        const progress = rawProgress < 1 ? rawProgress : 1;
        exitChance = baseExit * (1 + 19 * progress * progress);
      }
    }

    const ambushChance = 0.005 * spawn;
    const siteChance = 0.0015 * spawn * siteFactor;
    const resourceChance = 0.0005 * resourceFactor;

    const drawStart = drawOffsets[i];
    let cursor = drawStart;
    let exitActive = exitChance > 0;
    let eventActive = true;
    const o = outOffsets[i];
    let maskAt = o + 3;

    for (let t = 0; t < n; ++t) {
      let mask = 0;
      if (draws[cursor++] < ambushChance) mask |= 1;
      if (draws[cursor++] < siteChance) mask |= 2;
      if (draws[cursor++] < resourceChance) mask |= 4;
      if (draws[cursor++] < cacheChance) mask |= 8;
      if (exitActive) {
        if (draws[cursor++] < exitChance) {
          mask |= 16;
          exitActive = false;
        }
      }
      if (eventActive) {
        if (draws[cursor++] < 0.0001) {
          mask |= 32;
          eventActive = false;
        }
      }
      outputs[maskAt++] = mask;
    }

    outputs[o] = cursor - drawStart;
    outputs[o + 1] = exitActive ? 1 : 0;
    outputs[o + 2] = eventActive ? 1 : 0;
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

function dump(inputs, outputs) {
  const { turns, outOffsets } = inputs;
  const fd = openSync('tours.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = outOffsets[i];
      const n = turns[i];
      text += (i + 1) + '\t' + outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2];
      for (let t = 0; t < n; ++t) {
        text += '\t' + outputs[o + 3 + t];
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

const runBatch = modeArg === 'game' ? runGame : runNumeric;

writeSync(1, 'START\n');
const start = hrtime.bigint();
const inputs = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Uint32Array(inputs.totalOutputs).fill(0xffff_ffff);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(inputs, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(inputs, outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
