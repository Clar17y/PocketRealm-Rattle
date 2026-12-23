// Node 24 benchmark worker for whole-party action selection (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { assign, prepare } from './game.mjs';

const ROWS = 20_000;
const MAX_MEMBERS = 32;
const MAX_SLOTS = 64;
const MAX_EFFECTS = 64;
const MAX_STAT = 1_000_000;
const MAX_EFFECT_MASK = 511;
const SLOT_STRIDE = 11;
const U32_MAX = 0xffff_ffff;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node participants/bench.mjs <game|numeric>');
}

function createParser() {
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

  function bounded(delimiter, min, max, label) {
    const v = uint32(delimiter);
    if (v < min || v > max) throw Error(`${label} out of bounds: ${v}`);
    return v;
  }

  function groupSize() {
    let n = 0;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + (data[at++] - 48);
      if (n > MAX_MEMBERS) throw Error(`Group size out of bounds: ${n}`);
    }
    const expectedDelim = n === 0 ? 10 : 9;
    if (at === start || at >= data.length || data[at++] !== expectedDelim) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function actionId(delimiter, allowZero) {
    const v = uint32(delimiter);
    if (allowZero ? v === 1 : v < 2) {
      throw Error(`Action ID out of bounds: ${v}`);
    }
    return v;
  }

  return {
    uint32,
    bounded,
    groupSize,
    actionId,
    finish() {
      if (at !== data.length) throw Error('Unexpected trailing data');
    },
  };
}

function growU32(arr, needed) {
  let cap = arr.length;
  while (cap < needed) cap *= 2;
  const next = new Uint32Array(cap);
  next.set(arr);
  return next;
}

