// Standalone node:test suite for turnbridge/channel.mjs.
// Covers real Rattle worker execution (when RATTLE_TURN_WORKER is set) and
// transport-only fixture tests (echoes and fault injection; no turn arithmetic).
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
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
import { fileURLToPath } from 'node:url';
import { Worker } from 'node:worker_threads';
import { openChannel } from './channel.mjs';

const POSIX_ONLY = process.platform === 'win32'
  ? { skip: 'POSIX executable shebang and signals required' }
  : {};

const REAL_WORKER = process.env.RATTLE_TURN_WORKER;
const REAL_WORKER_OPTS = process.platform === 'win32'
  ? { skip: 'POSIX native worker required' }
  : (!REAL_WORKER ? { skip: 'RATTLE_TURN_WORKER not set' } : {});

const CHANNEL_MODULE_URL = new URL('./channel.mjs', import.meta.url).href;

function makeTempDir(t) {
  const dir = mkdtempSync(join(tmpdir(), 'turnbridge-channel-test-'));
  if (process.platform !== 'win32') {
    chmodSync(dir, 0o700);
  }
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return dir;
}

// Write an executable Node fixture script (zero CLI args, empty env, matching
// real worker invocation). Transport echo/faults only; never Rattle arithmetic.
function writeFixture(dir, name, body) {
  const scriptPath = join(dir, name);
  const source = `#!${process.execPath}\n${body}\n`;
  writeFileSync(scriptPath, source, { encoding: 'utf8', mode: 0o700 });
  if (process.platform !== 'win32') {
    chmodSync(scriptPath, 0o700);
  }
  return scriptPath;
}

function isPidAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch (err) {
    return err && err.code === 'EPERM';
  }
}

function waitForPidExit(pid, maxMs = 1000) {
  const start = Date.now();
  while (Date.now() - start < maxMs) {
    if (!isPidAlive(pid)) return true;
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
  }
  return !isPidAlive(pid);
}

function sleepSync(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function f64BitsString(value) {
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0, value, false);
  return view.getBigUint64(0, false).toString(10);
}

// ============================================================================
// Argument and Startup Validation
// ============================================================================

test('openChannel validates executable path and timeoutMs synchronously', () => {
  for (const badPath of [undefined, null, 123, '', 'worker', './worker', '../worker', '/tmp/a\0b']) {
    assert.throws(() => openChannel(/** @type {any} */ (badPath)), TypeError);
  }
  const absPlaceholder = fileURLToPath(import.meta.url);
  for (const badTimeout of [0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY, 2_147_483_648, '100', null]) {
    assert.throws(() => openChannel(absPlaceholder, /** @type {any} */ (badTimeout)), RangeError);
  }
});

test('openChannel fails cleanly on missing file, directory, and non-executable file', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const missing = join(dir, 'does-not-exist');
  const nonExec = join(dir, 'not-executable');
  writeFileSync(nonExec, 'not executable\n', { mode: 0o600 });

  assert.throws(() => openChannel(missing, 1000), /ENOENT|spawn|start/i);
  assert.throws(() => openChannel(dir, 1000), /EACCES|EISDIR|spawn|start/i);
  assert.throws(() => openChannel(nonExec, 1000), /EACCES|spawn|start/i);
});

test('openChannel handles startup timeout before any request cleanly', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const echo = writeFixture(dir, 'echo-startup', `
const readline = require('node:readline');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  process.stdout.write(seq + '\\t' + process.pid + '\\n');
});
`);
  // 1ms is far shorter than worker_thread + child spawn startup.
  assert.throws(() => openChannel(echo, 1), /timed out/i);
});

// ============================================================================
// Persistent Same-Worker Reuse, Isolation, and Input Validation
// ============================================================================

