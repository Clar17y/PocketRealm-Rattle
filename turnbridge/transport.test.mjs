// Transport, wire-encoding, isolation, and fault-injection tests for
// turnbridge/turnCalculator.ts. Uses scripted protocol fixtures (no turn
// arithmetic impersonation) to verify strict contract compliance and fail-closed
// behavior without a compiled Rattle binary.
import assert from 'node:assert/strict';
import {
  chmodSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import {
  calculateAccruedTurns,
  calculateCurrentTurns,
  calculateTimeToCapMs,
  calculateTurnProgress,
  closeTurnWorker,
  isValidTurnAmount,
  nativeCounts,
  spendTurns,
} from './turnCalculator.ts';

const POSIX_ONLY = process.platform === 'win32' ? { skip: 'POSIX executable shebang required' } : {};

function makeTempDir(t) {
  const dir = mkdtempSync(join(tmpdir(), 'turnbridge-transport-'));
  if (process.platform !== 'win32') {
    chmodSync(dir, 0o700);
  }
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return dir;
}

// Create an executable Node script with embedded behavior so the child runs
// with empty env and zero CLI arguments, matching real worker invocation.
function writeWorkerScript(dir, name, body) {
  const scriptPath = join(dir, name);
  const source = `#!${process.execPath}\n${body}\n`;
  writeFileSync(scriptPath, source, { encoding: 'utf8', mode: 0o700 });
  if (process.platform !== 'win32') {
    chmodSync(scriptPath, 0o700);
  }
  return scriptPath;
}

function makeScriptedWorker(dir, name, {
  logPath,
  mode = 'reply',
  status = '0',
  pos = '0',
  neg = '0',
  rawOutput = null,
  exitCode = 0,
  sequenceOffset = 0,
}) {
  const config = JSON.stringify({
    logPath,
    mode,
    status,
    pos,
    neg,
    rawOutput,
    exitCode,
    sequenceOffset,
  });
  return writeWorkerScript(dir, name, `
const fs = require('node:fs');
const cfg = ${config};
const input = fs.readFileSync(0, 'utf8');
if (cfg.logPath) {
  fs.appendFileSync(cfg.logPath, JSON.stringify({
    input,
    argvLen: process.argv.length,
    envKeys: Object.keys(process.env),
  }) + '\\n', 'utf8');
}
if (cfg.mode === 'timeout') {
  setTimeout(() => {}, 60_000);
} else if (cfg.mode === 'signal') {
  process.kill(process.pid, 'SIGKILL');
} else if (cfg.mode === 'flood') {
  process.stdout.write('1\\t0\\t' + '9'.repeat(65536) + '\\t0\\n');
  process.exit(0);
} else if (cfg.mode === 'raw') {
  const seq = input.split('\\t')[0] || '0';
  process.stdout.write(cfg.rawOutput.replaceAll('{SEQ}', seq));
  process.exit(cfg.exitCode);
} else {
  const seqNum = BigInt(input.split('\\t')[0]);
  const outSeq = (seqNum + BigInt(cfg.sequenceOffset)).toString(10);
  process.stdout.write(outSeq + '\\t' + cfg.status + '\\t' + cfg.pos + '\\t' + cfg.neg + '\\n');
  process.exit(cfg.exitCode);
}
`);
}

function readLog(logPath) {
  return readFileSync(logPath, 'utf8')
    .split('\n')
    .filter(Boolean)
    .map((line) => JSON.parse(line));
}

function f64BitsString(value) {
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0, value, false);
  return view.getBigUint64(0, false).toString(10);
}

test('nativeCounts returns an independent copy of length 6', () => {
  const copy = nativeCounts();
  assert.equal(copy.length, 6);
  const before = [...copy];
  copy[0] = 999_999;
  assert.deepEqual(nativeCounts(), before);
});

