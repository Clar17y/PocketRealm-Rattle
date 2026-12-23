// Node 24 benchmark worker for the bounded raid round transition (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';

const ROWS = 8192;
const MAX_PLAYERS = 8;
const MAX_ENEMIES = 8;
const PLAYER_STRIDE = 11;
const ENEMY_STRIDE = 5;
const TAPE_STRIDE = 3;
const ROW_PLAYER_STRIDE = MAX_PLAYERS * PLAYER_STRIDE;
const ROW_ENEMY_STRIDE = MAX_ENEMIES * ENEMY_STRIDE;
const ROW_TAPE_STRIDE = (MAX_PLAYERS + MAX_ENEMIES) * TAPE_STRIDE;
const MAX_OUT_STRIDE = 10 + 17 * MAX_PLAYERS + 5 * MAX_ENEMIES;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node raidround/bench.mjs <game|numeric>');
}

const VALID_ACTIONS = new Uint8Array(12);
for (const code of [0, 1, 4, 5, 6, 7, 8, 11]) VALID_ACTIONS[code] = 1;

const STAMINA_COST = new Uint8Array([0, 20, 0, 0, 35, 0, 0, 0, 20, 0, 0, 0]);
const MANA_COST = new Uint8Array([0, 0, 0, 0, 0, 30, 35, 20, 0, 0, 0, 0]);

function parse() {
  const turns = new Uint32Array(ROWS);
  const playerCounts = new Uint8Array(ROWS);
  const enemyCounts = new Uint8Array(ROWS);
  const playersData = new Uint32Array(ROWS * ROW_PLAYER_STRIDE);
  const enemiesData = new Uint32Array(ROWS * ROW_ENEMY_STRIDE);
  const tapeData = new Uint32Array(ROWS * ROW_TAPE_STRIDE);

  const data = readFileSync('round.in');
  let at = 0;

  function uint32(delimiter) {
    if (at >= data.length) throw Error('Malformed TSV');
    const first = data[at];
    if (first < 48 || first > 57) throw Error('Malformed TSV');
    let n = first - 48;
    at++;
    if (first === 48) {
      if (at < data.length && data[at] >= 48 && data[at] <= 57) {
        throw Error('Leading zero in TSV');
      }
    } else {
      while (at < data.length && data[at] >= 48 && data[at] <= 57) {
        n = n * 10 + (data[at++] - 48);
        if (n > 0xffff_ffff) throw Error('Integer overflow in TSV');
      }
    }
    if (at >= data.length || data[at++] !== delimiter) {
      throw Error('Malformed TSV');
    }
    return n;
  }

  function bounded(delimiter, min, max) {
    const v = uint32(delimiter);
    if (v < min || v > max) throw Error(`Field out of bounds: ${v}`);
    return v;
  }

  for (let i = 0; i < ROWS; ++i) {
    if (uint32(9) !== i + 1) throw Error('Invalid row ID');
    const turn = bounded(9, 1, 65535);
    const n = bounded(9, 1, MAX_PLAYERS);
    const m = bounded(9, 1, MAX_ENEMIES);
    turns[i] = turn;
    playerCounts[i] = n;
    enemyCounts[i] = m;

    const pBase = i * ROW_PLAYER_STRIDE;
    for (let p = 0; p < n; ++p) {
      const o = pBase + p * PLAYER_STRIDE;
      playersData[o] = bounded(9, 0, 1000);          // hp
      playersData[o + 1] = bounded(9, 0, 100);       // stamina
      playersData[o + 2] = bounded(9, 0, 100);       // mana
      const act = bounded(9, 0, 11);                 // desired action
      if (!VALID_ACTIONS[act]) throw Error(`Invalid action: ${act}`);
      playersData[o + 3] = act;
      playersData[o + 4] = bounded(9, 0, 1024);      // physical armour
      playersData[o + 5] = bounded(9, 0, m + 1);     // target
      playersData[o + 6] = bounded(9, 0, n + 1);     // manual heal
      playersData[o + 7] = bounded(9, 0, 1_000_000_000); // threat half
      playersData[o + 8] = bounded(9, 0, 3);         // timer
      playersData[o + 9] = bounded(9, 0, 1);         // root
      playersData[o + 10] = bounded(9, 0, 1024);     // burn
    }

    const eBase = i * ROW_ENEMY_STRIDE;
    for (let e = 0; e < m; ++e) {
      const o = eBase + e * ENEMY_STRIDE;
      enemiesData[o] = bounded(9, 0, 1000);          // hp
      enemiesData[o + 1] = bounded(9, 0, 1024);      // armour
      enemiesData[o + 2] = bounded(9, 0, 1);         // magic
      enemiesData[o + 3] = bounded(9, 0, 1);         // pinned
      enemiesData[o + 4] = bounded(9, 0, 1024);      // burn
    }

    const tBase = i * ROW_TAPE_STRIDE;
    const totalRolls = n + m;
    for (let r = 0; r < totalRolls; ++r) {
      const o = tBase + r * TAPE_STRIDE;
      tapeData[o] = bounded(9, 0, 999);              // hit
      tapeData[o + 1] = bounded(9, 1, 1024);         // raw
      tapeData[o + 2] = bounded(r + 1 === totalRolls ? 10 : 9, 0, 1); // crit
    }
  }

  if (at !== data.length) throw Error('Unexpected trailing data');
  return { turns, playerCounts, enemyCounts, playersData, enemiesData, tapeData };
}