test('one persistent worker serves multiple calls with clean env isolation and strict input checks', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const exitLog = join(dir, 'exit.txt');
  const originalCanary = process.env.TURNBRIDGE_CHANNEL_CANARY;
  process.env.TURNBRIDGE_CHANNEL_CANARY = 'do-not-inherit';
  t.after(() => {
    if (originalCanary === undefined) delete process.env.TURNBRIDGE_CHANNEL_CANARY;
    else process.env.TURNBRIDGE_CHANNEL_CANARY = originalCanary;
  });

  const echo = writeFixture(dir, 'persistent-echo', `
const fs = require('node:fs');
const readline = require('node:readline');
let count = 0;
const envKeys = Object.keys(process.env);
const argvLen = process.argv.length;
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  count += 1;
  const seq = line.split('\\t')[0];
  process.stdout.write(seq + '\\t' + process.pid + '\\t' + count + '\\t' + envKeys.length + '\\t' + argvLen + '\\n');
});
rl.on('close', () => {
  fs.writeFileSync(${JSON.stringify(exitLog)}, 'eof:' + count, 'utf8');
  process.exit(0);
});
`);

  const ch = openChannel(echo, 2000);
  t.after(() => ch.close());

  // Invalid request lines throw without poisoning the healthy channel.
  for (const bad of [
    null,
    123,
    '',
    '1\tping',             // missing LF
    '1\tping\n2\tpong\n',  // embedded LF
    '1\tpi\0ng\n',         // NUL byte
    '123\n',               // no tab
    '\tping\n',            // empty sequence
    '0\tping\n',           // zero sequence
    '01\tping\n',          // leading zero
    '4294967296\tping\n',  // > u32
    'abc\tping\n',         // non-digit
    '1\t' + 'x'.repeat(520) + '\n', // > 512 bytes
  ]) {
    assert.throws(() => ch.request(/** @type {any} */ (bad)), /TypeError|RangeError|Request line/);
  }

  const pids = new Set();
  const firstBuf = ch.request('1\talpha\n');
  assert.ok(Buffer.isBuffer(firstBuf));
  assert.equal(firstBuf[firstBuf.length - 1], 0x0a);
  const firstParts = firstBuf.toString('utf8').slice(0, -1).split('\t');
  assert.equal(firstParts[0], '1');
  assert.equal(firstParts[2], '1');
  assert.equal(firstParts[3], '0'); // empty env
  assert.equal(firstParts[4], '2'); // no CLI args
  pids.add(Number(firstParts[1]));

  // Mutating returned Buffer must not affect subsequent calls.
  firstBuf.fill(0x58);

  // Uint8Array input also works and hits the same persistent process.
  const secondBuf = ch.request(Buffer.from('4294967295\tbeta\n', 'utf8'));
  const secondParts = secondBuf.toString('utf8').slice(0, -1).split('\t');
  assert.equal(secondParts[0], '4294967295');
  assert.equal(secondParts[2], '2');
  pids.add(Number(secondParts[1]));

  for (let seq = 3; seq <= 15; seq++) {
    const reply = ch.request(`${seq}\tcall\n`).toString('utf8');
    const parts = reply.slice(0, -1).split('\t');
    assert.equal(parts[0], String(seq));
    assert.equal(parts[2], String(seq));
    pids.add(Number(parts[1]));
  }

  // Strictly one persistent child PID served every call.
  assert.equal(pids.size, 1);
  const [workerPid] = pids;

  // Normal idle close ends child via stdin EOF and is idempotent.
  ch.close();
  ch.close();
  assert.equal(readFileSync(exitLog, 'utf8'), 'eof:15');
  assert.ok(waitForPidExit(workerPid), 'worker process should exit cleanly on close');
  assert.throws(() => ch.request('16\tafter-close\n'), /closed/i);
});

// ============================================================================
// Framing: Partial, Boundary, Oversize, Coalesced, Duplicate, Unsolicited, Seq
// ============================================================================

