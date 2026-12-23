import { readFileSync, writeFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';

const mode = process.argv[2];
if (process.argv.length !== 3 || (mode !== 'numeric' && mode !== 'game')) {
  throw Error('Usage: node duel/bench.mjs <game|numeric>');
}
const game = mode === 'game' ? await import('./game.mjs') : null;
const ROWS = 2048, INPUT = 822, FIELDS = 14, STRIDE = 4 + 100 * FIELDS;
const limits = [100, 100, 100, 30, 100, 100, 60, 60, 14, 14];

function parse() {
  const data = readFileSync('battle.in');
  const values = new Uint16Array(ROWS * INPUT);
  const fights = game ? [] : null;
  let at = 0;
  function uint(delimiter, max) {
    const start = at;
    let n = 0;
    while (data[at] >= 48 && data[at] <= 57) {
      n = n * 10 + data[at++] - 48;
      if (n > max) throw Error('Field out of bounds');
    }
    if (start === at || data[at++] !== delimiter) throw Error('Malformed TSV');
    return n;
  }

  for (let i = 0; i < ROWS; i++) {
    if (uint(9, ROWS) !== i + 1) throw Error('Invalid ID');
    const base = i * INPUT;
    for (let j = 0; j < INPUT; j++) {
      values[base + j] = uint(j === INPUT - 1 ? 10 : 9, j < 20 ? limits[j % 10] : 999);
    }
    for (let p = base; p < base + 20; p += 10) {
      if (!values[p] || !values[p + 6] || values[p + 6] > values[p + 7]) {
        throw Error('Invalid HP or damage range');
      }
    }
    if (game) {
      fights.push({
        a: game.fighter('A', values.subarray(base, base + 10)),
        b: game.fighter('B', values.subarray(base + 10, base + 20)),
        tape: values.subarray(base + 20, base + INPUT),
      });
    }
  }
  if (at !== data.length) throw Error('Trailing data');
  return fights ?? values;
}

function runGame(fights, out) {
  for (let i = 0; i < ROWS; i++) {
    const { a, b, tape } = fights[i];
    game.play(a, b, tape, out, i * STRIDE, false);
  }
}

const staminaCost = [0, 20, 0, 35, 0, 0, 35, 0, 25, 0, 15, 35];
const manaCost = [0, 0, 15, 0, 30, 20, 0, 35, 10, 30, 10, 0];
const factor = [0, 1, 1.2, 0, 0, 0, 2, 1, 0.9, 0, 0, 1.8];

function mitigate(raw, defence) {
  return Math.max(1, Math.floor(raw * (1 - defence / (defence + 100))));
}

// Paired A/B slots. Only poison and regeneration have order-sensitive ticks.
// Expiries are exclusive round indices, so refresh preserves insertion order.
const HP = 0, ST = 2, MP = 4, DEF = 6, FORT = 8;
const POISON = 10, REGEN = 12, TICK = 14, POISON_FIRST = 16;

function heal(s, side, amount, out, r) {
  const gain = Math.min(amount, 100 - s[HP + side]);
  s[HP + side] += gain;
  out[r + 6 + side] += gain;
}

function runNumeric(input, out, s) {
  for (let i = 0; i < ROWS; i++) {
    const base = i * INPUT, start = i * STRIDE;
    s.fill(0);
    for (let side = 0; side < 2; side++) {
      const p = base + side * 10;
      s[HP + side] = input[p];
      s[ST + side] = input[p + 1];
      s[MP + side] = input[p + 2];
    }
    let cursor = base + 20;
    const a = input[base + 3] + Math.floor(input[cursor++] / 1000 * 20);
    const b = input[base + 13] + Math.floor(input[cursor++] / 1000 * 20);
    const first = a >= b ? 0 : 1;
    let total = 0, rounds = 0;
    while (rounds < 100 && s[HP] > 0 && s[HP + 1] > 0) {
      const turn = rounds++;
      const r = start + 4 + FIELDS * turn;
      out.fill(0, r + 2, r + 8);
      for (let side = 0; side < 2; side++) {
        const p = base + side * 10;
        if (turn) {
          s[ST + side] = Math.min(100, s[ST + side] + 10);
          s[MP + side] = Math.min(100, s[MP + side] + 5);
        }
        const k = input[p + 8 + (turn & 1)];
        out[r + side] = k < 12 && s[ST + side] >= staminaCost[k] &&
          s[MP + side] >= manaCost[k] ? k : 0;
        s[DEF + side] = input[p + 4] + (s[FORT + side] > turn ? 30 : 0);
      }
      for (let j = 0; j < 2; j++) {
        const side = first ^ j, target = 1 - side;
        const k = out[r + side], stance = out[r + target];
        s[ST + side] -= staminaCost[k];
        s[MP + side] -= manaCost[k];
        if (s[HP + side] <= 0) break;
        out[r + 2 + side] = 1;
        if (k === 5) heal(s, side, 20, out, r);
        if (k === 10) s[FORT + side] = turn + 3;
        if (k === 9) {
          if (s[REGEN + side] <= turn) s[POISON_FIRST + side] = +(s[POISON + side] > turn);
          s[REGEN + side] = turn + 4;
        }
        const magic = k === 2 || k === 7;
        if (!factor[k] || stance === (magic ? 4 : 3)) continue;
        const die = Math.floor(input[cursor++] / 1000 * 20) + 1;
        if (die === 1 || (die !== 20 && input[cursor++] / 1000 >= 0.5)) continue;

        const p = base + 10 * side;
        const low = input[p + 6];
        const raw = low + Math.floor(input[cursor++] / 1000 * (input[p + 7] - low + 1));
        const channel = stance === 5 || stance === 6 ? 1.5 : 1;
        let scaled = Math.floor(raw * factor[k] * channel);
        if (input[cursor++] / 1000 < 0.05) scaled = Math.floor(scaled * 1.5);
        const magicDef = input[base + 10 * target + 5];
        let defence = magic ? magicDef : s[DEF + target];
        if (k === 11) defence = Math.floor(defence / 2);
        let damage = mitigate(scaled, defence);
        if (!stance) damage = Math.max(1, Math.floor(damage * (1 - 0.35)));
        s[HP + target] -= damage;
        out[r + 4 + side] = damage;
        if (k === 7) heal(s, side, Math.floor(damage / 4), out, r);
        if (k === 8) {
          if (s[POISON + target] <= turn) s[POISON_FIRST + target] = +(s[REGEN + target] <= turn);
          s[POISON + target] = turn + 3;
          s[TICK + target] = mitigate(5 + Math.floor(damage / 5), magicDef);
        }
      }
      if (s[HP] > 0 && s[HP + 1] > 0) {
        for (let side = 0; side < 2; side++) {
          const regen = s[REGEN + side] > turn;
          if (regen && !s[POISON_FIRST + side]) heal(s, side, 8, out, r);
          if (s[POISON + side] > turn) {
            s[HP + side] -= s[TICK + side];
            out[r + 4 + (1 - side)] += s[TICK + side];
          }
          if (regen && s[POISON_FIRST + side]) heal(s, side, 8, out, r);
        }
      }
      total += out[r + 4];
      for (let j = 0; j < 6; j++) out[r + 8 + j] = Math.max(0, s[j]);
    }
    out[start] = (s[HP] > 0) === (s[HP + 1] > 0) ? 3 : s[HP] > 0 ? 1 : 2;
    out[start + 1] = rounds;
    out[start + 2] = cursor - base - 20;
    out[start + 3] = total;
  }
}

function checksum(out) {
  let sum = 0;
  for (let i = 0; i < out.length; i += STRIDE) {
    const end = i + 4 + out[i + 1] * FIELDS;
    for (let j = i; j < end; j++) sum += out[j];
  }
  return sum;
}

function dump(out) {
  const lines = [];
  for (let i = 0; i < out.length; i += STRIDE) {
    const end = i + 4 + out[i + 1] * FIELDS;
    lines.push((lines.length + 1) + '\t' + out.subarray(i, end).join('\t'));
  }
  writeFileSync('battle.node.tsv', lines.join('\n') + '\n');
}

const run = game ? runGame : runNumeric;
writeSync(1, 'START\n');
const start = hrtime.bigint();
const inputs = parse();
const parseNs = hrtime.bigint() - start;
const outputs = new Int32Array(ROWS * STRIDE).fill(-1);
const scratch = new Int32Array(18).fill(-1);
writeSync(1, 'READY ' + parseNs + '\n');
for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    run(inputs, outputs, scratch);
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(outputs) + '\n');
  } else if (command === 'DUMP') {
    dump(outputs);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