test('worker path validation fails closed with no fallback', (t) => {
  const dir = makeTempDir(t);
  const original = process.env.RATTLE_TURN_WORKER;
  t.after(() => {
    if (original === undefined) delete process.env.RATTLE_TURN_WORKER;
    else process.env.RATTLE_TURN_WORKER = original;
  });

  const before = nativeCounts();
  const base = new Date('2025-01-01T00:00:00.000Z');
  const later = new Date('2025-01-01T00:01:00.000Z');

  for (const invalid of [undefined, '', './relative-worker', 'worker', '/tmp/a\0b', dir, join(dir, 'missing')]) {
    if (invalid === undefined) delete process.env.RATTLE_TURN_WORKER;
    else process.env.RATTLE_TURN_WORKER = invalid;

    assert.throws(() => calculateAccruedTurns(base, later), /RATTLE_TURN_WORKER/);
    assert.throws(() => calculateTurnProgress(base, later), /RATTLE_TURN_WORKER/);
    assert.throws(() => calculateCurrentTurns(0, base, later), /RATTLE_TURN_WORKER/);
    assert.throws(() => calculateTimeToCapMs(0), /RATTLE_TURN_WORKER/);
    assert.throws(() => spendTurns(100, 10), /RATTLE_TURN_WORKER/);
    assert.throws(() => isValidTurnAmount(10, 1, 100), /RATTLE_TURN_WORKER/);
  }
  assert.deepEqual(nativeCounts(), before);
});

test('argument domain validation rejects out-of-contract inputs before spawning worker', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const logPath = join(dir, 'calls.jsonl');
  const worker = makeScriptedWorker(dir, 'should-not-run', { logPath });
  const original = process.env.RATTLE_TURN_WORKER;
  process.env.RATTLE_TURN_WORKER = worker;
  t.after(() => {
    if (original === undefined) delete process.env.RATTLE_TURN_WORKER;
    else process.env.RATTLE_TURN_WORKER = original;
  });

  const before = nativeCounts();
  const base = new Date('2025-01-01T00:00:00.000Z');
  const invalidDate = new Date(Number.NaN);
  const tooFarForward = new Date(base.getTime() + 31_536_001_000);
  const tooFarBackward = new Date(base.getTime() - 31_536_001_000);

  // Dates and elapsed bounds
  assert.throws(() => calculateAccruedTurns(/** @type {any} */ ('2025-01-01'), base), TypeError);
  assert.throws(() => calculateAccruedTurns(base, /** @type {any} */ (0)), TypeError);
  assert.throws(() => calculateAccruedTurns(invalidDate, base), RangeError);
  assert.throws(() => calculateAccruedTurns(base, invalidDate), RangeError);
  assert.throws(() => calculateAccruedTurns(base, tooFarForward), RangeError);
  assert.throws(() => calculateAccruedTurns(base, tooFarBackward), RangeError);
  assert.throws(() => calculateTurnProgress(base, tooFarForward), RangeError);
  assert.throws(() => calculateCurrentTurns(0, base, tooFarBackward), RangeError);

  // Unsupported rates
  for (const rate of [0, 0.5, 1.05, 1.2, 2, -1, Number.NaN, Number.POSITIVE_INFINITY]) {
    assert.throws(() => calculateAccruedTurns(base, base, rate), RangeError);
    assert.throws(() => calculateTurnProgress(base, base, rate), RangeError);
    assert.throws(() => calculateCurrentTurns(0, base, base, rate), RangeError);
    assert.throws(() => calculateTimeToCapMs(0, rate), RangeError);
  }

  // Carry bounds (0..99)
  for (const carry of [-1, 100, 0.5, Number.NaN, Number.POSITIVE_INFINITY]) {
    assert.throws(() => calculateAccruedTurns(base, base, 1, carry), RangeError);
    assert.throws(() => calculateTurnProgress(base, base, 1, carry), RangeError);
    assert.throws(() => calculateCurrentTurns(0, base, base, 1, 64_800, carry), RangeError);
    assert.throws(() => calculateTimeToCapMs(0, 1, 64_800, carry), RangeError);
  }

  // Bank cap bounds (1..u32)
  for (const cap of [0, -1, 4_294_967_296, 1.5, Number.NaN]) {
    assert.throws(() => calculateCurrentTurns(0, base, base, 1, cap), RangeError);
    assert.throws(() => calculateTimeToCapMs(0, 1, cap), RangeError);
  }

  // Balance bounds (-u32..u32)
  for (const bal of [4_294_967_296, -4_294_967_296, 1.5, Number.NaN]) {
    assert.throws(() => calculateCurrentTurns(bal, base, base), RangeError);
    assert.throws(() => calculateTimeToCapMs(bal), RangeError);
    assert.throws(() => spendTurns(bal, 1), RangeError);
  }

  // Spend cost bounds (integer <= u32; nonpositive integer is valid wire cost 0)
  for (const cost of [4_294_967_296, 1.5, -0.5, Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
    assert.throws(() => spendTurns(100, cost), RangeError);
  }

  // Finite binary64 bounds for isValidTurnAmount
  for (const bad of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
    assert.throws(() => isValidTurnAmount(bad, 0, 100), RangeError);
    assert.throws(() => isValidTurnAmount(50, bad, 100), RangeError);
    assert.throws(() => isValidTurnAmount(50, 0, bad), RangeError);
  }

  assert.deepEqual(nativeCounts(), before);
  assert.throws(() => readFileSync(logPath, 'utf8'), { code: 'ENOENT' });
});