test('partial fragmented replies and exact 128-byte boundary succeed', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const fixture = writeFixture(dir, 'fragment-and-boundary', `
const readline = require('node:readline');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const [seq, mode] = line.split('\\t');
  if (mode === 'drip') {
    const payload = seq + '\\tok\\tfragmented\\n';
    let i = 0;
    const timer = setInterval(() => {
      process.stdout.write(payload[i]);
      i += 1;
      if (i === payload.length) clearInterval(timer);
    }, 3);
  } else if (mode === 'exact128') {
    const prefix = seq + '\\t';
    const body = 'a'.repeat(128 - prefix.length - 1);
    const frame = prefix + body + '\\n';
    process.stdout.write(frame.slice(0, 64));
    setTimeout(() => process.stdout.write(frame.slice(64)), 5);
  }
});
`);

  const ch = openChannel(fixture, 2000);
  t.after(() => ch.close());

  const r1 = ch.request('7\tdrip\n');
  assert.equal(r1.toString('utf8'), '7\tok\tfragmented\n');

  const r2 = ch.request('8\texact128\n');
  assert.equal(r2.length, 128);
  assert.equal(r2[127], 0x0a);
  assert.ok(r2.toString('utf8').startsWith('8\t'));
});

test('wrong sequence, malformed sequence, oversize, coalesced, truncated, and EOF fail terminally', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);

  const cases = [
    ['wrong-seq', `process.stdout.write((Number(seq) + 1) + '\\tok\\n');`, /sequence mismatch/i],
    ['stale-seq', `process.stdout.write('1\\tok\\n');`, /sequence mismatch/i],
    ['zero-seq', `process.stdout.write('0\\tok\\n');`, /malformed/i],
    ['leading-zero-seq', `process.stdout.write('0' + seq + '\\tok\\n');`, /malformed/i],
    ['overflow-seq', `process.stdout.write('4294967296\\tok\\n');`, /malformed/i],
    ['alpha-seq', `process.stdout.write('abc\\tok\\n');`, /malformed/i],
    ['no-tab', `process.stdout.write(seq + '\\n');`, /malformed/i],
    ['empty-line', `process.stdout.write('\\n');`, /malformed/i],
    ['oversize-129', `process.stdout.write(seq + '\\t' + 'x'.repeat(128 - seq.length - 1) + '\\n');`, /exceeded 128/i],
    ['oversize-no-lf-128', `process.stdout.write(seq + '\\t' + 'x'.repeat(128 - seq.length - 1));`, /exceeded 128/i],
    ['flood', `process.stdout.write(seq + '\\t' + '9'.repeat(65536) + '\\n');`, /exceeded 128/i],
    ['coalesced-double', `process.stdout.write(seq + '\\ta\\n' + seq + '\\tb\\n');`, /trailing/i],
    ['coalesced-extra-byte', `process.stdout.write(seq + '\\ta\\nX');`, /trailing/i],
    ['truncated-missing-lf', `process.stdout.write(seq + '\\tpartial'); process.exit(0);`, /truncated|missing LF|exited/i],
    ['unexpected-eof', `process.exit(0);`, /EOF|exited/i],
    ['stdout-end-without-exit', `process.stdout.end(); setTimeout(() => {}, 60_000);`, /EOF/i],
    ['nonzero-exit-no-data', `process.exit(7);`, /status 7/i],
    ['signal-kill-no-data', `process.kill(process.pid, 'SIGKILL');`, /SIGKILL/i],
    ['crash-after-partial', `process.stdout.write(seq + '\\tpart'); process.kill(process.pid, 'SIGKILL');`, /SIGKILL/i],
  ];

  for (const [name, handlerBody, expectedErr] of cases) {
    const script = writeFixture(dir, `fault-${name}`, `
const readline = require('node:readline');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  ${handlerBody}
});
`);
    const ch = openChannel(script, 1500);
    assert.throws(() => ch.request('5\tcheck\n'), expectedErr, `case ${name}`);
    // Channel must be terminally failed and reject subsequent calls.
    assert.throws(() => ch.request('6\tafter\n'), Error, `post-fault reuse ${name}`);
    ch.close();
    ch.close();
  }
});