// Preallocated scratch buffers for numeric mode.
const pEntryHp = new Uint32Array(MAX_PLAYERS);
const pHp = new Uint32Array(MAX_PLAYERS);
const pStamina = new Uint32Array(MAX_PLAYERS);
const pMana = new Uint32Array(MAX_PLAYERS);
const pResolved = new Uint8Array(MAX_PLAYERS);
const pExhausted = new Uint8Array(MAX_PLAYERS);
const pArmour = new Uint32Array(MAX_PLAYERS);
const pPrefTarget = new Uint8Array(MAX_PLAYERS);
const pManualHeal = new Uint8Array(MAX_PLAYERS);
const pThreat = new Float64Array(MAX_PLAYERS);
const pTimer = new Uint8Array(MAX_PLAYERS);
const pBurn = new Uint32Array(MAX_PLAYERS);
const pTargetMob = new Uint8Array(MAX_PLAYERS);
const pHit = new Uint8Array(MAX_PLAYERS);
const pCrit = new Uint8Array(MAX_PLAYERS);
const pDmgDealt = new Uint32Array(MAX_PLAYERS);
const pHealDone = new Uint32Array(MAX_PLAYERS);
const pHealTarget = new Uint8Array(MAX_PLAYERS);
const pDmgTaken = new Uint32Array(MAX_PLAYERS);
const pBurnTaken = new Uint32Array(MAX_PLAYERS);

const eEntryHp = new Uint32Array(MAX_ENEMIES);
const eHp = new Uint32Array(MAX_ENEMIES);
const eArmour = new Uint32Array(MAX_ENEMIES);
const eMagic = new Uint8Array(MAX_ENEMIES);
const ePinned = new Uint8Array(MAX_ENEMIES);
const eBurn = new Uint32Array(MAX_ENEMIES);
const eResp = new Uint8Array(MAX_ENEMIES);
const eTargetPlayer = new Uint8Array(MAX_ENEMIES);
const eDmgDealt = new Uint32Array(MAX_ENEMIES);
const eBurnTaken = new Uint32Array(MAX_ENEMIES);

function mitigate(scaled, def) {
  const reduction = def / (def + 100);
  const mitigated = Math.floor(scaled * (1 - reduction));
  return mitigated < 1 ? 1 : mitigated;
}

