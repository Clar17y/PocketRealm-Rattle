// Balanced benchmark for turnbridge/service.mjs across original, oneshot, and persistent modes.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, statSync } from 'node:fs';
import { isAbsolute } from 'node:path';
import { hrtime } from 'node:process';
import { fileURLToPath } from 'node:url';
import { load, scenarios } from './service.mjs';

const MODES = ['original', 'oneshot', 'persistent'];
const PERMUTATIONS = [
  ['original', 'oneshot', 'persistent'],
  ['original', 'persistent', 'oneshot'],
  ['oneshot', 'original', 'persistent'],
  ['oneshot', 'persistent', 'original'],
  ['persistent', 'original', 'oneshot'],
  ['persistent', 'oneshot', 'original'],
];

const EXPECTED_COUNTS = {
  cases: 20,
  responses: 26,
  attempts: 21,
  accepted: 11,
  native_ops: [0, 29, 29, 16, 17, 0],
};

const CHILD_TIMEOUT_MS = 120_000;
const SELF_PATH = fileURLToPath(import.meta.url);

function sha256Hex(data) {
  return createHash('sha256').update(data).digest('hex');
}

function resolveWorker() {
  const worker = process.env.RATTLE_TURN_WORKER;
  if (typeof worker !== 'string' || worker.length === 0 || worker.includes('\0') || !isAbsolute(worker)) {
    throw new Error('RATTLE_TURN_WORKER must be set to an absolute file path');
  }
  if (!statSync(worker).isFile()) {
    throw new Error('RATTLE_TURN_WORKER must refer to a regular file');
  }
  return worker;
}

function readNodeVmHwmKib() {
  try {
    const status = readFileSync('/proc/self/status', 'utf8');
    const match = status.match(/^VmHWM:\s*(\d+)\s+kB$/m);
    return match ? Number(match[1]) : null;
  } catch {
    return null;
  }
}

function summarizeObserved(observed, nativeDelta) {
  const rows = Object.values(observed);
  const cases = rows.length;
  let responses = 0;
  let attempts = 0;
  let accepted = 0;
  for (const row of rows) {
    responses += row.responses.length;
    attempts += row.writes.length;
    for (const w of row.writes) accepted += w.count;
  }
  assert.equal(cases, EXPECTED_COUNTS.cases, `Expected ${EXPECTED_COUNTS.cases} cases, got ${cases}`);
  assert.equal(responses, EXPECTED_COUNTS.responses, `Expected ${EXPECTED_COUNTS.responses} responses, got ${responses}`);
  assert.equal(attempts, EXPECTED_COUNTS.attempts, `Expected ${EXPECTED_COUNTS.attempts} attempts, got ${attempts}`);
  assert.equal(accepted, EXPECTED_COUNTS.accepted, `Expected ${EXPECTED_COUNTS.accepted} accepted writes, got ${accepted}`);
  if (nativeDelta !== null) {
    assert.deepEqual(nativeDelta, EXPECTED_COUNTS.native_ops, `Unexpected native ops: ${nativeDelta}`);
  }
  const receipt_sha256 = sha256Hex(JSON.stringify(observed));
  return { receipt_sha256, cases, responses, attempts, accepted, native_counts: nativeDelta };
}

async function runSuite(api, mode) {
  let before = null;
  if (mode === 'original') {
    assert.equal(api.calculator.nativeCounts, undefined, 'original mode must not expose nativeCounts');
  } else {
    assert.equal(typeof api.calculator.nativeCounts, 'function', `${mode} mode must expose nativeCounts()`);
    before = api.calculator.nativeCounts();
    assert.ok(Array.isArray(before) && before.length === 6 && before.every(n => Number.isInteger(n) && n >= 0));
  }
  const start = hrtime.bigint();
  const observed = await scenarios(api);
  const duration_ns = Number(hrtime.bigint() - start);
  let nativeDelta = null;
  if (mode !== 'original') {
    const after = api.calculator.nativeCounts();
    assert.ok(Array.isArray(after) && after.length === 6 && after.every(n => Number.isInteger(n) && n >= 0));
    nativeDelta = after.map((n, i) => n - before[i]);
  }
  const summary = summarizeObserved(observed, nativeDelta);
  return { duration_ns, ...summary };
}

async function runChild(kind, mode, warmups, samples) {
  assert.ok(MODES.includes(mode), `Unknown mode: ${mode}`);
  const api = await load(mode === 'original' ? 'original' : 'rattle');
  let result;
  try {
    if (kind === 'fresh') {
      result = await runSuite(api, mode);
    } else if (kind === 'warm') {
      let refHash = null;
      for (let i = 0; i < warmups; i++) {
        const w = await runSuite(api, mode);
        if (refHash === null) refHash = w.receipt_sha256;
        else assert.equal(w.receipt_sha256, refHash, 'Warmup receipt mismatch');
      }
      const durations_ns = [];
      let last = null;
      for (let i = 0; i < samples; i++) {
        const s = await runSuite(api, mode);
        assert.equal(s.receipt_sha256, refHash, 'Sample receipt mismatch');
        durations_ns.push(s.duration_ns);
        last = s;
      }
      result = {
        durations_ns,
        receipt_sha256: last.receipt_sha256,
        cases: last.cases,
        responses: last.responses,
        attempts: last.attempts,
        accepted: last.accepted,
        native_counts: last.native_counts,
      };
    } else {
      throw new Error(`Unknown child kind: ${kind}`);
    }
  } finally {
    api.calculator.closeTurnWorker?.();
  }
  return { ...result, node_vmhwm_kib: readNodeVmHwmKib() };
}