test('delayed duplicate reply and startup unsolicited output poison channel against contamination', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const dupPidFile = join(dir, 'dup-pid.txt');
  const noisePidFile = join(dir, 'noise-pid.txt');

  // Delayed second line arrives while idle after first reply completes.
  const dupScript = writeFixture(dir, 'delayed-dup', `
const fs = require('node:fs');
const readline = require('node:readline');
fs.writeFileSync(${JSON.stringify(dupPidFile)}, String(process.pid), 'utf8');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  process.stdout.write(seq + '\\tfirst\\n');
  setTimeout(() => {
    try { process.stdout.write(seq + '\\tsecond\\n'); } catch {}
  }, 15);
});
`);

  const chDup = openChannel(dupScript, 1500);
  t.after(() => chDup.close());
  assert.equal(chDup.request('1\treq\n').toString('utf8'), '1\tfirst\n');
  const dupPid = Number(readFileSync(dupPidFile, 'utf8'));
  // Worker kills the child as soon as the unsolicited second line arrives.
  assert.ok(waitForPidExit(dupPid, 1000), 'child emitting delayed duplicate must be killed');
  assert.throws(() => chDup.request('2\treq\n'), /unsolicited|trailing|healthy|closed/i);
  chDup.close();

  // Unsolicited output emitted on startup before any request.
  const noisyScript = writeFixture(dir, 'startup-noise', `
const fs = require('node:fs');
fs.writeFileSync(${JSON.stringify(noisePidFile)}, String(process.pid), 'utf8');
process.stdout.write('unsolicited-banner\\n');
setInterval(() => {}, 1000);
`);
  let chNoisy = null;
  try {
    chNoisy = openChannel(noisyScript, 1500);
  } catch (err) {
    assert.match(err.message, /unsolicited|trailing/i);
  }
  if (chNoisy) {
    t.after(() => chNoisy.close());
    for (let i = 0; i < 100; i++) {
      try {
        if (readFileSync(noisePidFile, 'utf8').length > 0) break;
      } catch {}
      sleepSync(10);
    }
    const noisePid = Number(readFileSync(noisePidFile, 'utf8'));
    assert.ok(waitForPidExit(noisePid, 1000), 'child emitting startup banner must be killed');
    assert.throws(() => chNoisy.request('1\treq\n'), /unsolicited|trailing/i);
    chNoisy.close();
  }
});

test('complete final reply survives clean exit 0, then channel rejects reuse', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const pidFile = join(dir, 'final-pid.txt');
  const finalScript = writeFixture(dir, 'final-exit-0', `
const fs = require('node:fs');
const readline = require('node:readline');
fs.writeFileSync(${JSON.stringify(pidFile)}, String(process.pid), 'utf8');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  process.stdout.write(seq + '\\tfinal\\n', () => process.exit(0));
});
`);

  const ch = openChannel(finalScript, 1500);
  t.after(() => ch.close());
  assert.equal(ch.request('10\tonce\n').toString('utf8'), '10\tfinal\n');
  const pid = Number(readFileSync(pidFile, 'utf8'));
  assert.ok(waitForPidExit(pid));
  sleepSync(20);
  assert.throws(() => ch.request('11\treuse\n'), /exited|EOF|closed|healthy/i);
  ch.close();
});

