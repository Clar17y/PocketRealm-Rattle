// Node 24 benchmark worker for the linked world boss round resolver (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { header, prepare, project, width } from './game.mjs';

const ROWS = 24_000;
const MEMBER_FIELDS = 14;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node boss/bench.mjs <game|numeric>');
}

const GROUP_BOUNDS = [
  [1, 8],         // n
  [1, 1_000_000], // round
  [1, 10_000],    // bossHp
  [0, 8],         // bossCode
  [1, 100],       // bossRaw
];

const MEMBER_BOUNDS = [
  [0, 1000],          // hp
  [0, 100],           // stamina
  [0, 100],           // mana
  [0, 13],            // choice
  [0, 200],           // physicalDef
  [0, 200],           // magicDef
  [0, 1],             // playerMagic
  [0, 9],             // manual (further bounded by n + 1)
  [0, 1_000_000_000], // threatHalf
  [0, 3],             // timer
  [1, 20],            // die
  [0, 0],             // hitDrawBits (parsed separately)
  [1, 1000],          // attackRaw
  [0, 1],             // crit
];

const MAX_U64 = 0xffff_ffff_ffff_ffffn;
const ONE_BITS = 0x3ff0_0000_0000_0000n;
const bitsView = new DataView(new ArrayBuffer(8));