function runNumeric(parsed, outputs) {
  const { turns, playerCounts, enemyCounts, playersData, enemiesData, tapeData } = parsed;

  for (let i = 0; i < ROWS; ++i) {
    const turn = turns[i];
    const n = playerCounts[i];
    const m = enemyCounts[i];
    const pBase = i * ROW_PLAYER_STRIDE;
    const eBase = i * ROW_ENEMY_STRIDE;
    const tBase = i * ROW_TAPE_STRIDE;

    // Load players and resolve Phase 1 (actions & taunts).
    for (let p = 0; p < n; ++p) {
      const o = pBase + p * PLAYER_STRIDE;
      const hp = playersData[o];
      const stamina = playersData[o + 1];
      const mana = playersData[o + 2];
      const desired = playersData[o + 3];
      const root = playersData[o + 9];

      pEntryHp[p] = hp;
      pHp[p] = hp;
      pStamina[p] = stamina;
      pMana[p] = mana;
      pArmour[p] = playersData[o + 4];
      pPrefTarget[p] = playersData[o + 5];
      pManualHeal[p] = playersData[o + 6];
      let threat = playersData[o + 7];
      let timer = playersData[o + 8];
      pBurn[p] = playersData[o + 10];

      let resolved = 0;
      let exhausted = 0;
      if (hp > 0 && root === 0) {
        if (desired === 11 || stamina < STAMINA_COST[desired] || mana < MANA_COST[desired]) {
          exhausted = 1;
        } else {
          resolved = desired;
        }
      }
      if (resolved === 8) {
        threat += 1000;
        timer = 2;
      }

      pResolved[p] = resolved;
      pExhausted[p] = exhausted;
      pThreat[p] = threat;
      pTimer[p] = timer;

      pTargetMob[p] = 0;
      pHit[p] = 0;
      pCrit[p] = 0;
      pDmgDealt[p] = 0;
      pHealDone[p] = 0;
      pHealTarget[p] = 0;
      pDmgTaken[p] = 0;
      pBurnTaken[p] = 0;
    }

    // Load enemies.
    for (let e = 0; e < m; ++e) {
      const o = eBase + e * ENEMY_STRIDE;
      const hp = enemiesData[o];
      eEntryHp[e] = hp;
      eHp[e] = hp;
      eArmour[e] = enemiesData[o + 1];
      eMagic[e] = enemiesData[o + 2];
      ePinned[e] = enemiesData[o + 3];
      eBurn[e] = enemiesData[o + 4];
      eResp[e] = 0;
      eTargetPlayer[e] = 0;
      eDmgDealt[e] = 0;
      eBurnTaken[e] = 0;
    }

    let used = 0;
    let rawCount = 0;
    let critCount = 0;

    // Phase 2: Player attacks.
    for (let p = 0; p < n; ++p) {
      if (pResolved[p] !== 1) continue;
      const pref = pPrefTarget[p];
      let target = -1;
      if (pref >= 1 && pref <= m && eHp[pref - 1] > 0) {
        target = pref - 1;
      } else {
        let bestHp = 0xffff_ffff;
        for (let e = 0; e < m; ++e) {
          const hp = eHp[e];
          if (hp > 0 && hp < bestHp) {
            bestHp = hp;
            target = e;
          }
        }
      }
      if (target < 0) continue;

      pTargetMob[p] = target + 1;
      const rOff = tBase + used * TAPE_STRIDE;
      used++;
      const hitRoll = tapeData[rOff];
      if (hitRoll < 500) {
        const rawRoll = tapeData[rOff + 1];
        const critRoll = tapeData[rOff + 2];
        rawCount++;
        critCount++;
        pHit[p] = 1;
        pCrit[p] = critRoll;
        const scaled = critRoll !== 0 ? Math.floor(rawRoll * 1.5) : rawRoll;
        const dmg = mitigate(scaled, eArmour[target]);
        eHp[target] = eHp[target] > dmg ? eHp[target] - dmg : 0;
        pDmgDealt[p] = dmg;
        pThreat[p] += dmg * 2;
      }
    }

    // Phase 3: Healing.
    for (let p = 0; p < n; ++p) {
      const act = pResolved[p];
      if (act !== 6 && act !== 7) continue;
      let recip = p;
      let amount = 200;
      if (act === 6) {
        amount = 300;
        const manual = pManualHeal[p];
        if (manual >= 1 && manual <= n && pEntryHp[manual - 1] > 0) {
          recip = manual - 1;
        } else {
          let bestHp = 0xffff_ffff;
          let bestIdx = -1;
          for (let q = 0; q < n; ++q) {
            if (q !== p && pHp[q] > 0 && pHp[q] < bestHp) {
              bestHp = pHp[q];
              bestIdx = q;
            }
          }
          if (bestIdx >= 0) recip = bestIdx;
        }
      }
      const missing = 1000 - pHp[recip];
      const gain = amount < missing ? amount : missing;
      pHp[recip] += gain;
      pHealDone[p] = gain;
      pThreat[p] += gain;
      if (gain > 0) {
        pHealTarget[p] = recip + 1;
      }
    }

    // Phase 4: Enemy attacks.
    for (let e = 0; e < m; ++e) {
      if (eHp[e] === 0) {
        eResp[e] = 0;
        continue;
      }
      if (ePinned[e] !== 0) {
        eResp[e] = 1;
        continue;
      }
      let target = -1;
      let bestTaunt = false;
      let bestThreat = 0;
      for (let p = 0; p < n; ++p) {
        if (pHp[p] === 0) continue;
        const hasTaunt = pTimer[p] > 0;
        const thr = pThreat[p];
        if (
          target < 0 ||
          (hasTaunt && !bestTaunt) ||
          (hasTaunt === bestTaunt && thr > bestThreat)
        ) {
          target = p;
          bestTaunt = hasTaunt;
          bestThreat = thr;
        }
      }
      if (target < 0) {
        eResp[e] = 2;
        continue;
      }
      eTargetPlayer[e] = target + 1;
      const isMagic = eMagic[e] !== 0;
      const tAct = pResolved[target];
      if ((!isMagic && tAct === 4) || (isMagic && tAct === 5)) {
        eResp[e] = 3;
        continue;
      }

      const rOff = tBase + used * TAPE_STRIDE;
      used++;
      const hitRoll = tapeData[rOff];
      if (hitRoll >= 500) {
        eResp[e] = 4;
        continue;
      }
      const rawRoll = tapeData[rOff + 1];
      rawCount++;
      eResp[e] = 5;

      const def = isMagic ? 0 : pArmour[target];
      const mitigated = mitigate(rawRoll, def);
      let dmg = mitigated;
      if (tAct === 6 || tAct === 7) {
        dmg = Math.floor(mitigated * 1.5);
      } else if (tAct === 0) {
        const reduced = Math.floor(mitigated * 0.65);
        dmg = reduced < 1 ? 1 : reduced;
      }

      eDmgDealt[e] = dmg;
      pDmgTaken[target] += dmg;
      pHp[target] = pHp[target] > dmg ? pHp[target] - dmg : 0;
    }

    // Phase 5: Costs, regen, turn, burns, taunt expiry, outcome.
    let playersAlive = 0;
    for (let p = 0; p < n; ++p) {
      const act = pResolved[p];
      let stam = pStamina[p] - STAMINA_COST[act] + 10;
      if (stam > 100) stam = 100;
      pStamina[p] = stam;

      let mana = pMana[p] - MANA_COST[act] + 5;
      if (mana > 100) mana = 100;
      pMana[p] = mana;

      if (pHp[p] > 0 && pBurn[p] > 0) {
        const burn = pBurn[p];
        pBurnTaken[p] = burn;
        pDmgTaken[p] += burn;
        pHp[p] = pHp[p] > burn ? pHp[p] - burn : 0;
      }

      if (pTimer[p] > 0) {
        if (pTimer[p] === 1) {
          pThreat[p] = pThreat[p] > 1000 ? pThreat[p] - 1000 : 0;
        }
        pTimer[p]--;
      }

      if (pHp[p] > 0) playersAlive++;
    }

    let mobsAlive = 0;
    let mobsKilled = 0;
    for (let e = 0; e < m; ++e) {
      if (eHp[e] > 0 && eBurn[e] > 0) {
        const burn = eBurn[e];
        eBurnTaken[e] = burn;
        eHp[e] = eHp[e] > burn ? eHp[e] - burn : 0;
      }
      if (eHp[e] > 0) {
        mobsAlive++;
      } else if (eEntryHp[e] > 0) {
        mobsKilled++;
      }
    }

    let outAt = i * MAX_OUT_STRIDE;
    outputs[outAt++] = n;
    outputs[outAt++] = m;
    outputs[outAt++] = playersAlive;
    outputs[outAt++] = mobsAlive;
    outputs[outAt++] = mobsKilled;
    outputs[outAt++] = mobsAlive === 0 ? 1 : 0;
    outputs[outAt++] = playersAlive === 0 ? 1 : 0;
    outputs[outAt++] = used;
    outputs[outAt++] = rawCount;
    outputs[outAt++] = critCount;

    for (let p = 0; p < n; ++p) {
      outputs[outAt++] = pResolved[p];
      outputs[outAt++] = pExhausted[p];
      outputs[outAt++] = pTargetMob[p];
      outputs[outAt++] = pHit[p];
      outputs[outAt++] = pCrit[p];
      outputs[outAt++] = pDmgDealt[p];
      outputs[outAt++] = pHealDone[p];
      outputs[outAt++] = pHealTarget[p];
      outputs[outAt++] = pDmgTaken[p];
      outputs[outAt++] = pBurnTaken[p];
      outputs[outAt++] = pHp[p];
      outputs[outAt++] = pStamina[p];
      outputs[outAt++] = pMana[p];
      outputs[outAt++] = turn + 1;
      outputs[outAt++] = pHp[p] === 0 ? 1 : 0;
      outputs[outAt++] = pThreat[p];
      outputs[outAt++] = pTimer[p];
    }

    for (let e = 0; e < m; ++e) {
      outputs[outAt++] = eResp[e];
      outputs[outAt++] = eTargetPlayer[e];
      outputs[outAt++] = eDmgDealt[e];
      outputs[outAt++] = eBurnTaken[e];
      outputs[outAt++] = eHp[e];
    }
  }
}