test('repeated clean final reply survives exit 0 even when host wakes late, while truncated exit 0 fails', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const realWait = Atomics.wait;
  const pauseBuf = new Int32Array(new SharedArrayBuffer(4));

  // Delay the host immediately after Atomics.wait returns so the child's clean
  // exit(0), stdout close, and worker finalization all complete BEFORE the
  // caller observes the response.
  function withDelayedHostWake(delayMs, fn) {
    let delayedOnce = false;
    Atomics.wait = function delayedWait(typedArray, index, value, timeout) {
      const res = realWait.call(Atomics, typedArray, index, value, timeout);
      if (!delayedOnce) {
        delayedOnce = true;
        realWait.call(Atomics, pauseBuf, 0, 0, delayMs);
      }
      return res;
    };
    try {
      return fn();
    } finally {
      Atomics.wait = realWait;
    }
  }

  const finalDelayedScript = writeFixture(dir, 'final-exit-0-delayed', `
const fs = require('node:fs');
const readline = require('node:readline');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const [seq, mode, pidPath] = line.split('\\t');
  fs.writeFileSync(pidPath, String(process.pid), 'utf8');
  const finish = () => {
    fs.writeSync(1, seq + '\\tfinal\\t' + mode + '\\n');
    process.exit(0);
  };
  if (mode === 'async') {
    setTimeout(finish, 5);
  } else {
    finish();
  }
});
`);

  for (let i = 1; i <= 10; i++) {
    const mode = i % 2 === 0 ? 'async' : 'immediate';
    const pidFile = join(dir, `late-wake-pid-${i}.txt`);
    const ch = openChannel(finalDelayedScript, 2000);
    t.after(() => ch.close());

    const reply = withDelayedHostWake(50, () => ch.request(`${i}\t${mode}\t${pidFile}\n`));
    assert.equal(reply.toString('utf8'), `${i}\tfinal\t${mode}\n`, `iteration ${i} (${mode})`);

    const pid = Number(readFileSync(pidFile, 'utf8'));
    assert.ok(waitForPidExit(pid), `iteration ${i} child should be reaped`);
    assert.throws(
      () => ch.request(`${i + 100}\treuse\t${pidFile}\n`),
      /exited with status 0|EOF|closed/i,
      `iteration ${i} must reject reuse after exit 0`,
    );
    ch.close();
    ch.close();
  }

  // A truncated final reply followed by exit 0 with delayed host wake must still fail.
  const truncatedScript = writeFixture(dir, 'final-truncated-exit-0', `
const fs = require('node:fs');
const readline = require('node:readline');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  setTimeout(() => {
    fs.writeSync(1, seq + '\\tpartial-no-lf');
    process.exit(0);
  }, 5);
});
`);
  const chTrunc = openChannel(truncatedScript, 2000);
  t.after(() => chTrunc.close());
  assert.throws(
    () => withDelayedHostWake(50, () => chTrunc.request('77\ttrunc\n')),
    /truncated|missing LF|exited/i,
  );
  assert.throws(() => chTrunc.request('78\tafter-trunc\n'), Error);
  chTrunc.close();
});

test('crash before first request fails cleanly', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const pidFile = join(dir, 'crash-pid.txt');
  const crashScript = writeFixture(dir, 'crash-immediate', `
const fs = require('node:fs');
fs.writeFileSync(${JSON.stringify(pidFile)}, String(process.pid), 'utf8');
process.exit(9);
`);

  let ch = null;
  try {
    ch = openChannel(crashScript, 1500);
  } catch (err) {
    assert.match(err.message, /status 9|exited/i);
  }
  if (ch) {
    t.after(() => ch.close());
    for (let i = 0; i < 100; i++) {
      try {
        if (readFileSync(pidFile, 'utf8').length > 0) break;
      } catch {}
      sleepSync(10);
    }
    const pid = Number(readFileSync(pidFile, 'utf8'));
    assert.ok(waitForPidExit(pid));
    sleepSync(20);
    assert.throws(() => ch.request('1\tafter-crash\n'), /status 9|exited|EOF/i);
    ch.close();
  }
});

// ============================================================================
// Timeouts, Late Replies, and Bounded Shutdown of Hung Children
// ============================================================================

test('timeout before data, timeout after partial data, and late reply are terminal and kill child', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);

  for (const mode of ['silent', 'partial', 'late-reply']) {
    const pidFile = join(dir, `pid-${mode}.txt`);
    const script = writeFixture(dir, `timeout-${mode}`, `
const fs = require('node:fs');
const readline = require('node:readline');
fs.writeFileSync(${JSON.stringify(pidFile)}, String(process.pid), 'utf8');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  if (${JSON.stringify(mode)} === 'partial') {
    process.stdout.write(seq + '\\tpartial-no-lf');
  } else if (${JSON.stringify(mode)} === 'late-reply') {
    setTimeout(() => {
      try { process.stdout.write(seq + '\\tlate\\n'); } catch {}
    }, 350);
  }
  setTimeout(() => {}, 60_000);
});
`);

    const ch = openChannel(script, 150);
    t.after(() => ch.close());

    assert.throws(() => ch.request('1\tslow\n'), /timed out/i, `timeout mode=${mode}`);
    // Even after waiting past late-reply window, channel stays terminally failed.
    if (mode === 'late-reply') sleepSync(250);
    assert.throws(() => ch.request('2\tafter-timeout\n'), /timed out/i, `post-timeout mode=${mode}`);
    ch.close();

    const pid = Number(readFileSync(pidFile, 'utf8'));
    assert.ok(waitForPidExit(pid), `timed-out child (${mode}) should be killed`);
  }
});