function parseInputs(isGame) {
  const data = readFileSync('round.in');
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

  function u64Float(delimiter) {
    let n = 0n;
    const start = at;
    while (at < data.length && data[at] >= 48 && data[at] <= 57) {
      n = n * 10n + BigInt(data[at++] - 48);
      if (n > MAX_U64) throw Error('Integer overflow in TSV');
    }
    if (at === start || at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    if (n >= ONE_BITS) throw Error(`hitDrawBits out of [0, 1): ${n}`);
    bitsView.setBigUint64(0, n, false);
    return bitsView.getFloat64(0, false);
  }

  const outStarts = new Uint32Array(ROWS);
  const groupSizes = new Uint8Array(ROWS);
  let totalOut = 0;

  const groups = isGame ? new Array(ROWS) : null;
  const groupMeta = isGame ? null : new Uint32Array(ROWS * 6); // n, round, bossHp, bossCode, bossRaw, memberBase
  const memberInts = isGame ? null : new Uint32Array(ROWS * 8 * 13);
  const memberDraws = isGame ? null : new Float64Array(ROWS * 8);
  let memberCount = 0;

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const n = uint32(9);
    if (n < GROUP_BOUNDS[0][0] || n > GROUP_BOUNDS[0][1]) throw Error(`Field n out of bounds: ${n}`);
    const round = uint32(9);
    if (round < GROUP_BOUNDS[1][0] || round > GROUP_BOUNDS[1][1]) throw Error(`Field round out of bounds: ${round}`);
    const bossHp = uint32(9);
    if (bossHp < GROUP_BOUNDS[2][0] || bossHp > GROUP_BOUNDS[2][1]) throw Error(`Field bossHp out of bounds: ${bossHp}`);
    const bossCode = uint32(9);
    if (bossCode < GROUP_BOUNDS[3][0] || bossCode > GROUP_BOUNDS[3][1]) throw Error(`Field bossCode out of bounds: ${bossCode}`);
    const bossRaw = uint32(9);
    if (bossRaw < GROUP_BOUNDS[4][0] || bossRaw > GROUP_BOUNDS[4][1]) throw Error(`Field bossRaw out of bounds: ${bossRaw}`);

    outStarts[i] = totalOut;
    groupSizes[i] = n;
    totalOut += header + n * width;

    if (isGame) {
      const rows = new Array(n);
      for (let m = 0; m < n; ++m) {
        const rec = new Array(MEMBER_FIELDS);
        for (let f = 0; f < MEMBER_FIELDS; ++f) {
          const delim = (m + 1 === n && f + 1 === MEMBER_FIELDS) ? 10 : 9;
          if (f === 11) {
            rec[f] = u64Float(delim);
          } else {
            const v = uint32(delim);
            const [min, max] = MEMBER_BOUNDS[f];
            const hi = f === 7 ? n + 1 : max;
            if (v < min || v > hi) throw Error(`Member field ${f} out of bounds: ${v}`);
            rec[f] = v;
          }
        }
        rows[m] = rec;
      }
      groups[i] = prepare(round, bossHp, bossCode, bossRaw, rows);
    } else {
      const gBase = i * 6;
      groupMeta[gBase] = n;
      groupMeta[gBase + 1] = round;
      groupMeta[gBase + 2] = bossHp;
      groupMeta[gBase + 3] = bossCode;
      groupMeta[gBase + 4] = bossRaw;
      groupMeta[gBase + 5] = memberCount;

      for (let m = 0; m < n; ++m) {
        const mIdx = memberCount++;
        const mBase = mIdx * 13;
        let k = 0;
        for (let f = 0; f < MEMBER_FIELDS; ++f) {
          const delim = (m + 1 === n && f + 1 === MEMBER_FIELDS) ? 10 : 9;
          if (f === 11) {
            memberDraws[mIdx] = u64Float(delim);
          } else {
            const v = uint32(delim);
            const [min, max] = MEMBER_BOUNDS[f];
            const hi = f === 7 ? n + 1 : max;
            if (v < min || v > hi) throw Error(`Member field ${f} out of bounds: ${v}`);
            memberInts[mBase + k++] = v;
          }
        }
      }
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { outStarts, groupSizes, totalOut, groups, groupMeta, memberInts, memberDraws };
}

const STAMINA_COST = new Int32Array([0, 20, 0, 35, 35, 0, 0, 0, 20, 15, 25, 0, 45, 5]);
const MANA_COST = new Int32Array([0, 0, 15, 0, 0, 30, 35, 20, 0, 10, 15, 0, 0, 0]);
const ATK_MULT = new Float64Array([0, 1.0, 1.2, 1.8, 0, 0, 0, 0, 0, 0, 0, 0, 2.5, 0]);

const BOSS_IS_ATTACK = new Uint8Array([1, 1, 1, 1, 1, 1, 0, 0, 0]);
const BOSS_IS_MAGIC = new Uint8Array([0, 1, 0, 1, 1, 0, 0, 0, 0]);
const BOSS_IS_AOE = new Uint8Array([0, 0, 1, 1, 0, 1, 0, 0, 0]);
const BOSS_FACTOR = new Int32Array([1, 1, 2, 2, 0, 0, 0, 0, 0]);

// Scratch buffers for numeric mode (max 8 participants, no per-row allocation).
const sAlive = new Uint8Array(8);
const sAction = new Int32Array(8);
const sExhausted = new Int32Array(8);
const sHit = new Int32Array(8);
const sCrit = new Int32Array(8);
const sDmgDealt = new Int32Array(8);
const sHealDone = new Int32Array(8);
const sDmgTaken = new Int32Array(8);
const sDmgAbsorbed = new Int32Array(8);
const sHpAfter = new Int32Array(8);
const sThreatHalf = new Float64Array(8);
const sTimer = new Int32Array(8);
const sTargeted = new Int32Array(8);
const sEffCount = new Int32Array(8);
const sEffDef = new Int32Array(8);

function runGame(parsed, outputs) {
  const { groups, outStarts } = parsed;
  for (let i = 0; i < ROWS; ++i) {
    project(groups[i], outputs, outStarts[i]);
  }
}

function runNumeric(parsed, outputs) {
  const { groupMeta, memberInts, memberDraws, outStarts } = parsed;

  for (let g = 0; g < ROWS; ++g) {
    const gBase = g * 6;
    const n = groupMeta[gBase];
    const round = groupMeta[gBase + 1];
    let bossHp = groupMeta[gBase + 2];
    const bossCode = groupMeta[gBase + 3];
    const bossRaw = groupMeta[gBase + 4];
    const memberBase = groupMeta[gBase + 5];

    let dieCalls = 0;
    let hitCalls = 0;
    let playerDamageCalls = 0;
    let criticalCalls = 0;
    let bossDamageCalls = 0;
    let ordinal = 0;

    // Phase 0: initialization and action selection
    for (let i = 0; i < n; ++i) {
      const mb = (memberBase + i) * 13;
      const hp = memberInts[mb];
      const stam = memberInts[mb + 1];
      const mana = memberInts[mb + 2];
      const choice = memberInts[mb + 3];

      const alive = hp > 0 ? 1 : 0;
      sAlive[i] = alive;
      sHpAfter[i] = hp;
      sThreatHalf[i] = memberInts[mb + 8];
      sTimer[i] = memberInts[mb + 9];
      sHit[i] = 0;
      sCrit[i] = 0;
      sDmgDealt[i] = 0;
      sHealDone[i] = 0;
      sDmgTaken[i] = 0;
      sDmgAbsorbed[i] = 0;
      sTargeted[i] = 0;
      sEffCount[i] = 0;
      sEffDef[i] = 0;

      if (!alive) {
        sAction[i] = 0;
        sExhausted[i] = 0;
      } else if (choice === 11) {
        sAction[i] = 0;
        sExhausted[i] = 1;
      } else {
        const stamOk = stam >= STAMINA_COST[choice];
        const manaOk = mana >= MANA_COST[choice];
        if (stamOk && manaOk) {
          sAction[i] = choice;
          sExhausted[i] = 0;
        } else {
          sAction[i] = 0;
          sExhausted[i] = 1;
        }
      }
    }

    // Phase 1a: apply taunts
    for (let i = 0; i < n; ++i) {
      if (sAlive[i] && sAction[i] === 8) {
        sTimer[i] = 2;
        sThreatHalf[i] += 1000;
      }
    }

    // Phase 1b: resolve all executed player attacks
    for (let i = 0; i < n; ++i) {
      if (!sAlive[i]) continue;
      const act = sAction[i];
      if (act !== 1 && act !== 2 && act !== 3 && act !== 12) continue;

      const ordIdx = memberBase + ordinal++;
      const ordBase = ordIdx * 13;
      const die = memberInts[ordBase + 10];
      const hitDraw = memberDraws[ordIdx];
      const atkRaw = memberInts[ordBase + 11];
      const critFlag = memberInts[ordBase + 12];
      dieCalls++;

      let isHit = false;
      if (die === 1) {
        isHit = false;
      } else if (die === 20) {
        isHit = true;
      } else {
        hitCalls++;
        isHit = hitDraw < 0.5;
      }

      if (isHit) {
        sHit[i] = 1;
        playerDamageCalls++;
        criticalCalls++;

        const scaled = Math.floor(atkRaw * ATK_MULT[act]);
        let postCrit = scaled;
        if (critFlag !== 0) {
          sCrit[i] = 1;
          postCrit = Math.floor(scaled * 1.5);
        }

        const mb = (memberBase + i) * 13;
        const isMagic = act === 2 || memberInts[mb + 6] !== 0;
        const bossDef = isMagic ? 50 : 20;
        const reduction = bossDef / (bossDef + 100);
        const mitigated = Math.floor(postCrit * (1 - reduction));
        const finalDmg = mitigated < 1 ? 1 : mitigated;

        sDmgDealt[i] = finalDmg;
        bossHp -= finalDmg;
        sThreatHalf[i] += 2 * finalDmg;
      }
    }

    if (bossHp < 0) bossHp = 0;
    const bossDefeated = bossHp === 0 ? 1 : 0;

    // Phase 2a: healing in participant order
    for (let i = 0; i < n; ++i) {
      if (!sAlive[i]) continue;
      const act = sAction[i];
      if (act !== 6 && act !== 7) continue;

      let target = i;
      if (act === 6) {
        const mb = (memberBase + i) * 13;
        const manual = memberInts[mb + 7];
        if (manual >= 1 && manual <= n && sAlive[manual - 1]) {
          target = manual - 1;
        } else {
          target = -1;
          let bestHp = 1_000_001;
          for (let j = 0; j < n; ++j) {
            if (j !== i && sHpAfter[j] > 0 && sHpAfter[j] < bestHp) {
              bestHp = sHpAfter[j];
              target = j;
            }
          }
          if (target === -1) target = i;
        }
      }

      const rawHeal = act === 6 ? Math.floor(0.3 * 1000) : Math.floor(0.2 * 1000);
      const before = sHpAfter[target];
      let after = before + rawHeal;
      if (after > 1000) after = 1000;
      const actualHeal = after - before;
      sHpAfter[target] = after;
      sHealDone[i] = actualHeal;
      sThreatHalf[i] += actualHeal;
    }

    // Phase 2b: fortify & rally
    for (let i = 0; i < n; ++i) {
      if (!sAlive[i]) continue;
      const act = sAction[i];
      if (act === 9) {
        sEffCount[i] += 1;
        sEffDef[i] += 30;
      } else if (act === 10) {
        for (let j = 0; j < n; ++j) {
          if (sHpAfter[j] > 0) {
            sEffCount[j] += 1;
            sEffDef[j] += 15;
          }
        }
      }
    }

    // Phase 3: boss action
    let holder = -1;
    let holderTaunt = -1;
    let holderThreat = -1;
    for (let i = 0; i < n; ++i) {
      if (sHpAfter[i] <= 0) continue;
      const isTaunt = sTimer[i] > 0 ? 1 : 0;
      const thr = sThreatHalf[i];
      if (isTaunt > holderTaunt || (isTaunt === holderTaunt && thr > holderThreat)) {
        holderTaunt = isTaunt;
        holderThreat = thr;
        holder = i;
      }
    }

    let targetCount = 0;
    if (!bossDefeated) {
      if (bossCode === 6) {
        bossHp += 500;
        if (bossHp > 10_000) bossHp = 10_000;
      } else if (BOSS_IS_ATTACK[bossCode]) {
        const isMagic = BOSS_IS_MAGIC[bossCode] !== 0;
        const isAoe = BOSS_IS_AOE[bossCode] !== 0;
        const factor = BOSS_FACTOR[bossCode];

        const startIdx = isAoe ? 0 : holder;
        const endIdx = isAoe ? n : (holder !== -1 ? holder + 1 : 0);

        for (let j = startIdx; j < endIdx; ++j) {
          if (j < 0 || sHpAfter[j] <= 0) continue;
          sTargeted[j] = 1;
          targetCount++;

          const act = sAction[j];
          if ((!isMagic && act === 4) || (isMagic && act === 5)) {
            continue;
          }

          bossDamageCalls++;
          const mb = (memberBase + j) * 13;
          const def = isMagic ? memberInts[mb + 5] : (memberInts[mb + 4] + sEffDef[j]);
          const reduction = def / (def + 100);
          const factored = bossRaw * factor;
          const mitigated = Math.floor(factored * (1 - reduction));
          let dmg = mitigated < 1 ? 1 : mitigated;
          if (act === 0) {
            const defended = Math.floor(dmg * (1 - 0.35));
            dmg = defended < 1 ? 1 : defended;
          }

          sDmgTaken[j] = dmg;
          if (j === holder) sDmgAbsorbed[j] = dmg;
          sHpAfter[j] = sHpAfter[j] > dmg ? sHpAfter[j] - dmg : 0;
        }
      }
    }

    // Phase 4: end of round
    let allDead = 1;
    let outAt = outStarts[g];
    const headerBase = outAt;
    outAt += header;

    for (let i = 0; i < n; ++i) {
      if (sTimer[i] > 0) {
        if (sTimer[i] === 1) {
          sThreatHalf[i] = sThreatHalf[i] > 1000 ? sThreatHalf[i] - 1000 : 0;
        }
        sTimer[i] -= 1;
      }

      const mb = (memberBase + i) * 13;
      let stam = memberInts[mb + 1];
      let mana = memberInts[mb + 2];
      const act = sAction[i];
      if (sAlive[i] && sExhausted[i] === 0) {
        stam -= STAMINA_COST[act];
        mana -= MANA_COST[act];
      }
      stam += 10;
      if (stam > 100) stam = 100;
      mana += 5;
      if (mana > 100) mana = 100;

      const isDead = sHpAfter[i] === 0 ? 1 : 0;
      if (!isDead) allDead = 0;

      outputs[outAt++] = act;
      outputs[outAt++] = sExhausted[i];
      outputs[outAt++] = sHit[i];
      outputs[outAt++] = sCrit[i];
      outputs[outAt++] = sDmgDealt[i];
      outputs[outAt++] = sHealDone[i];
      outputs[outAt++] = sDmgTaken[i];
      outputs[outAt++] = sDmgAbsorbed[i];
      outputs[outAt++] = sHpAfter[i];
      outputs[outAt++] = stam;
      outputs[outAt++] = mana;
      outputs[outAt++] = round + 1;
      outputs[outAt++] = isDead;
      outputs[outAt++] = sThreatHalf[i];
      outputs[outAt++] = sTimer[i];
      outputs[outAt++] = sTargeted[i];
      outputs[outAt++] = sEffCount[i];
      outputs[outAt++] = sEffDef[i];
    }

    outputs[headerBase] = n;
    outputs[headerBase + 1] = bossHp;
    outputs[headerBase + 2] = bossDefeated;
    outputs[headerBase + 3] = allDead;
    outputs[headerBase + 4] = targetCount;
    outputs[headerBase + 5] = dieCalls;
    outputs[headerBase + 6] = hitCalls;
    outputs[headerBase + 7] = playerDamageCalls;
    outputs[headerBase + 8] = criticalCalls;
    outputs[headerBase + 9] = bossDamageCalls;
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

function dump(outputs, outStarts, groupSizes) {
  const fd = openSync('round.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const start = outStarts[i];
      const len = header + groupSizes[i] * width;
      text += (i + 1);
      for (let j = 0; j < len; ++j) {
        text += '\t' + outputs[start + j];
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

const isGame = mode === 'game';
const runBatch = isGame ? runGame : runNumeric;

writeSync(1, 'START\n');
const start = hrtime.bigint();
const parsed = parseInputs(isGame);
const parseNs = hrtime.bigint() - start;
const outputs = new Float64Array(parsed.totalOut).fill(-1);
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    runBatch(parsed, outputs);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs, parsed.outStarts, parsed.groupSizes);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