test('all six operations encode wire requests accurately, isolate env, and increment nativeCounts', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const logPath = join(dir, 'wire.jsonl');
  const originalWorker = process.env.RATTLE_TURN_WORKER;
  const originalCanary = process.env.TURNBRIDGE_CANARY_SECRET;
  process.env.TURNBRIDGE_CANARY_SECRET = 'must-not-leak-to-worker';
  t.after(() => {
    if (originalWorker === undefined) delete process.env.RATTLE_TURN_WORKER;
    else process.env.RATTLE_TURN_WORKER = originalWorker;
    if (originalCanary === undefined) delete process.env.TURNBRIDGE_CANARY_SECRET;
    else process.env.TURNBRIDGE_CANARY_SECRET = originalCanary;
  });

  const base = new Date('2025-01-01T00:00:00.000Z');
  const startCounts = nativeCounts();

  // One backward Champion tick with 99 hundredths leaves a whole-turn debt of one.
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op1-neg', {
    logPath,
    status: '0',
    pos: '0',
    neg: '1',
  });
  assert.equal(calculateAccruedTurns(base, new Date(base.getTime() - 1), 1.1, 99), -1);

  // Op 1: max forward elapsed +31_536_000_999ms with default rate=1, carry=0
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op1-pos', {
    logPath,
    status: '0',
    pos: '31536000',
    neg: '0',
  });
  assert.equal(calculateAccruedTurns(base, new Date(base.getTime() + 31_536_000_999)), 31_536_000);

  // Op 2: backward elapsed -31_536_000_999ms, rate 1.1, carry 0 -> remainder 90
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op2', {
    logPath,
    status: '0',
    pos: '90',
    neg: '0',
  });
  assert.equal(calculateTurnProgress(base, new Date(base.getTime() - 31_536_000_999), 1.1, 0), 90);

  // Op 3: negative stored balance -4294967295, independent custom rate=1 & cap=95040, negative reply below -u32
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op3-custom', {
    logPath,
    status: '0',
    pos: '0',
    neg: '4294967296',
  });
  assert.equal(
    calculateCurrentTurns(-4_294_967_295, base, new Date(base.getTime() - 1000), 1, 95_040, 5),
    -4_294_967_296,
  );

  // Op 3: defaults (rate=1, cap=64800, carry=0)
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op3-defaults', {
    logPath,
    status: '0',
    pos: '100',
    neg: '0',
  });
  assert.equal(calculateCurrentTurns(100, base, base), 100);

  // Op 4: defaults + null status 1
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op4-null', {
    logPath,
    status: '1',
    pos: '0',
    neg: '0',
  });
  assert.equal(calculateTimeToCapMs(64_800), null);

  // Op 4: negative currentTurns, custom rate 1.1 + cap 4294967295, large > u32 ms reply
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op4-large', {
    logPath,
    status: '0',
    pos: '7809031446000',
    neg: '0',
  });
  assert.equal(calculateTimeToCapMs(-4_294_967_295, 1.1, 4_294_967_295, 17), 7_809_031_446_000);

  // Op 5: positive spend succeeding (status 0)
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op5-ok', {
    logPath,
    status: '0',
    pos: '70',
    neg: '0',
  });
  assert.equal(spendTurns(100, 30), 70);

  // Op 5: insufficient funds (status 1 -> null)
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op5-null', {
    logPath,
    status: '1',
    pos: '0',
    neg: '0',
  });
  assert.equal(spendTurns(-5, 4_294_967_295), null);

  // Op 5: nonpositive integer costs (0 and -5) -> wire cost 0 -> status 2 -> original Error
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op5-nonpos', {
    logPath,
    status: '2',
    pos: '0',
    neg: '0',
  });
  assert.throws(() => spendTurns(100, 0), { name: 'Error', message: 'Turn amount must be positive' });
  assert.throws(() => spendTurns(100, -5), { name: 'Error', message: 'Turn amount must be positive' });

  // Op 6: binary64 bit patterns (+1 -> true, 0 -> false)
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op6-true', {
    logPath,
    status: '0',
    pos: '1',
    neg: '0',
  });
  assert.equal(isValidTurnAmount(-0, -10.5, Number.MAX_VALUE), true);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'op6-false', {
    logPath,
    status: '0',
    pos: '0',
    neg: '0',
  });
  assert.equal(isValidTurnAmount(10.5, 10, 100), false);

  const logs = readLog(logPath);
  assert.equal(logs.length, 13);

  // Verify strict child isolation (no credentials / env vars, no CLI args) and monotonic sequence.
  let prevSeq = 0;
  for (const entry of logs) {
    assert.deepEqual(entry.envKeys, []);
    assert.equal(entry.argvLen, 2);
    assert.ok(entry.input.endsWith('\n'));
    const words = entry.input.slice(0, -1).split('\t');
    assert.equal(words.length, 9);
    const seq = Number(words[0]);
    assert.ok(seq > prevSeq);
    prevSeq = seq;
  }

  // Strip sequence word and verify exact wire operands for every call.
  const payloads = logs.map((e) => e.input.slice(0, -1).split('\t').slice(1));
  assert.deepEqual(payloads, [
    ['1', '1', '1', '1', '99', '0', '0', '0'],
    ['1', '0', '31536000999', '0', '0', '0', '0', '0'],
    ['2', '1', '31536000999', '1', '0', '0', '0', '0'],
    ['3', '0', '4294967295', '1', '1000', '0', '95040', '5'],
    ['3', '100', '0', '0', '0', '0', '64800', '0'],
    ['4', '64800', '0', '0', '64800', '0', '0', '0'],
    ['4', '0', '4294967295', '1', '4294967295', '17', '0', '0'],
    ['5', '100', '0', '30', '0', '0', '0', '0'],
    ['5', '0', '5', '4294967295', '0', '0', '0', '0'],
    ['5', '100', '0', '0', '0', '0', '0', '0'],
    ['5', '100', '0', '0', '0', '0', '0', '0'],
    ['6', f64BitsString(-0), f64BitsString(-10.5), f64BitsString(Number.MAX_VALUE), '0', '0', '0', '0'],
    ['6', f64BitsString(10.5), f64BitsString(10), f64BitsString(100), '0', '0', '0', '0'],
  ]);

  const endCounts = nativeCounts();
  assert.deepEqual(
    endCounts.map((c, i) => c - startCounts[i]),
    [2, 1, 2, 2, 4, 2],
  );
});