test('close bounds shutdown and kills a hung child that ignores stdin EOF and SIGTERM', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const pidFile = join(dir, 'hung-pid.txt');
  const hungScript = writeFixture(dir, 'ignore-eof-and-term', `
const fs = require('node:fs');
process.on('SIGTERM', () => {});
fs.writeFileSync(${JSON.stringify(pidFile)}, String(process.pid), 'utf8');
process.stdin.resume();
setInterval(() => {}, 1000);
`);

  const ch = openChannel(hungScript, 1500);
  // Wait briefly until child has written its PID.
  for (let i = 0; i < 40; i++) {
    try {
      if (readFileSync(pidFile, 'utf8').length > 0) break;
    } catch {}
    sleepSync(10);
  }
  const pid = Number(readFileSync(pidFile, 'utf8'));
  assert.ok(isPidAlive(pid));

  const t0 = Date.now();
  ch.close();
  const elapsed = Date.now() - t0;
  assert.ok(elapsed < 1500, `bounded close took too long: ${elapsed}ms`);
  assert.ok(waitForPidExit(pid), 'hung child must be SIGKILLed on close');
});

// ============================================================================
// Worker-Thread / Vitest Safety and Clean Parent Process Exit
// ============================================================================

test('safe to import and use inside another worker_thread (Vitest-like environment)', POSIX_ONLY, async (t) => {
  const dir = makeTempDir(t);
  const echo = writeFixture(dir, 'nested-echo', `
const readline = require('node:readline');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  process.stdout.write(seq + '\\tnested\\t' + process.pid + '\\n');
});
`);

  const workerCode = `
    import { parentPort, workerData } from 'node:worker_threads';
    import { openChannel } from ${JSON.stringify(CHANNEL_MODULE_URL)};
    const ch = openChannel(workerData.executable, 2000);
    const a = ch.request('1\\tfirst\\n').toString('utf8');
    const b = ch.request('2\\tsecond\\n').toString('utf8');
    ch.close();
    parentPort.postMessage({ a, b });
  `;

  const result = await new Promise((resolve, reject) => {
    const w = new Worker(workerCode, {
      eval: true,
      workerData: { executable: echo },
    });
    w.once('message', resolve);
    w.once('error', reject);
    w.once('exit', (code) => {
      if (code !== 0) reject(new Error(`nested worker exited with ${code}`));
    });
  });

  const pidA = result.a.trim().split('\t')[2];
  const pidB = result.b.trim().split('\t')[2];
  assert.equal(result.a, `1\tnested\t${pidA}\n`);
  assert.equal(result.b, `2\tnested\t${pidB}\n`);
  assert.equal(pidA, pidB);
});

