import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { isAbsolute, resolve } from 'node:path';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { pathToFileURL } from 'node:url';

const game = process.argv[2];
if (!game || !isAbsolute(game)) throw Error('Expected an absolute game directory');
if (process.argv.length !== 3 && !(process.argv.length === 4 && process.argv[3] === '--numeric')) {
  throw Error('Usage: node regen-node.mjs /path/to/game [--numeric]');
}
const batch = process.argv[3] === '--numeric' ? numericBatch : originalBatch;
const calculator = pathToFileURL(resolve(game, 'packages/game-engine/src/turns/turnCalculator.ts')).href;
const constants = pathToFileURL(resolve(game, 'packages/shared/src/constants/gameConstants.ts')).href;
const hooks = registerHooks({
  resolve(name, context, next) {
    if (name === calculator || (context.parentURL === calculator && name === '@pocketrealm/shared')) {
      return { shortCircuit: true, url: name === calculator ? calculator : constants, format: 'module-typescript' };
    }
    return next(name, context);
  },
});
const { calculateCurrentTurns, calculateTurnProgress, calculateTimeToCapMs, spendTurns } =
  await import(calculator);
hooks.deregister();

const rows = 1_000_000;
const clock = hrtime.bigint;
const start = new Date(0);
const now = new Date(0);

function parse() {
  const input = new Float64Array(rows * 5);
  const data = readFileSync('inputs.tsv');
  let at = 0;
  function integer(delimiter) {
    const first = at;
    let n = 0;
    while (data[at] >= 48 && data[at] <= 57) n = n * 10 + data[at++] - 48;
    if (at === first || data[at++] !== delimiter) throw Error('Malformed TSV');
    return n;
  }
  for (let id = 1, i = 0; id <= rows; ++id, i += 5) {
    if (integer(9) !== id) throw Error('Invalid row ID');
    const stored = integer(9);
    const carry = integer(9);
    const ms = integer(9);
    const speed = integer(9);
    const cap = integer(9);
    const cost = integer(10);
    if (stored > 95041 || carry > 99 || ms > 31_536_000_999 || cost < 1 || cost > 95042 ||
        !((speed === 100 && cap === 64800) || (speed === 110 && cap === 95040))) {
      throw Error('Invalid input at row ' + id);
    }
    input[i] = stored;
    input[i + 1] = carry;
    input[i + 2] = ms;
    input[i + 3] = speed;
    input[i + 4] = cost;
  }
  if (at !== data.length) throw Error('Unexpected trailing data');
  return input;
}

function originalBatch(input, output) {
  for (let i = 0, j = 0; i < input.length; i += 5, j += 4) {
    const carry = input[i + 1];
    now.setTime(input[i + 2]);
    const free = input[i + 3] === 100;
    const rate = free ? 1 : 1.1;
    const cap = free ? 64800 : 95040;
    const whole = calculateCurrentTurns(input[i], start, now, rate, cap, carry);
    const fraction = whole >= cap ? 0 : calculateTurnProgress(start, now, rate, carry);
    output[j] = whole;
    output[j + 1] = fraction;
    output[j + 2] = calculateTimeToCapMs(whole, rate, cap, fraction) ?? -1;
    output[j + 3] = spendTurns(whole, input[i + 4]) ?? -1;
  }
}

// Same loader, inputs and timer, with direct arithmetic instead of the game
// API. Keep the API import in both modes to match process startup work.
function numericBatch(input, output) {
  for (let i = 0, j = 0; i < input.length; i += 5, j += 4) {
    const speed = input[i + 3];
    const limit = speed === 100 ? 6_480_000 : 9_504_000;
    const cost = input[i + 4];
    const credit = Math.min(limit, input[i] * 100 + input[i + 1] + Math.floor(input[i + 2] / 1000) * speed);
    const whole = Math.floor(credit / 100);
    output[j] = whole;
    output[j + 1] = credit % 100;
    output[j + 2] = credit === limit ? -1 : Math.ceil((limit - credit) / speed) * 1000;
    output[j + 3] = whole < cost ? -1 : whole - cost;
  }
}

function checksum(output) {
  let sum = 0;
  for (let i = 0; i < output.length; ++i) sum += output[i] + 1;
  return sum;
}

function dump(output) {
  const fd = openSync('regen.node.tsv', 'w');
  let text = '';
  try {
    for (let id = 1, j = 0; id <= rows; ++id, j += 4) {
      text += id + '\t' + output[j] + '\t' + output[j + 1] + '\t' +
        output[j + 2] + '\t' + output[j + 3] + '\n';
      if (text.length >= 65536 || id === rows) {
        if (writeSync(fd, text) !== text.length) throw Error('Short write');
        text = '';
      }
    }
  } finally {
    closeSync(fd);
  }
}

writeSync(1, 'START\n');
const beforeParse = clock();
const input = parse();
const parseNs = clock() - beforeParse;
const output = new Int32Array(rows * 4).fill(-1);
writeSync(1, 'READY ' + parseNs + '\n');
for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = clock();
    batch(input, output);
    const elapsed = clock() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(output) + '\n');
  } else if (command === 'DUMP') {
    dump(output);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