function parseNumeric() {
  const p = createParser();
  const groupSizes = new Uint32Array(ROWS);
  const outOffsets = new Uint32Array(ROWS);

  let actorCap = 131_072;
  let actorCount = 0;
  let actorStats = new Uint32Array(actorCap * 7);
  let actorOld = new Uint32Array(actorCap * 7);
  let actorSlotCount = new Uint32Array(actorCap);
  let actorSlotOffset = new Uint32Array(actorCap);
  let actorEffectCount = new Uint32Array(actorCap);
  let actorEffectOffset = new Uint32Array(actorCap);

  let slotCap = 524_288;
  let slotTotal = 0;
  let slots = new Uint32Array(slotCap * SLOT_STRIDE);

  let effectCap = 262_144;
  let effectTotal = 0;
  let effects = new Uint32Array(effectCap);

  let outTotal = 0;

  for (let i = 0; i < ROWS; ++i) {
    if (p.uint32(9) !== i + 1) throw Error('Invalid row ID');
    const n = p.groupSize();
    groupSizes[i] = n;
    outOffsets[i] = outTotal;
    outTotal += 1 + 7 * n;

    if (actorCount + n > actorCap) {
      actorStats = growU32(actorStats, (actorCount + n) * 7);
      actorOld = growU32(actorOld, (actorCount + n) * 7);
      actorSlotCount = growU32(actorSlotCount, actorCount + n);
      actorSlotOffset = growU32(actorSlotOffset, actorCount + n);
      actorEffectCount = growU32(actorEffectCount, actorCount + n);
      actorEffectOffset = growU32(actorEffectOffset, actorCount + n);
      actorCap = actorSlotCount.length;
    }

    for (let a = 0; a < n; ++a) {
      const idx = actorCount++;
      const sBase = idx * 7;
      actorStats[sBase] = p.bounded(9, 1, U32_MAX, 'round');
      for (let k = 1; k < 7; ++k) {
        actorStats[sBase + k] = p.bounded(9, 0, MAX_STAT, 'stat');
      }
      for (let k = 0; k < 7; ++k) {
        actorOld[sBase + k] = p.uint32(9);
      }
      const sc = p.bounded(9, 1, MAX_SLOTS, 'slot_count');
      const ec = p.bounded(9, 0, MAX_EFFECTS, 'effect_count');
      actorSlotCount[idx] = sc;
      actorSlotOffset[idx] = slotTotal;
      actorEffectCount[idx] = ec;
      actorEffectOffset[idx] = effectTotal;

      if (slotTotal + sc > slotCap) {
        slots = growU32(slots, (slotTotal + sc) * SLOT_STRIDE);
        slotCap = slots.length / SLOT_STRIDE;
      }

      const lastActor = a + 1 === n;
      for (let s = 0; s < sc; ++s) {
        const sb = (slotTotal++) * SLOT_STRIDE;
        const lastFieldDelim = (lastActor && ec === 0 && s + 1 === sc) ? 10 : 9;
        slots[sb] = p.bounded(9, 0, 8, 'condition');
        slots[sb + 1] = p.bounded(9, 0, 2, 'resource');
        slots[sb + 2] = p.bounded(9, 0, 100, 'threshold');
        slots[sb + 3] = p.actionId(9, false);
        slots[sb + 4] = p.bounded(9, 0, 2, 'base_family');
        slots[sb + 5] = p.bounded(9, 0, MAX_STAT, 'base_stamina');
        slots[sb + 6] = p.bounded(9, 0, MAX_STAT, 'base_mana');
        slots[sb + 7] = p.actionId(9, true);
        slots[sb + 8] = p.bounded(9, 0, 2, 'then_family');
        slots[sb + 9] = p.bounded(9, 0, MAX_STAT, 'then_stamina');
        slots[sb + 10] = p.bounded(lastFieldDelim, 0, MAX_STAT, 'then_mana');
      }

      if (effectTotal + ec > effectCap) {
        effects = growU32(effects, effectTotal + ec);
        effectCap = effects.length;
      }

      for (let e = 0; e < ec; ++e) {
        const delim = (lastActor && e + 1 === ec) ? 10 : 9;
        effects[effectTotal++] = p.bounded(delim, 0, MAX_EFFECT_MASK, 'effect_mask');
      }
    }
  }

  p.finish();

  return {
    groupSizes,
    outOffsets,
    outTotal,
    actorStats: actorStats.subarray(0, actorCount * 7),
    actorOld: actorOld.subarray(0, actorCount * 7),
    actorSlotCount: actorSlotCount.subarray(0, actorCount),
    actorSlotOffset: actorSlotOffset.subarray(0, actorCount),
    actorEffectCount: actorEffectCount.subarray(0, actorCount),
    actorEffectOffset: actorEffectOffset.subarray(0, actorCount),
    slots: slots.subarray(0, slotTotal * SLOT_STRIDE),
    effects: effects.subarray(0, effectTotal),
  };
}

function parseGame() {
  const p = createParser();
  const groupSizes = new Uint32Array(ROWS);
  const outOffsets = new Uint32Array(ROWS);
  const groups = new Array(ROWS);
  let outTotal = 0;

  for (let i = 0; i < ROWS; ++i) {
    if (p.uint32(9) !== i + 1) throw Error('Invalid row ID');
    const n = p.groupSize();
    groupSizes[i] = n;
    outOffsets[i] = outTotal;
    outTotal += 1 + 7 * n;

    const rows = new Array(n);
    for (let a = 0; a < n; ++a) {
      const stats = [
        p.bounded(9, 1, U32_MAX, 'round'),
        p.bounded(9, 0, MAX_STAT, 'hp'),
        p.bounded(9, 0, MAX_STAT, 'maxHp'),
        p.bounded(9, 0, MAX_STAT, 'stamina'),
        p.bounded(9, 0, MAX_STAT, 'maxStamina'),
        p.bounded(9, 0, MAX_STAT, 'mana'),
        p.bounded(9, 0, MAX_STAT, 'maxMana'),
      ];
      const old = [
        p.uint32(9), p.uint32(9), p.uint32(9), p.uint32(9),
        p.uint32(9), p.uint32(9), p.uint32(9),
      ];
      const sc = p.bounded(9, 1, MAX_SLOTS, 'slot_count');
      const ec = p.bounded(9, 0, MAX_EFFECTS, 'effect_count');

      const lastActor = a + 1 === n;
      const slots = new Array(sc);
      for (let s = 0; s < sc; ++s) {
        const lastFieldDelim = (lastActor && ec === 0 && s + 1 === sc) ? 10 : 9;
        slots[s] = [
          p.bounded(9, 0, 8, 'condition'),
          p.bounded(9, 0, 2, 'resource'),
          p.bounded(9, 0, 100, 'threshold'),
          p.actionId(9, false),
          p.bounded(9, 0, 2, 'base_family'),
          p.bounded(9, 0, MAX_STAT, 'base_stamina'),
          p.bounded(9, 0, MAX_STAT, 'base_mana'),
          p.actionId(9, true),
          p.bounded(9, 0, 2, 'then_family'),
          p.bounded(9, 0, MAX_STAT, 'then_stamina'),
          p.bounded(lastFieldDelim, 0, MAX_STAT, 'then_mana'),
        ];
      }

      const effects = new Array(ec);
      for (let e = 0; e < ec; ++e) {
        const delim = (lastActor && e + 1 === ec) ? 10 : 9;
        effects[e] = p.bounded(delim, 0, MAX_EFFECT_MASK, 'effect_mask');
      }

      rows[a] = { stats, old, slots, effects };
    }
    groups[i] = prepare(rows);
  }

  p.finish();
  return { groupSizes, outOffsets, outTotal, groups };
}