function spawnChild(worker, kind, mode, warmups, samples) {
  const env = {
    PATH: process.env.PATH ?? '',
    LC_ALL: 'C.UTF-8',
    TZ: 'UTC',
    RATTLE_TURN_WORKER: worker,
  };
  if (mode !== 'original') {
    env.RATTLE_TURN_MODE = mode;
  }
  const args = [SELF_PATH, '--child', kind, mode, String(warmups), String(samples)];
  const start = hrtime.bigint();
  const stdout = execFileSync(process.execPath, args, {
    env,
    shell: false,
    timeout: CHILD_TIMEOUT_MS,
    killSignal: 'SIGKILL',
    encoding: 'utf8',
    maxBuffer: 4 * 1024 * 1024,
  });
  const wall_ns = Number(hrtime.bigint() - start);
  const payload = JSON.parse(stdout);
  return { wall_ns, payload };
}

function runBenchmark(smoke) {
  const worker = resolveWorker();
  const worker_sha256 = sha256Hex(readFileSync(worker));

  const freshWarmups = smoke ? 1 : 5;
  const freshCycles = smoke ? 1 : 2; // 2 * 6 = 12 samples per mode
  const warmWarmupsPerChild = smoke ? 1 : 5;
  const warmSamplesPerChild = smoke ? 1 : 2; // 6 * 2 = 12 samples per mode

  let commonReceiptHash = null;
  function checkHash(hash, label) {
    if (commonReceiptHash === null) commonReceiptHash = hash;
    else assert.equal(hash, commonReceiptHash, `Receipt hash mismatch at ${label}`);
  }

  // Fresh process warmups (discarded)
  for (let w = 0; w < freshWarmups; w++) {
    const order = PERMUTATIONS[w % PERMUTATIONS.length];
    for (const mode of order) {
      const { payload } = spawnChild(worker, 'fresh', mode, 0, 1);
      checkHash(payload.receipt_sha256, `fresh-warmup-${w}-${mode}`);
    }
  }

  // Fresh process measured runs across all 6 permutations
  const freshSchedule = [];
  const freshRuns = [];
  let roundIdx = 0;
  for (let c = 0; c < freshCycles; c++) {
    for (const order of PERMUTATIONS) {
      freshSchedule.push({ round: roundIdx, order: [...order] });
      for (const mode of order) {
        const { wall_ns, payload } = spawnChild(worker, 'fresh', mode, 0, 1);
        checkHash(payload.receipt_sha256, `fresh-${roundIdx}-${mode}`);
        freshRuns.push({
          round: roundIdx,
          mode,
          duration_ns: wall_ns,
          receipt_sha256: payload.receipt_sha256,
          cases: payload.cases,
          responses: payload.responses,
          attempts: payload.attempts,
          accepted: payload.accepted,
          native_counts: payload.native_counts,
          node_vmhwm_kib: payload.node_vmhwm_kib,
        });
      }
      roundIdx++;
    }
  }

  // Warm process runs across all 6 permutations
  const warmSchedule = [];
  const warmRuns = [];
  for (let b = 0; b < PERMUTATIONS.length; b++) {
    const order = PERMUTATIONS[b];
    warmSchedule.push({ block: b, order: [...order] });
    for (const mode of order) {
      const { payload } = spawnChild(worker, 'warm', mode, warmWarmupsPerChild, warmSamplesPerChild);
      checkHash(payload.receipt_sha256, `warm-${b}-${mode}`);
      warmRuns.push({
        block: b,
        mode,
        durations_ns: payload.durations_ns,
        receipt_sha256: payload.receipt_sha256,
        cases: payload.cases,
        responses: payload.responses,
        attempts: payload.attempts,
        accepted: payload.accepted,
        native_counts: payload.native_counts,
        node_vmhwm_kib: payload.node_vmhwm_kib,
      });
    }
  }

  assert.equal(sha256Hex(readFileSync(worker)), worker_sha256, 'Worker binary changed during benchmark run');

  return {
    schema_version: 1,
    smoke,
    node: process.version,
    worker_sha256,
    receipt_sha256: commonReceiptHash,
    expected_counts: EXPECTED_COUNTS,
    modes: MODES,
    permutations: PERMUTATIONS,
    vmhwm_note: 'Node process VmHWM (KiB) read before exit, excluding native child process',
    fresh: {
      warmups: freshWarmups,
      samples_per_mode: freshCycles * PERMUTATIONS.length,
      schedule: freshSchedule,
      runs: freshRuns,
    },
    warm: {
      warmups_per_child: warmWarmupsPerChild,
      samples_per_child: warmSamplesPerChild,
      samples_per_mode: PERMUTATIONS.length * warmSamplesPerChild,
      schedule: warmSchedule,
      runs: warmRuns,
    },
  };
}

if (process.argv[2] === '--child') {
  const [, , , kind, mode, warmupsArg, samplesArg] = process.argv;
  const out = await runChild(kind, mode, Number(warmupsArg), Number(samplesArg));
  process.stdout.write(JSON.stringify(out) + '\n');
} else {
  const args = process.argv.slice(2);
  const smoke = args.includes('--smoke');
  if (args.some(a => a !== '--smoke')) {
    throw new Error(`Unexpected arguments: ${args.join(' ')}`);
  }
  const report = runBenchmark(smoke);
  process.stdout.write(JSON.stringify(report, null, 2) + '\n');
}