test('fresh parent process exits cleanly without close() and on early process.exit(0) without orphans', POSIX_ONLY, (t) => {
  const dir = makeTempDir(t);
  const pidFileNatural = join(dir, 'natural-pid.txt');
  const pidFileEarly = join(dir, 'early-pid.txt');

  // 1. Import-only: no implicit activity.
  const importOnly = spawnSync(process.execPath, [
    '--input-type=module',
    '-e',
    `import { openChannel } from ${JSON.stringify(CHANNEL_MODULE_URL)}; if (typeof openChannel !== 'function') process.exit(2);`,
  ], { timeout: 5000, encoding: 'utf8' });
  assert.equal(importOnly.status, 0, importOnly.stderr);

  // 2. Natural exit without calling close(): no lingering referenced handles, child reaped.
  const echoNatural = writeFixture(dir, 'natural-exit-echo', `
const fs = require('node:fs');
const readline = require('node:readline');
fs.writeFileSync(${JSON.stringify(pidFileNatural)}, String(process.pid), 'utf8');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  process.stdout.write(seq + '\\tok\\n');
});
`);
  const naturalRun = spawnSync(process.execPath, [
    '--input-type=module',
    '-e',
    `
      import { openChannel } from ${JSON.stringify(CHANNEL_MODULE_URL)};
      const ch = openChannel(${JSON.stringify(echoNatural)}, 2000);
      for (let i = 1; i <= 5; i++) {
        const res = ch.request(i + '\\tping\\n').toString('utf8');
        if (res !== i + '\\tok\\n') process.exit(3);
      }
      // Deliberately omit ch.close(): parent must still exit cleanly.
    `,
  ], { timeout: 5000, encoding: 'utf8' });
  assert.equal(naturalRun.status, 0, naturalRun.stderr);
  assert.equal(naturalRun.signal, null);
  const naturalPid = Number(readFileSync(pidFileNatural, 'utf8'));
  assert.ok(waitForPidExit(naturalPid), 'child should exit on natural parent exit');

  // 3. Fresh-process early process.exit(0) with a child ignoring stdin: no orphan left behind.
  const stubbornChild = writeFixture(dir, 'early-exit-stubborn', `
const fs = require('node:fs');
const readline = require('node:readline');
fs.writeFileSync(${JSON.stringify(pidFileEarly)}, String(process.pid), 'utf8');
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', (line) => {
  const seq = line.split('\\t')[0];
  process.stdout.write(seq + '\\tok\\n');
});
setInterval(() => {}, 1000);
`);
  const earlyRun = spawnSync(process.execPath, [
    '--input-type=module',
    '-e',
    `
      import { openChannel } from ${JSON.stringify(CHANNEL_MODULE_URL)};
      const ch = openChannel(${JSON.stringify(stubbornChild)}, 2000);
      const res = ch.request('1\\tping\\n').toString('utf8');
      if (res !== '1\\tok\\n') process.exit(4);
      process.exit(0);
    `,
  ], { timeout: 5000, encoding: 'utf8' });
  assert.equal(earlyRun.status, 0, earlyRun.stderr);
  assert.equal(earlyRun.signal, null);
  const earlyPid = Number(readFileSync(pidFileEarly, 'utf8'));
  assert.ok(waitForPidExit(earlyPid), 'stubborn child must not become an orphan on early process.exit(0)');
});

// ============================================================================
// Authoritative Real Rattle Worker Tests (when RATTLE_TURN_WORKER is set)
// ============================================================================