function evalCondition(kind, resource, threshold, hp, maxHp, stamina, maxStamina, mana, maxMana, effects, effStart, effEnd) {
  if (kind === 0) return false;
  if (kind === 1 || kind === 2) {
    let cur = hp;
    let max = maxHp;
    if (resource === 1) {
      cur = stamina;
      max = maxStamina;
    } else if (resource === 2) {
      cur = mana;
      max = maxMana;
    }
    const pct = max === 0 ? 0 : (cur / max) * 100;
    return kind === 1 ? pct < threshold : pct > threshold;
  }
  if (kind === 3 || kind === 5) {
    let found = false;
    for (let e = effStart; e < effEnd; ++e) {
      if ((effects[e] & 7) === 7) {
        found = true;
        break;
      }
    }
    return kind === 3 ? found : !found;
  }
  if (kind === 4 || kind === 6) {
    let found = false;
    for (let e = effStart; e < effEnd; ++e) {
      if ((effects[e] & 3) === 3) {
        found = true;
        break;
      }
    }
    return kind === 4 ? found : !found;
  }
  if (kind === 7) {
    for (let e = effStart; e < effEnd; ++e) {
      const m = effects[e];
      if ((m & 1) !== 0) {
        const statDebuff = (m & 8) !== 0 && (m & 16) === 0 && (m & 128) === 0;
        const magicDot = (m & 384) === 384;
        if (statDebuff || magicDot) return true;
      }
    }
    return false;
  }
  if (kind === 8) {
    for (let e = effStart; e < effEnd; ++e) {
      if ((effects[e] & 385) === 385) return true;
    }
    return false;
  }
  return false;
}