function prepareGroups(parsed, prepare) {
  const { turns, playerCounts, enemyCounts, playersData, enemiesData, tapeData } = parsed;
  const groups = new Array(ROWS);
  for (let i = 0; i < ROWS; ++i) {
    const n = playerCounts[i];
    const m = enemyCounts[i];
    const players = new Array(n);
    const pBase = i * ROW_PLAYER_STRIDE;
    for (let p = 0; p < n; ++p) {
      const o = pBase + p * PLAYER_STRIDE;
      players[p] = [
        playersData[o], playersData[o + 1], playersData[o + 2], playersData[o + 3],
        playersData[o + 4], playersData[o + 5], playersData[o + 6], playersData[o + 7],
        playersData[o + 8], playersData[o + 9], playersData[o + 10],
      ];
    }
    const enemies = new Array(m);
    const eBase = i * ROW_ENEMY_STRIDE;
    for (let e = 0; e < m; ++e) {
      const o = eBase + e * ENEMY_STRIDE;
      enemies[e] = [
        enemiesData[o], enemiesData[o + 1], enemiesData[o + 2], enemiesData[o + 3],
        enemiesData[o + 4],
      ];
    }
    const tape = new Array(n + m);
    const tBase = i * ROW_TAPE_STRIDE;
    for (let r = 0; r < n + m; ++r) {
      const o = tBase + r * TAPE_STRIDE;
      tape[r] = [tapeData[o], tapeData[o + 1], tapeData[o + 2]];
    }
    groups[i] = prepare(turns[i], players, enemies, tape);
  }
  return groups;
}