test('real Rattle worker serves repeated calls across all six opcodes on one persistent channel', REAL_WORKER_OPTS, () => {
  const ch = openChannel(REAL_WORKER, 3000);
  try {
    // Op 1: accrued turns (backward=0, elapsed=60_000ms, rate=0 (1/s), carry=0) -> +60
    assert.equal(ch.request('1\t1\t0\t60000\t0\t0\t0\t0\t0\n').toString('utf8'), '1\t0\t60\t0\n');

    // Op 1: backward 1ms at rate 1.1 with carry 99 -> -1
    assert.equal(ch.request('2\t1\t1\t1\t1\t99\t0\t0\t0\n').toString('utf8'), '2\t0\t0\t1\n');

    // Op 2: turn progress (forward 1s, rate 1.1, carry 0) -> 10
    assert.equal(ch.request('3\t2\t0\t1000\t1\t0\t0\t0\t0\n').toString('utf8'), '3\t0\t10\t0\n');

    // Op 3: current turns (stored=100, forward 5000ms, rate=1, cap=64800, carry=0) -> 105
    assert.equal(ch.request('4\t3\t100\t0\t0\t5000\t0\t64800\t0\n').toString('utf8'), '4\t0\t105\t0\n');

    // Op 4: time to cap when already at cap -> status 1 (null)
    assert.equal(ch.request('5\t4\t64800\t0\t0\t64800\t0\t0\t0\n').toString('utf8'), '5\t1\t0\t0\n');

    // Op 4: time to cap when 10 short at rate 1 -> 10000ms
    assert.equal(ch.request('6\t4\t64790\t0\t0\t64800\t0\t0\t0\n').toString('utf8'), '6\t0\t10000\t0\n');

    // Op 5: spend 30 from 100 -> 70; insufficient -> status 1; nonpositive cost 0 -> status 2
    assert.equal(ch.request('7\t5\t100\t0\t30\t0\t0\t0\t0\n').toString('utf8'), '7\t0\t70\t0\n');
    assert.equal(ch.request('8\t5\t10\t0\t30\t0\t0\t0\t0\n').toString('utf8'), '8\t1\t0\t0\n');
    assert.equal(ch.request('9\t5\t100\t0\t0\t0\t0\t0\t0\n').toString('utf8'), '9\t2\t0\t0\n');

    // Op 6: isValidTurnAmount (10 in [1, 100] -> 1; 10.5 in [1, 100] -> 0)
    const ten = f64BitsString(10);
    const tenHalf = f64BitsString(10.5);
    const one = f64BitsString(1);
    const hundred = f64BitsString(100);
    assert.equal(ch.request(`10\t6\t${ten}\t${one}\t${hundred}\t0\t0\t0\t0\n`).toString('utf8'), '10\t0\t1\t0\n');
    assert.equal(ch.request(`11\t6\t${tenHalf}\t${one}\t${hundred}\t0\t0\t0\t0\n`).toString('utf8'), '11\t0\t0\t0\n');

    // Repeated calls on the same channel verify persistent framing stability.
    for (let i = 12; i <= 60; i++) {
      const reply = ch.request(`${i}\t1\t0\t${i * 1000}\t0\t0\t0\t0\t0\n`);
      assert.ok(Buffer.isBuffer(reply));
      assert.equal(reply.toString('utf8'), `${i}\t0\t${i}\t0\n`);
    }
  } finally {
    ch.close();
    ch.close();
  }
});

test('real Rattle worker handles idle shutdown, repeated lifecycles, bad-wire exit, and fresh-process exit', REAL_WORKER_OPTS, () => {
  // Idle shutdown (0 requests) + idempotent close.
  const idle = openChannel(REAL_WORKER, 3000);
  idle.close();
  idle.close();
  assert.throws(() => idle.request('1\t1\t0\t0\t0\t0\t0\t0\t0\n'), /closed/i);

  // Repeated open/request/close lifecycles.
  for (let round = 1; round <= 5; round++) {
    const ch = openChannel(REAL_WORKER, 3000);
    assert.equal(ch.request(`${round}\t3\t50\t0\t0\t2000\t0\t100\t0\n`).toString('utf8'), `${round}\t0\t52\t0\n`);
    ch.close();
  }

  // Invalid opcode causes real worker to exit 1; channel fails terminally with no reuse.
  const bad = openChannel(REAL_WORKER, 3000);
  assert.throws(() => bad.request('1\t99\t0\t0\t0\t0\t0\t0\t0\n'), /status 1|EOF|exited/i);
  assert.throws(() => bad.request('2\t1\t0\t0\t0\t0\t0\t0\t0\n'), Error);
  bad.close();

  // Fresh process using real binary with natural exit (no explicit close).
  const freshNatural = spawnSync(process.execPath, [
    '--input-type=module',
    '-e',
    `
      import { openChannel } from ${JSON.stringify(CHANNEL_MODULE_URL)};
      const ch = openChannel(process.env.RATTLE_TURN_WORKER, 3000);
      for (let i = 1; i <= 10; i++) {
        const res = ch.request(i + '\\t1\\t0\\t' + (i * 1000) + '\\t0\\t0\\t0\\t0\\t0\\n').toString('utf8');
        if (res !== i + '\\t0\\t' + i + '\\t0\\n') process.exit(5);
      }
    `,
  ], {
    env: { ...process.env, RATTLE_TURN_WORKER: REAL_WORKER },
    timeout: 5000,
    encoding: 'utf8',
  });
  assert.equal(freshNatural.status, 0, freshNatural.stderr);
  assert.equal(freshNatural.signal, null);
});
