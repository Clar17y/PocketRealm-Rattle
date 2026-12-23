// Node 24 benchmark worker for mob spell action definitions (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { definition, kinds, makeSpell, stats } from './game.mjs';

const ROWS = 60_000;
const U32_STRIDE = 6;
const OUT_STRIDE = 15;
const MAX_U32_INPUT = 1_000_000;
const MAX_U64 = 0xffff_ffff_ffff_ffffn;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node templates/bench.mjs <game|numeric>');
}

const U32_MAX_BOUNDS = [
  MAX_U32_INPUT,    // damage
  1,                // hasHeal
  MAX_U32_INPUT,    // heal
  2,                // effectsCode
  stats.length - 1, // stat
  MAX_U32_INPUT,    // duration
];

const bitsView = new DataView(new ArrayBuffer(8));

function parse() {
  const isGame = mode === 'game';
  const spells = isGame ? new Array(ROWS) : null;
  const u32Inputs = isGame ? null : new Uint32Array(ROWS * U32_STRIDE);
  const f64Inputs = isGame ? null : new Float64Array(ROWS);
  const data = readFileSync('definition.in');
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

  function float64Bits(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > MAX_U64) throw Error('u64 overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    bitsView.setBigUint64(0, n, false);
    return bitsView.getFloat64(0, false);
  }

  function boundedU32(field, delimiter) {
    const value = uint32(delimiter);
    if (value > U32_MAX_BOUNDS[field]) {
      throw Error(`Field ${field} out of bounds: ${value}`);
    }
    return value;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const damage = boundedU32(0, 9);
    const hasHeal = boundedU32(1, 9);
    const heal = boundedU32(2, 9);
    const effectsCode = boundedU32(3, 9);
    const stat = boundedU32(4, 9);
    const modifier = float64Bits(9);
    if (!Number.isFinite(modifier) || modifier < -1_000_000 || modifier > 1_000_000) {
      throw Error(`Modifier out of bounds: ${modifier}`);
    }
    const duration = boundedU32(5, 10);

    if (isGame) {
      spells[i] = makeSpell(damage, hasHeal, heal, effectsCode, stat, modifier, duration);
    } else {
      const u = i * U32_STRIDE;
      u32Inputs[u] = damage;
      u32Inputs[u + 1] = hasHeal;
      u32Inputs[u + 2] = heal;
      u32Inputs[u + 3] = effectsCode;
      u32Inputs[u + 4] = stat;
      u32Inputs[u + 5] = duration;
      f64Inputs[i] = modifier;
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return isGame ? { spells } : { u32Inputs, f64Inputs };
}

function runGame(parsed, outputs) {
  const { spells } = parsed;
  for (let i = 0; i < ROWS; ++i) {
    const a = definition(spells[i]);
    const o = i * OUT_STRIDE;
    const eff = a.effect;
    outputs[o] = kinds.indexOf(a.actionType);
    outputs[o + 1] = a.category === 'offensive' ? 1 : 0;
    outputs[o + 2] = a.damageMultiplier !== undefined ? 1 : 0;
    outputs[o + 3] = a.damageMultiplier ?? 0;
    outputs[o + 4] = a.healFlat !== undefined ? 1 : 0;
    outputs[o + 5] = a.healFlat ?? 0;
    outputs[o + 6] = a.isChanneling ? 1 : 0;
    outputs[o + 7] = eff !== undefined ? 1 : 0;
    outputs[o + 8] = eff !== undefined ? stats.indexOf(eff.stat) : 0;
    outputs[o + 9] = eff !== undefined ? eff.modifier : 0;
    outputs[o + 10] = eff !== undefined ? eff.duration : 0;
    outputs[o + 11] = eff !== undefined && eff.isDebuff ? 1 : 0;
    outputs[o + 12] = a.damageType === 'magic' ? 1 : 0;
    outputs[o + 13] = a.cost.stamina;
    outputs[o + 14] = a.cost.mana;
  }
}

function runNumeric(parsed, outputs) {
  const { u32Inputs, f64Inputs } = parsed;
  for (let i = 0; i < ROWS; ++i) {
    const u = i * U32_STRIDE;
    const damage = u32Inputs[u];
    const hasHeal = u32Inputs[u + 1];
    const heal = u32Inputs[u + 2];
    const effectsCode = u32Inputs[u + 3];
    const stat = u32Inputs[u + 4];
    const duration = u32Inputs[u + 5];
    const modifier = f64Inputs[i];

    const hasDamage = damage !== 0 ? 1 : 0;
    const nonzeroHeal = hasHeal !== 0 && heal !== 0 ? 1 : 0;
    const kind = hasDamage !== 0 ? 2 : (nonzeroHeal !== 0 ? 1 : 0);
    const channel = (nonzeroHeal !== 0 || (effectsCode !== 0 && hasDamage === 0)) ? 1 : 0;
    const hasEffect = effectsCode === 2 ? 1 : 0;

    const o = i * OUT_STRIDE;
    outputs[o] = kind;
    outputs[o + 1] = hasDamage;
    outputs[o + 2] = hasDamage;
    outputs[o + 3] = hasDamage;
    outputs[o + 4] = hasHeal;
    outputs[o + 5] = hasHeal !== 0 ? heal : 0;
    outputs[o + 6] = channel;
    outputs[o + 7] = hasEffect;
    outputs[o + 8] = hasEffect !== 0 ? stat : 0;
    outputs[o + 9] = hasEffect !== 0 ? modifier : 0;
    outputs[o + 10] = hasEffect !== 0 ? duration : 0;
    outputs[o + 11] = hasEffect !== 0 && modifier < 0 ? 1 : 0;
    outputs[o + 12] = 1;
    outputs[o + 13] = 0;
    outputs[o + 14] = 0;
  }
}

function checksum(outputs, outputU32) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    const u = o * 2;
    const modXor = (outputU32[u + 18] ^ outputU32[u + 19]) >>> 0;
    sum +=
      outputs[o] +
      outputs[o + 1] +
      outputs[o + 2] +
      outputs[o + 3] +
      outputs[o + 4] +
      outputs[o + 5] +
      outputs[o + 6] +
      outputs[o + 7] +
      outputs[o + 8] +
      modXor +
      outputs[o + 10] +
      outputs[o + 11] +
      outputs[o + 12] +
      outputs[o + 13] +
      outputs[o + 14];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs, outputU64) {
  const fd = openSync('definition.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' +
        outputs[o + 1] + '\t' +
        outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' +
        outputs[o + 4] + '\t' +
        outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' +
        outputs[o + 7] + '\t' +
        outputs[o + 8] + '\t' +
        outputU64[o + 9] + '\t' +
        outputs[o + 10] + '\t' +
        outputs[o + 11] + '\t' +
        outputs[o + 12] + '\t' +
        outputs[o + 13] + '\t' +
        outputs[o + 14] + '\n';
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
const parsed = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Float64Array(ROWS * OUT_STRIDE).fill(-1);
const outputU32 = new Uint32Array(outputs.buffer, outputs.byteOffset, outputs.length * 2);
const outputU64 = new BigUint64Array(outputs.buffer, outputs.byteOffset, outputs.length);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(parsed, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs, outputU32) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, outputU64);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
