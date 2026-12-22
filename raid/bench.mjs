// Node 24 benchmark worker for the bounded raid-round slice (game and numeric modes).
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { game } from './game.mjs';

const ROWS = 100_000;
const IN_STRIDE = 16;
const OUT_STRIDE = 15;

const mode = process.argv[2];
if ((mode !== 'game' && mode !== 'numeric') || process.argv.length !== 3) {
  throw Error('Usage: node bench.mjs <game|numeric>');
}

const BOUNDS = [
  [1, 4096],      // hp
  [1, 4096],      // mob_hp
  [0, 100],       // stamina
  [0, 50],        // mana
  [0, 1024],      // defence
  [0, 1024],      // mob_defence
  [0, 1_000_000], // threat
  [0, 3],         // taunt
  [1, 65535],     // turn
  [0, 1024],      // player_dot
  [0, 1024],      // mob_dot
  [0, 999],       // player_roll
  [1, 1024],      // raw
  [0, 1],         // critical
  [0, 999],       // mob_roll
  [1, 1024],      // reply
];

function parse() {
  const inputs = new Uint32Array(ROWS * IN_STRIDE);
  const data = readFileSync('round.in');
  let at = 0;

  function integer(delimiter) {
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

function armourDamage(raw, defence, critical) {
  const scaled = critical ? Math.floor(raw * 1.5) : raw;
  const retention = 1 - defence / (defence + 100);
  const mitigated = Math.floor(scaled * retention);
  return mitigated > 1 ? mitigated : 1;
}

function batchGame(inputs, outputs) {
  const row = new Array(IN_STRIDE);
  for (let i = 0; i < ROWS; ++i) {
    const inBase = i * IN_STRIDE;
    for (let f = 0; f < IN_STRIDE; ++f) row[f] = inputs[inBase + f];
    const res = game(row, false);
    const outBase = i * OUT_STRIDE;
    for (let f = 0; f < OUT_STRIDE; ++f) outputs[outBase + f] = res[f];
  }
}

function batchNumeric(inputs, outputs) {
  for (let i = 0; i < ROWS; ++i) {
    const b = i * IN_STRIDE;
    const hp = inputs[b];
    const mobHp = inputs[b + 1];
    const stamina = inputs[b + 2];
    const mana = inputs[b + 3];
    const defence = inputs[b + 4];
    const mobDefence = inputs[b + 5];
    const threat = inputs[b + 6];
    const taunt = inputs[b + 7];
    const turn = inputs[b + 8];
    const playerDot = inputs[b + 9];
    const mobDot = inputs[b + 10];
    const playerRoll = inputs[b + 11];
    const raw = inputs[b + 12];
    const critical = inputs[b + 13];
    const mobRoll = inputs[b + 14];
    const reply = inputs[b + 15];

    let action = 0;
    let response = 0;
    let trace = 0;
    let dealt = 0;
    let counter = 0;
    let energy = stamina;

    if (stamina >= 20) {
      energy -= 20;
      action = 1;
      trace = 1;
      if (playerRoll < 500) {
        action = 2 + critical;
        trace = 123;
        dealt = armourDamage(raw, mobDefence, critical);
      }
    }

    const mobAfterDirect = mobHp > dealt ? mobHp - dealt : 0;
    if (mobAfterDirect > 0) {
      response = 1;
      trace = trace * 10 + 4;
      if (mobRoll < 500) {
        response = 2;
        trace = trace * 10 + 5;
        counter = armourDamage(reply, defence, 0);
        if (stamina < 20) {
          const reduced = Math.floor(counter * 65 / 100);
          counter = reduced > 1 ? reduced : 1;
        }
      }
    }

    const hpAfterDirect = hp > counter ? hp - counter : 0;
    const playerTick = hpAfterDirect > 0 ? playerDot : 0;
    const mobTick = mobAfterDirect > 0 ? mobDot : 0;
    const taken = counter + playerTick;
    const hpAfter = hpAfterDirect > playerTick ? hpAfterDirect - playerTick : 0;
    const mobAfter = mobAfterDirect > mobTick ? mobAfterDirect - mobTick : 0;
    const staminaAfter = energy + 10 > 100 ? 100 : energy + 10;
    const manaAfter = mana + 5 > 50 ? 50 : mana + 5;
    const threatPenalty = taunt === 1 ? 500 : 0;
    const threatSum = threat + dealt;
    const threatAfter = threatSum > threatPenalty ? threatSum - threatPenalty : 0;
    const tauntAfter = taunt > 0 ? taunt - 1 : 0;
    const turnAfter = turn + 1;

    const o = i * OUT_STRIDE;
    outputs[o] = action;
    outputs[o + 1] = response;
    outputs[o + 2] = trace;
    outputs[o + 3] = dealt;
    outputs[o + 4] = counter;
    outputs[o + 5] = playerTick;
    outputs[o + 6] = mobTick;
    outputs[o + 7] = taken;
    outputs[o + 8] = hpAfter;
    outputs[o + 9] = mobAfter;
    outputs[o + 10] = staminaAfter;
    outputs[o + 11] = manaAfter;
    outputs[o + 12] = threatAfter;
    outputs[o + 13] = tauntAfter;
    outputs[o + 14] = turnAfter;
  }
}

function checksum(outputs) {
  let sum = 0;
  for (let i = 0; i < outputs.length; ++i) {
    sum += outputs[i];
  }
  return sum;
}

function dump(outputs) {
  const fd = openSync('round.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < ROWS; ++i) {
      const o = i * OUT_STRIDE;
      text += (i + 1) + '\t' +
        outputs[o] + '\t' + outputs[o + 1] + '\t' + outputs[o + 2] + '\t' +
        outputs[o + 3] + '\t' + outputs[o + 4] + '\t' + outputs[o + 5] + '\t' +
        outputs[o + 6] + '\t' + outputs[o + 7] + '\t' + outputs[o + 8] + '\t' +
        outputs[o + 9] + '\t' + outputs[o + 10] + '\t' + outputs[o + 11] + '\t' +
        outputs[o + 12] + '\t' + outputs[o + 13] + '\t' + outputs[o + 14] + '\n';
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
const outputs = new Uint32Array(ROWS * OUT_STRIDE).fill(0xffff_ffff);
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
