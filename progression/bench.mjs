// Node 24 benchmark worker for the bounded XP progression grant (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { xp, groups } from './game.mjs';

const ROWS = 200_000;
const IN_STRIDE = 13;
const OUT_STRIDE = 16;
const MAX_INPUT_U64 = 31_536_000_999;
const WINDOW_MS = 43_200_000;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node progression/bench.mjs <game|numeric>');
}

const BOUNDS = [
  [0, 3],               // category
  [0, 1_000_000_000],   // skill_xp
  [1, 100],             // skill_level
  [0, 1_000_000_000],   // window
  [0, 1_000_000_000],   // raw
  [0, 100],             // guild
  [0, 100],             // shop
  [0, 1_000_000_000],   // character_xp
  [1, 100],             // character_level
  [0, 1_000_000_000],   // points
  [0, MAX_INPUT_U64],   // last
  [0, MAX_INPUT_U64],   // now
  [0, 23],              // hour
];

const HOUR_DATES = Array.from({ length: 24 }, (_, hour) => new Date(2026, 0, 15, hour));
const SKILL_TYPES = groups.map((group) => group[0]);
const bitsView = new DataView(new ArrayBuffer(8));

function parse() {
  const inputs = new Float64Array(ROWS * IN_STRIDE);
  const data = readFileSync('grant.in');
  let at = 0;

  function integer(delimiter) {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_INPUT_U64) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (integer(9) !== i + 1) throw Error('Invalid row ID');
    const base = i * IN_STRIDE;
    for (let f = 0; f < IN_STRIDE; ++f) {
      const value = integer(f + 1 === IN_STRIDE ? 10 : 9);
      const [min, max] = BOUNDS[f];
      if (value < min || value > max) throw Error(`Field ${f} out of bounds: ${value}`);
      inputs[base + f] = value;
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return inputs;
}

function thresholdNumeric(level) {
  if (level < 2) return 0;
  const scaled = 10 * level;
  const factor = scaled < 100 ? scaled : 100;
  return factor * level * level;
}

function levelFromXpNumeric(total) {
  let level = 1;
  while (level < 100 && thresholdNumeric(level + 1) <= total) {
    level++;
  }
  return level;
}

function batchGame(inputs, outputs) {
  const prevDate = new Date(0);
  const nowDate = new Date(0);

  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const category = inputs[b];
    const skillXp = inputs[b + 1];
    const skillLevel = inputs[b + 2];
    const window = inputs[b + 3];
    const raw = inputs[b + 4];
    const guild = inputs[b + 5];
    const shop = inputs[b + 6];
    const characterXp = inputs[b + 7];
    const characterLevel = inputs[b + 8];
    const points = inputs[b + 9];
    const last = inputs[b + 10];
    const now = inputs[b + 11];
    const hour = inputs[b + 12];

    const skillType = SKILL_TYPES[category];
    const cap = xp.getWindowCap(skillType);
    const index = xp.getWindowIndex(HOUR_DATES[hour]);
    prevDate.setTime(last);
    nowDate.setTime(now);
    const reset = xp.shouldResetWindowCap(prevDate, nowDate);
    const active = reset ? 0 : window;

    const base = xp.applyXpGain(skillXp, skillLevel, active, raw, skillType);
    const totalXpBoost = Math.min(guild / 100 + shop / 100, 0.5);
    const boosted = totalXpBoost > 0
      ? Math.floor(base.xpAfterEfficiency * (1 + totalXpBoost))
      : base.xpAfterEfficiency;

    const skillAfter = skillXp + boosted;
    const level = xp.levelFromXp(skillAfter);
    const skillPoints = level > skillLevel ? level - skillLevel : 0;
    const windowAfter = active + base.xpAfterEfficiency;

    const characterGain = xp.calculateCharacterXpGain(boosted);
    const characterAfter = characterXp + characterGain;
    const nextCharacterLevel = xp.characterLevelFromXp(characterAfter);
    const pointsAfter = points + (nextCharacterLevel > characterLevel ? nextCharacterLevel - characterLevel : 0);

    const o = i * OUT_STRIDE;
    outputs[o] = cap;
    outputs[o + 1] = index;
    outputs[o + 2] = reset ? 1 : 0;
    outputs[o + 3] = base.efficiency;
    outputs[o + 4] = base.xpAfterEfficiency;
    outputs[o + 5] = base.newLevel;
    outputs[o + 6] = windowAfter;
    outputs[o + 7] = base.atDailyCap ? 1 : 0;
    outputs[o + 8] = boosted;
    outputs[o + 9] = skillAfter;
    outputs[o + 10] = level;
    outputs[o + 11] = skillPoints;
    outputs[o + 12] = characterGain;
    outputs[o + 13] = characterAfter;
    outputs[o + 14] = nextCharacterLevel;
    outputs[o + 15] = pointsAfter;
  }
}

function batchNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const category = inputs[b];
    const skillXp = inputs[b + 1];
    const skillLevel = inputs[b + 2];
    const window = inputs[b + 3];
    const raw = inputs[b + 4];
    const guild = inputs[b + 5];
    const shop = inputs[b + 6];
    const characterXp = inputs[b + 7];
    const characterLevel = inputs[b + 8];
    const points = inputs[b + 9];
    const last = inputs[b + 10];
    const now = inputs[b + 11];
    const hour = inputs[b + 12];

    const cap = category < 1 ? 7000 : 10000;
    const index = (hour / 12) | 0;
    const reset = now >= last && now - last >= WINDOW_MS ? 1 : 0;
    const active = reset !== 0 ? 0 : window;

    let efficiency = 0;
    if (active < cap) {
      const ratio = active / cap;
      const decayed = 1 - ratio * ratio;
      efficiency = decayed > 0 ? decayed : 0;
    }

    const baseGain = Math.round(raw * efficiency);
    const baseLevel = levelFromXpNumeric(skillXp + baseGain);
    const windowAfter = active + baseGain;
    const atCap = windowAfter >= cap ? 1 : 0;

    let boosted = baseGain;
    if (guild + shop > 0) {
      const sumBoost = guild / 100 + shop / 100;
      const bonus = sumBoost < 0.5 ? sumBoost : 0.5;
      boosted = Math.floor(baseGain * (1 + bonus));
    }

    const skillAfter = skillXp + boosted;
    const level = levelFromXpNumeric(skillAfter);
    const skillPoints = level > skillLevel ? level - skillLevel : 0;
    const characterGain = Math.floor(boosted * 0.3);
    const characterAfter = characterXp + characterGain;
    const nextCharacterLevel = levelFromXpNumeric(characterAfter);
    const pointsAfter = points + (nextCharacterLevel > characterLevel ? nextCharacterLevel - characterLevel : 0);

    const o = i * OUT_STRIDE;
    outputs[o] = cap;
    outputs[o + 1] = index;
    outputs[o + 2] = reset;
    outputs[o + 3] = efficiency;
    outputs[o + 4] = baseGain;
    outputs[o + 5] = baseLevel;
    outputs[o + 6] = windowAfter;
    outputs[o + 7] = atCap;
    outputs[o + 8] = boosted;
    outputs[o + 9] = skillAfter;
    outputs[o + 10] = level;
    outputs[o + 11] = skillPoints;
    outputs[o + 12] = characterGain;
    outputs[o + 13] = characterAfter;
    outputs[o + 14] = nextCharacterLevel;
    outputs[o + 15] = pointsAfter;
  }
}

function checksum(outputs) {
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const o = i * OUT_STRIDE;
    bitsView.setFloat64(0, outputs[o + 3], false);
    const effChk = (bitsView.getUint32(0, false) ^ bitsView.getUint32(4, false)) >>> 0;
    sum +=
      outputs[o] +
      outputs[o + 1] +
      outputs[o + 2] +
      effChk +
      outputs[o + 4] +
      outputs[o + 5] +
      outputs[o + 6] +
      outputs[o + 7] +
      outputs[o + 8] +
      outputs[o + 9] +
      outputs[o + 10] +
      outputs[o + 11] +
      outputs[o + 12] +
      outputs[o + 13] +
      outputs[o + 14] +
      outputs[o + 15];
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(outputs) {
  const fd = openSync('grant.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      bitsView.setFloat64(0, outputs[o + 3], false);
      const effBits = bitsView.getBigUint64(0, false);
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' +
        effBits + '\t' + outputs[o + 4] + '\t' + outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' + outputs[o + 7] + '\t' + outputs[o + 8] + '\t' +
        outputs[o + 9] + '\t' + outputs[o + 10] + '\t' + outputs[o + 11] + '\t' +
        outputs[o + 12] + '\t' + outputs[o + 13] + '\t' + outputs[o + 14] + '\t' +
        outputs[o + 15] + '\n';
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
const outputs = new Float64Array(ROWS * OUT_STRIDE).fill(-1);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    if (mode === 'game') batchGame(inputs, outputs);
    else batchNumeric(inputs, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