function runNumeric(parsed, outputs) {
  const {
    groupSizes,
    outOffsets,
    actorStats,
    actorOld,
    actorSlotCount,
    actorSlotOffset,
    actorEffectCount,
    actorEffectOffset,
    slots,
    effects,
  } = parsed;

  let actorIdx = 0;
  for (let i = 0; i < ROWS; ++i) {
    const n = groupSizes[i];
    let out = outOffsets[i];
    outputs[out++] = n;

    for (let a = 0; a < n; ++a) {
      const idx = actorIdx++;
      const sBase = idx * 7;
      const hp = actorStats[sBase + 1];

      if (hp === 0) {
        outputs[out] = actorOld[sBase];
        outputs[out + 1] = actorOld[sBase + 1];
        outputs[out + 2] = actorOld[sBase + 2];
        outputs[out + 3] = actorOld[sBase + 3];
        outputs[out + 4] = actorOld[sBase + 4];
        outputs[out + 5] = actorOld[sBase + 5];
        outputs[out + 6] = actorOld[sBase + 6];
        out += 7;
        continue;
      }

      const round = actorStats[sBase];
      const maxHp = actorStats[sBase + 2];
      const stamina = actorStats[sBase + 3];
      const maxStamina = actorStats[sBase + 4];
      const mana = actorStats[sBase + 5];
      const maxMana = actorStats[sBase + 6];

      const sc = actorSlotCount[idx];
      const slotIdx = (round - 1) % sc;
      const sb = (actorSlotOffset[idx] + slotIdx) * SLOT_STRIDE;

      const kind = slots[sb];
      const resource = slots[sb + 1];
      const threshold = slots[sb + 2];
      const baseId = slots[sb + 3];
      const baseFam = slots[sb + 4];
      const baseStam = slots[sb + 5];
      const baseMana = slots[sb + 6];
      const thenId = slots[sb + 7];
      const thenFam = slots[sb + 8];
      const thenStam = slots[sb + 9];
      const thenMana = slots[sb + 10];

      const effStart = actorEffectOffset[idx];
      const effEnd = effStart + actorEffectCount[idx];

      let pinned = false;
      for (let e = effStart; e < effEnd; ++e) {
        if ((effects[e] & 97) === 97) {
          pinned = true;
          break;
        }
      }

      const condTrue = kind !== 0 && evalCondition(
        kind, resource, threshold, hp, maxHp, stamina, maxStamina, mana, maxMana, effects, effStart, effEnd
      );
      const useThen = condTrue && thenId !== 0;

      const intId = useThen ? thenId : baseId;
      const intFam = useThen ? thenFam : baseFam;
      const intStam = useThen ? thenStam : baseStam;
      const intMana = useThen ? thenMana : baseMana;
      const intDef = intFam === 0 ? 1 : intId;

      if (pinned) {
        outputs[out] = 1;
        outputs[out + 1] = 0;
        outputs[out + 2] = 1;
        outputs[out + 3] = intId;
        outputs[out + 4] = intDef;
        outputs[out + 5] = 0;
        outputs[out + 6] = 0;
        out += 7;
        continue;
      }

      const affordable = intFam !== 0 && mana >= intMana && (intFam === 2 || stamina >= intStam);
      if (!affordable) {
        const reason = intFam === 0
          ? 4
          : (stamina < intStam ? 1 : 0) + (mana < intMana ? 2 : 0);
        outputs[out] = 1;
        outputs[out + 1] = 1;
        outputs[out + 2] = 1;
        outputs[out + 3] = intId;
        outputs[out + 4] = intDef;
        outputs[out + 5] = reason;
        outputs[out + 6] = 0;
        out += 7;
        continue;
      }

      let altId = 0;
      if (kind !== 0 && thenId !== 0) {
        const otherId = useThen ? baseId : thenId;
        const otherFam = useThen ? baseFam : thenFam;
        const otherStam = useThen ? baseStam : thenStam;
        const otherMana = useThen ? baseMana : thenMana;
        if (otherFam !== 0 && mana >= otherMana && (otherFam === 2 || stamina >= otherStam)) {
          altId = otherId;
        }
      }

      outputs[out] = intId;
      outputs[out + 1] = 0;
      outputs[out + 2] = intId;
      outputs[out + 3] = intId;
      outputs[out + 4] = intId;
      outputs[out + 5] = 0;
      outputs[out + 6] = altId;
      out += 7;
    }
  }
}

function runGame(parsed, outputs) {
  const { groups, outOffsets } = parsed;
  for (let i = 0; i < ROWS; ++i) {
    assign(groups[i], outputs, outOffsets[i]);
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

function dump(groupSizes, outOffsets, outputs) {
  const fd = openSync('party.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const n = groupSizes[i];
      const base = outOffsets[i];
      const len = 1 + 7 * n;
      text += (i + 1);
      for (let j = 0; j < len; ++j) {
        text += '\t' + outputs[base + j];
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

writeSync(1, 'START\n');
const start = hrtime.bigint();
const parsed = mode === 'game' ? parseGame() : parseNumeric();
const parseNs = hrtime.bigint() - start;
const outputs = new Uint32Array(parsed.outTotal).fill(U32_MAX);
writeSync(1, 'READY ' + parseNs + '\n');

const runBatch = mode === 'game' ? runGame : runNumeric;

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(parsed, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(parsed.groupSizes, parsed.outOffsets, outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