test('malformed framing, sequence mismatch, invalid status/range, exit, signal, flood, and timeout fail closed', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const originalWorker = process.env.RATTLE_TURN_WORKER;
  t.after(() => {
    if (originalWorker === undefined) delete process.env.RATTLE_TURN_WORKER;
    else process.env.RATTLE_TURN_WORKER = originalWorker;
  });

  const base = new Date('2025-01-01T00:00:00.000Z');
  const before = nativeCounts();

  const rawFaults = [
    ['empty', ''],
    ['missing-lf', '{SEQ}\t0\t1\t0'],
    ['crlf', '{SEQ}\t0\t1\t0\r\n'],
    ['spaces', '{SEQ} 0 1 0\n'],
    ['extra-line', '{SEQ}\t0\t1\t0\n{SEQ}\t0\t1\t0\n'],
    ['too-few-words', '{SEQ}\t0\t1\n'],
    ['too-many-words', '{SEQ}\t0\t1\t0\t0\n'],
    ['leading-zero-seq', '0{SEQ}\t0\t1\t0\n'],
    ['leading-zero-status', '{SEQ}\t00\t1\t0\n'],
    ['leading-zero-pos', '{SEQ}\t0\t01\t0\n'],
    ['negative-sign', '{SEQ}\t0\t-1\t0\n'],
    ['non-digit', '{SEQ}\t0\t1a\t0\n'],
    ['invalid-status-3', '{SEQ}\t3\t0\t0\n'],
    ['both-magnitudes-nonzero', '{SEQ}\t0\t1\t1\n'],
    ['unsafe-int-magnitude', '{SEQ}\t0\t9007199254740992\t0\n'],
    ['nonzero-mag-on-status-1', '{SEQ}\t1\t1\t0\n'],
    ['nonzero-mag-on-status-2', '{SEQ}\t2\t0\t1\n'],
  ];

  for (const [name, rawOutput] of rawFaults) {
    process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, `raw-${name}`, {
      mode: 'raw',
      rawOutput,
    });
    assert.throws(() => calculateAccruedTurns(base, base), Error, `expected failure for ${name}`);
  }

  for (const [label, fn, value] of [
    ['over-cap', () => calculateCurrentTurns(0, base, base), '64801'],
    ['oversized-accrual', () => calculateAccruedTurns(base, base), '34689603'],
    ['zero-wait', () => calculateTimeToCapMs(10), '0'],
    ['partial-tick', () => calculateTimeToCapMs(10), '1500'],
    ['growing-spend', () => spendTurns(5, 1), '6'],
    ['wrong-debit', () => spendTurns(5, 1), '3'],
  ]) {
    process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, label, { pos: value });
    assert.throws(fn, /magnitude|remaining balance/);
  }

  // Sequence mismatch
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'wrong-seq', {
    sequenceOffset: 1,
    status: '0',
    pos: '0',
    neg: '0',
  });
  assert.throws(() => calculateAccruedTurns(base, base), /sequence mismatch/i);

  // Per-op status and range violations
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'progress-100', { status: '0', pos: '100', neg: '0' });
  assert.throws(() => calculateTurnProgress(base, base), /progress/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'progress-neg', { status: '0', pos: '0', neg: '1' });
  assert.throws(() => calculateTurnProgress(base, base), /progress/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'wait-neg', { status: '0', pos: '0', neg: '1000' });
  assert.throws(() => calculateTimeToCapMs(0), /timeToCapMs/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'wait-status-2', { status: '2', pos: '0', neg: '0' });
  assert.throws(() => calculateTimeToCapMs(0), /status/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'spend-pos-status-2', { status: '2', pos: '0', neg: '0' });
  assert.throws(() => spendTurns(100, 10), /status/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'spend-nonpos-status-0', { status: '0', pos: '100', neg: '0' });
  assert.throws(() => spendTurns(100, 0), /Expected worker status 2/);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'spend-nonpos-status-1', { status: '1', pos: '0', neg: '0' });
  assert.throws(() => spendTurns(100, -1), /Expected worker status 2/);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'spend-neg-rem', { status: '0', pos: '0', neg: '1' });
  assert.throws(() => spendTurns(100, 10), /balance/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'spend-u32-overflow', { status: '0', pos: '4294967296', neg: '0' });
  assert.throws(() => spendTurns(100, 10), /balance/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'bool-2', { status: '0', pos: '2', neg: '0' });
  assert.throws(() => isValidTurnAmount(50, 10, 100), /non-boolean/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'bool-neg', { status: '0', pos: '0', neg: '1' });
  assert.throws(() => isValidTurnAmount(50, 10, 100), /non-boolean/i);

  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'bool-status-1', { status: '1', pos: '0', neg: '0' });
  assert.throws(() => isValidTurnAmount(50, 10, 100), /status/i);

  // Non-zero exit even with valid stdout
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'nonzero-exit', {
    status: '0',
    pos: '0',
    neg: '0',
    exitCode: 7,
  });
  assert.throws(() => calculateAccruedTurns(base, base), /exited with status 7/);

  // Terminated by signal
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'signal-kill', { mode: 'signal' });
  assert.throws(() => calculateAccruedTurns(base, base), /signal|failed/i);

  // Oversized stdout flood
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'stdout-flood', { mode: 'flood' });
  assert.throws(() => calculateAccruedTurns(base, base), /ENOBUFS|maxBuffer|length|failed/i);

  // Timeout kills unresponsive worker
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'timeout', { mode: 'timeout' });
  assert.throws(() => calculateAccruedTurns(base, base), /ETIMEDOUT|timed out|failed|signal/i);

  for (const [name, fn, status] of [
    ['early-null', () => calculateTimeToCapMs(5), '1'],
    ['late-tick', () => calculateTimeToCapMs(64800), '0'],
    ['false-refusal', () => spendTurns(5, 5), '1'],
    ['false-success', () => spendTurns(0, 5), '0'],
  ]) {
    process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, name, { status });
    assert.throws(fn, /status/i);
  }
  assert.deepEqual(nativeCounts(), before);
});