function runGame(groups, outputs, project) {
  for (let i = 0; i < ROWS; ++i) {
    project(groups[i], outputs, i * MAX_OUT_STRIDE);
  }
}

function checksum(parsed, outputs) {
  const { playerCounts, enemyCounts } = parsed;
  let sum = 0;
  for (let i = 0; i < ROWS; ++i) {
    const base = i * MAX_OUT_STRIDE;
    const len = 10 + 17 * playerCounts[i] + 5 * enemyCounts[i];
    for (let k = 0; k < len; ++k) {
      sum += outputs[base + k];
    }
  }
  if (!Number.isSafeInteger(sum)) throw Error('Inexact aggregate');
  return sum;
}

function dump(parsed, outputs) {
  const { playerCounts, enemyCounts } = parsed;
  const fd = openSync('round.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const base = i * MAX_OUT_STRIDE;
      const len = 10 + 17 * playerCounts[i] + 5 * enemyCounts[i];
      text += (i + 1);
      for (let k = 0; k < len; ++k) {
        text += '\t' + outputs[base + k];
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

const game = mode === 'game' ? await import('./game.mjs') : null;

writeSync(1, 'START\n');
const start = hrtime.bigint();
const parsed = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Float64Array(ROWS * MAX_OUT_STRIDE).fill(-1);
const groups = game ? prepareGroups(parsed, game.prepare) : null;
writeSync(1, 'READY ' + parseNs + '\n');

for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    if (game) {
      runGame(groups, outputs, game.project);
    } else {
      runNumeric(parsed, outputs);
    }
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(parsed, outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(parsed, outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
