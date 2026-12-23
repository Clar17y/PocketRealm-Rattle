import { readFileSync, writeFileSync, writeSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';

const mode = process.argv[2];
if (process.argv.length !== 3 || (mode !== 'game' && mode !== 'numeric')) {
  throw Error('Usage: node rotation/bench.mjs <game|numeric>');
}
const game = mode === 'game' ? await import('./game.mjs') : null;
const ROWS = 8192, HEADER = 22, DEFINITION = 17, SLOT = 4;
const LIMIT = 1_000_000;

function parse() {
  const lines = readFileSync('build.in', 'latin1').split('\n');
  if (lines.length !== ROWS + 1 || lines.pop() !== '') throw Error('Invalid row count or terminator');
  const view = new DataView(new ArrayBuffer(8));
  let size = 0;
  const rows = lines.map((line, index) => {
    const fields = line.split('\t');
    let at = 0;
    function decimal() {
      const token = fields[at++];
      if (!/^(?:0|[1-9][0-9]*)$/.test(token)) throw Error('Invalid decimal on row ' + (index + 1));
      return token;
    }
    function uint(max = LIMIT) {
      const n = Number(decimal());
      if (n > max) throw Error('Field out of range on row ' + (index + 1));
      return n;
    }
    if (uint(ROWS) !== index + 1) throw Error('Invalid row ID');
    const id = uint(0xffffffff), name = uint(0xffffffff);
    const stats = [uint(), uint(1), uint(), uint(1), uint(), uint(), uint(), uint(),
      uint(), uint(), uint(), uint(1)];
    const base = uint(128), count = base + uint(128 - base), capacity = uint(256);
    const spells = [];
    for (let i = 0; i < count; i++) {
      const round = uint(256), raw = new Uint8Array(uint(256));
      for (let j = 0; j < raw.length; j++) raw[j] = uint(127);
      const damage = uint(), present = uint(1), heal = uint(), effect = uint(2), stat = uint(4);
      const bits = BigInt(decimal());
      if (bits > 0xffffffffffffffffn) throw Error('Invalid modifier bits');
      view.setBigUint64(0, bits);
      const modifier = view.getFloat64(0), duration = uint();
      if (!(Math.abs(modifier) <= LIMIT)) throw Error('Invalid modifier');
      spells.push(game
        ? [round, String.fromCharCode(...raw), damage, present, heal, effect, stat, modifier, duration]
        : { round, raw, damage, present, heal, effect, stat, modifier, duration });
    }
    if (at !== fields.length) throw Error('Extra fields');
    const start = size;
    size += HEADER + count * DEFINITION + capacity * SLOT;
    const input = game
      ? game.prepare(id, name, stats, spells.slice(0, base), spells.slice(base))
      : { id, name, stats, spells };
    return { input, count, capacity, start };
  });
  return { rows, size };
}

// The shared mob_spell_ prefix is implicit. Compare exact normalized suffixes.
function sameKey(keys, a, b, length) {
  for (let j = 0; j < length; j++) {
    if (keys[a * 256 + j] !== keys[b * 256 + j]) return false;
  }
  return true;
}

function numeric(row, out, keys, last) {
  const { input, start, count, capacity } = row;
  const { id, name, stats: s, spells } = input;
  const dict = start + HEADER;
  let required = count === 0 ? 1 : 0;
  for (let i = 0; i < count; i++) {
    const spell = spells[i], raw = spell.raw;
    required = Math.max(required, spell.round);
    for (let j = 0; j < raw.length; j++) {
      const c = raw[j];
      keys[i * 256 + j] = c >= 65 && c <= 90 ? c + 32
        : (c >= 97 && c <= 122) || (c >= 48 && c <= 57) ? c : 95;
    }
    let first = 0;
    while (first < i && (spells[first].raw.length !== raw.length ||
      !sameKey(keys, first, i, raw.length))) first++;
    out[dict + i * DEFINITION] = first + 1;
    last[first] = i + 1;
  }

  out[start] = id;
  out[start + 1] = name;
  out[start + 2] = s[1] ? s[2] : s[0];
  out[start + 3] = s[3] ? s[4] : s[0];
  out[start + 4] = s[5];
  out[start + 5] = s[5];
  out[start + 6] = s[6];
  out[start + 7] = s[7];
  out[start + 8] = s[8];
  out[start + 9] = 0;
  out[start + 10] = s[9];
  out[start + 11] = s[10];
  out[start + 12] = 0;
  out[start + 13] = s[11];
  out[start + 14] = out[start + 15] = Infinity;
  out[start + 16] = 0;
  out[start + 17] = out[start + 18] = Infinity;
  out[start + 19] = 0;
  out[start + 20] = required;
  out[start + 21] = Number(required <= capacity);

  for (let i = 0; i < count; i++) {
    const d = dict + i * DEFINITION;
    const winner = last[out[d] - 1], x = spells[winner - 1];
    const attack = Number(x.damage !== 0), heal = x.present ? x.heal : 0;
    const fx = x.effect === 2;
    out[d + 1] = winner;
    out[d + 2] = attack ? 2 : Number(heal !== 0);
    out[d + 3] = out[d + 4] = out[d + 5] = attack;
    out[d + 6] = x.present;
    out[d + 7] = heal;
    out[d + 8] = Number(heal !== 0 || (!attack && x.effect !== 0));
    out[d + 9] = Number(fx);
    out[d + 10] = fx ? x.stat : 0;
    out[d + 11] = fx ? x.modifier : 0;
    out[d + 12] = fx ? x.duration : 0;
    out[d + 13] = Number(fx && x.modifier < 0);
    out[d + 14] = 1;
    out[d + 15] = out[d + 16] = 0;
  }

  if (required > capacity) return;
  let p = dict + count * DEFINITION;
  for (let j = 0; j < required; j++) {
    let i = 0;
    while (i < count && spells[i].round !== j + 1) i++;
    const d = dict + i * DEFINITION;
    out[p++] = j;
    out[p++] = i < count ? i + 1 : 0;
    out[p++] = i < count ? out[d] : 0;
    out[p++] = i < count ? out[d + 1] : 0;
  }
}

function run() {
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (game) game.project(row.input, row.capacity, output, row.start);
    else numeric(row, output, keys, last);
  }
}