test('invalid operation result retires the persistent channel', POSIX_ONLY, t => {
  const dir = makeTempDir(t);
  const original = process.env.RATTLE_TURN_WORKER;
  const mode = process.env.RATTLE_TURN_MODE;
  t.after(() => {
    closeTurnWorker();
    if (original === undefined) delete process.env.RATTLE_TURN_WORKER;
    else process.env.RATTLE_TURN_WORKER = original;
    if (mode === undefined) delete process.env.RATTLE_TURN_MODE;
    else process.env.RATTLE_TURN_MODE = mode;
  });
  const before = nativeCounts();
  process.env.RATTLE_TURN_MODE = 'persistent';
  process.env.RATTLE_TURN_WORKER = writeWorkerScript(dir, 'bad-progress', `
    require('node:readline').createInterface({input:process.stdin}).on('line', row => {
      console.log([row.split('\\t')[0], 0, 100, 0].join('\\t'));
    });
  `);
  const now = new Date(0);
  assert.throws(() => calculateTurnProgress(now, now), /progress/);
  assert.deepEqual(nativeCounts(), before);
  // An open channel would prohibit changing the executable or mode.
  process.env.RATTLE_TURN_MODE = 'oneshot';
  process.env.RATTLE_TURN_WORKER = makeScriptedWorker(dir, 'new-session', {pos:'0'});
  assert.equal(calculateTurnProgress(now, now), 0);
  assert.deepEqual(nativeCounts(), before.map((n,i) => n + Number(i === 1)));
});
