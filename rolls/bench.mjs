// Node 24 benchmark worker for paired gathering and crafting rolls (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { gem, craft, equipment, resource, multiplier, tiers } from './game.mjs';

const ROWS = 240_000;
const IN_U32_STRIDE = 5;
const OUT_STRIDE = 12;
const MAX_DRAW_BITS = 4607182418800017407n;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node rolls/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [0, 100],       // skill
  [0, 100],       // need
  [0, 1_000_000], // luck
  [0, 1],         // champion
  [0, 1],         // eligible
];

function parse() {
  const u32Inputs = new Uint32Array(ROWS * IN_U32_STRIDE);
  const draws = new Float64Array(ROWS);
  const scratchBuf = new ArrayBuffer(8);
  const scratchDv = new DataView(scratchBuf);
  const data = readFileSync('roll.in');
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

  function uint64(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > MAX_DRAW_BITS) throw Error('drawBits out of bounds');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * IN_U32_STRIDE;
    for (let f = 0; f < IN_U32_STRIDE; ++f) {
      const value = uint32(9);
      const [min, max] = BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      u32Inputs[base + f] = value;
    }
    const drawBits = uint64(10);
    scratchDv.setBigUint64(0, drawBits, true);
    draws[i] = scratchDv.getFloat64(0, true);
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { u32Inputs, draws };
}

function runGame(u32Inputs, draws, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_U32_STRIDE;
    const skill = u32Inputs[b];
    const need = u32Inputs[b + 1];
    const luck = u32Inputs[b + 2];
    const champion = u32Inputs[b + 3];
    const eligible = u32Inputs[b + 4];
    const draw = draws[i];
    const factor = multiplier(champion);

    const g = gem.rollGemCrit(
      { skillLevel: skill, nodeLevel: need, luckStat: luck, championMultiplier: factor },
      draw,
    );
    const input = {
      skillLevel: skill,
      requiredLevel: need,
      luckStat: luck,
      championMultiplier: factor,
      ...(eligible ? equipment : resource),
    };
    const preCrit = craft.calculateCritChance(skill, need, luck);
    const preRare = craft.calculateRareCraftChance(skill, need, luck);
    const preEpic = craft.calculateEpicCraftChance(skill, need, luck);
    const c = craft.calculateCraftingCrit(input, {
      critRoll: draw,
      statRoll: 0,
      bonusPercentRoll: 0,
    });

    const tier = tiers.indexOf(c.rarity);
    const success = c.isCrit ? 1 : 0;
    const initial = eligible + 2 * success;
    const totalDraws = initial + 2 * tier;

    const o = i * OUT_STRIDE;
    outputs[o] = g.critChance;
    outputs[o + 1] = g.isCrit ? 1 : 0;
    outputs[o + 2] = preCrit;
    outputs[o + 3] = preRare;
    outputs[o + 4] = preEpic;
    outputs[o + 5] = c.critChance;
    outputs[o + 6] = c.rareCraftChance;
    outputs[o + 7] = c.epicCraftChance;
    outputs[o + 8] = tier;
    outputs[o + 9] = success;
    outputs[o + 10] = initial;
    outputs[o + 11] = totalDraws;
  }
}

function runNumeric(u32Inputs, draws, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_U32_STRIDE;
    const skill = u32Inputs[b];
    const need = u32Inputs[b + 1];
    const luck = u32Inputs[b + 2];
    const champion = u32Inputs[b + 3];
    const eligible = u32Inputs[b + 4];
    const draw = draws[i];
    const factor = champion !== 0 ? 1.1 : 1;

    const gemDelta = skill > need ? skill - need : 0;
    const gemRaw = (0.03 + gemDelta * 0.005) + luck * 0.003;
    const gemChance = Math.min(gemRaw * factor, 0.25);
    const gemWin = draw < gemChance ? 1 : 0;

    const delta = skill - need;
    const preCrit = Math.max(0.01, Math.min(0.5, (0.05 + delta * 0.01) + luck * 0.002));
    const preRare = Math.max(0, Math.min(0.04, (0.005 + delta * 0.001) + luck * 0.0005));
    const preEpic = Math.max(0, Math.min(0.004, (0.0005 + delta * 0.0001) + luck * 0.00005));

    const finalCrit = Math.max(0.01, Math.min(0.5, preCrit * factor));
    const finalRare = Math.max(0, Math.min(0.04, preRare * factor));
    const finalEpic = Math.max(0, Math.min(0.004, preEpic * factor));

    let tier = 0;
    if (eligible !== 0 && draw < finalCrit) {
      if (draw < finalEpic) tier = 3;
      else if (draw < finalRare) tier = 2;
      else tier = 1;
    }
    const success = tier > 0 ? 1 : 0;
    const initial = eligible + 2 * success;
    const totalDraws = initial + 2 * tier;

    const o = i * OUT_STRIDE;
    outputs[o] = gemChance;
    outputs[o + 1] = gemWin;
    outputs[o + 2] = preCrit;
    outputs[o + 3] = preRare;
    outputs[o + 4] = preEpic;
    outputs[o + 5] = finalCrit;
    outputs[o + 6] = finalRare;
    outputs[o + 7] = finalEpic;
    outputs[o + 8] = tier;
    outputs[o + 9] = success;
    outputs[o + 10] = initial;
    outputs[o + 11] = totalDraws;
  }
}

function xorBits(outputU32, index) {
  const u = index * 2;
  return (outputU32[u] ^ outputU32[u + 1]) >>> 0;
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    sum +=
      xorBits(outputU32, o) +
      outputs[o + 1] +
      xorBits(outputU32, o + 2) +
      xorBits(outputU32, o + 3) +
      xorBits(outputU32, o + 4) +
      xorBits(outputU32, o + 5) +
      xorBits(outputU32, o + 6) +
      xorBits(outputU32, o + 7) +
      outputs[o + 8] +
      outputs[o + 9] +
      outputs[o + 10] +
      outputs[o + 11];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('roll.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputU64[o] + '\t' +
        outputs[o + 1] + '\t' +
        outputU64[o + 2] + '\t' +
        outputU64[o + 3] + '\t' +
        outputU64[o + 4] + '\t' +
        outputU64[o + 5] + '\t' +
        outputU64[o + 6] + '\t' +
        outputU64[o + 7] + '\t' +
        outputs[o + 8] + '\t' +
        outputs[o + 9] + '\t' +
        outputs[o + 10] + '\t' +
        outputs[o + 11] + '\n';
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
const { u32Inputs, draws } = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Float64Array(ROWS * OUT_STRIDE).fill(-1);
const outputU32 = new Uint32Array(outputs.buffer, outputs.byteOffset, outputs.length * 2);
const outputU64 = new BigUint64Array(outputs.buffer, outputs.byteOffset, outputs.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(u32Inputs, draws, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs, outputU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, outputU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