function collect(dump) {
  let sum = 0;
  const lines = dump ? [] : null;
  for (let i = 0; i < rows.length; i++) {
    const { start, count, capacity } = rows[i];
    const slots = HEADER + count * DEFINITION;
    const end = slots + SLOT * (output[start + 21] ? output[start + 20] : 0);
    let line = dump ? String(i + 1) : '';
    for (let j = 0; j < end; j++) {
      const p = start + j;
      const floating = (j >= 14 && j < 20) ||
        (j >= HEADER && j < slots && (j - HEADER) % DEFINITION === 11);
      if (dump) line += '\t' + (floating ? words[p] : output[p]);
      else sum += floating ? (halves[2 * p] ^ halves[2 * p + 1]) >>> 0 : output[p];
    }
    for (let j = end; j < slots + SLOT * capacity; j++) {
      if (output[start + j] !== -1) throw Error('Unused slot overwritten');
    }
    if (dump) lines.push(line + '\n');
  }
  if (dump) writeFileSync('build.node.tsv', lines.join(''));
  if (!Number.isSafeInteger(sum)) throw Error('Inexact checksum');
  return sum;
}

writeSync(1, 'START\n');
const start = hrtime.bigint();
const { rows, size } = parse();
const parseNs = hrtime.bigint() - start;
const output = new Float64Array(size).fill(-1);
const halves = new Uint32Array(output.buffer), words = new BigUint64Array(output.buffer);
const keys = new Uint8Array(128 * 256).fill(255), last = new Uint8Array(128).fill(255);
writeSync(1, 'READY ' + parseNs + '\n');
for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = hrtime.bigint();
    run();
    const elapsed = hrtime.bigint() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + collect(false) + '\n');
  } else if (command === 'DUMP') {
    collect(true);
    writeSync(1, 'DUMPED\n');
  } else throw Error('Unexpected command');
}
