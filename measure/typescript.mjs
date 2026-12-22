// Node 24, using the same TypeScript loader and game module as the pinned baseline.
import { closeSync, openSync, readFileSync, writeSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';

const game = new URL(process.argv[2] || '../../../', import.meta.url);
const calculator = new URL('packages/game-engine/src/turns/turnCalculator.ts', game).href;
const constants = new URL('packages/shared/src/constants/gameConstants.ts', game).href;
const hooks = registerHooks({
  resolve(name, context, next) {
    if (name === calculator || (context.parentURL === calculator && name === '@pocketrealm/shared')) {
      return { shortCircuit: true, url: name === calculator ? calculator : constants, format: 'module-typescript' };
    }
    return next(name, context);
  },
});
const { spendTurns } = await import(calculator);
hooks.deregister();

const rows = 1_000_000;
const clock = hrtime.bigint;
function parse() {
  const balances = new Uint32Array(rows);
  const costs = new Uint32Array(rows);
  const data = readFileSync('spend.in');
  let at = 0;
  function integer(delimiter) {
    let n = 0;
    const start = at;
    while (data[at] >= 48 && data[at] <= 57) n = n * 10 + data[at++] - 48;
    if (at === start || data[at++] !== delimiter || n > 0xffff_ffff) throw Error('Malformed TSV');
    return n;
  }
  for (let i = 0; i < rows; ++i) {
    if (integer(9) !== i + 1) throw Error('Invalid row ID');
    balances[i] = integer(9);
    costs[i] = integer(10);
    if (balances[i] > 0x7fff_ffff) throw Error('Outside signed output range');
  }
  if (at !== data.length) throw Error('Unexpected trailing data');
  return { balances, costs };
}

function batch(balances, costs, output) {
  for (let i = 0; i < rows; ++i) output[i] = spendTurns(balances[i], costs[i]) ?? -1;
}

function checksum(output) {
  let sum = 0;
  for (let i = 0; i < rows; ++i) sum += output[i] + 1;
  return sum;
}

function dump(output) {
  const fd = openSync('spend.node.tsv', 'w');
  let text = '';
  try {
    for (let i = 0; i < rows; ++i) {
      text += (i + 1) + '\t' + output[i] + '\n';
      if (text.length >= 65536 || i + 1 === rows) {
        if (writeSync(fd, text) !== text.length) throw Error('Short write');
        text = '';
      }
    }
  } finally {
    closeSync(fd);
  }
}

writeSync(1, 'START\n');
const start = clock();
const { balances, costs } = parse();
const parseNs = clock() - start;
const output = new Int32Array(rows);
writeSync(1, 'READY ' + parseNs + '\n');
for await (const command of createInterface({ input: process.stdin })) {
  if (command === 'QUIT') break;
  if (command === 'RUN') {
    const before = clock();
    batch(balances, costs, output);
    const elapsed = clock() - before;
    writeSync(1, 'RESULT ' + elapsed + ' ' + checksum(output) + '\n');
  } else if (command === 'DUMP') {
    dump(output);
    writeSync(1, 'DUMPED\n');
  } else {
    throw Error('Unexpected command');
  }
}
