// Isolated Vitest harness for the pinned PocketRealm turn calculator and
// turnBankService suites (baseline and Rattle-backed replacement).
//
// Usage from repository root:
//   RATTLE_TURN_WORKER=/abs/path/to/worker node turnbridge/vitest.mjs <path-to-local-node_modules>
//   node turnbridge/vitest.mjs <path-to-local-node_modules> --baseline-only
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import {
  chmodSync,
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  realpathSync,
  rmSync,
  statSync,
  symlinkSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const PINNED_REVISION = '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31';

const PINNED_BLOBS = {
  shared: [
    'packages/shared/src/constants/gameConstants.ts',
    'f01b19810d3b73cf50e1280d163014e29d42658b7ce5bd119fe714352522710e',
  ],
  calculator: [
    'packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a',
  ],
  calculatorTest: [
    'packages/game-engine/src/turns/turnCalculator.test.ts',
    '9efac0d18fb6ec84357d7952fb21b9142de053bf535ccd93fb137a4861ff0817',
  ],
  service: [
    'apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6',
  ],
  serviceTest: [
    'apps/api/src/services/turnBankService.test.ts',
    '85961d6382f9e785e8eda25458413dbe896bfb98df5ad5df8e8e9943f7d23d74',
  ],
  entitlement: [
    'apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79',
  ],
};

const EXPECTED_SUITES = {
  'turnCalculator.test.ts': 28,
  'turnBankService.test.ts': 18,
};

function sha256(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}

function parseArgs(argv) {
  let modulesArg = null;
  let baselineOnly = false;
  for (const arg of argv) {
    if (arg === '--baseline-only') {
      baselineOnly = true;
    } else if (arg.startsWith('-')) {
      throw new Error(`Unknown option: ${arg}`);
    } else if (modulesArg === null) {
      modulesArg = arg;
    } else {
      throw new Error(`Unexpected positional argument: ${arg}`);
    }
  }
  if (!modulesArg) {
    throw new Error(
      'Usage: node turnbridge/vitest.mjs <path-to-local-node_modules> [--baseline-only]',
    );
  }
  return { modulesPath: resolve(modulesArg), baselineOnly };
}

function validateWorkerEnv() {
  const worker = process.env.RATTLE_TURN_WORKER;
  if (typeof worker !== 'string' || worker.length === 0 || worker.includes('\0')) {
    throw new Error(
      'RATTLE_TURN_WORKER must be set to an absolute executable path (or pass --baseline-only for staged development)',
    );
  }
  if (!isAbsolute(worker)) {
    throw new Error(`RATTLE_TURN_WORKER must be an absolute path, got: ${worker}`);
  }
  const stat = statSync(worker);
  if (!stat.isFile()) {
    throw new Error(`RATTLE_TURN_WORKER must refer to a regular file: ${worker}`);
  }
  return worker;
}

function readPinnedBlob(gameRepo, relPath, expectedHash) {
  const bytes = execFileSync(
    'git',
    ['-C', gameRepo, 'show', `${PINNED_REVISION}:${relPath}`],
    { maxBuffer: 16 * 1024 * 1024 },
  );
  const actualHash = sha256(bytes);
  if (actualHash !== expectedHash) {
    throw new Error(
      `Hash mismatch for ${relPath} at ${PINNED_REVISION}: expected ${expectedHash}, got ${actualHash}`,
    );
  }
  return bytes;
}

function writeStagedFile(rootDir, relPath, content) {
  const fullPath = join(rootDir, relPath);
  mkdirSync(dirname(fullPath), { recursive: true });
  writeFileSync(fullPath, content, { mode: 0o600 });
  return fullPath;
}

function copyStagedFile(srcPath, rootDir, relPath) {
  const fullPath = join(rootDir, relPath);
  mkdirSync(dirname(fullPath), { recursive: true });
  copyFileSync(srcPath, fullPath);
  if (process.platform !== 'win32') {
    chmodSync(fullPath, 0o600);
  }
  return fullPath;
}

function linkLocalNodeModules(runDir, modulesPath) {
  const localModules = join(runDir, 'node_modules');
  mkdirSync(localModules, { recursive: true, mode: 0o700 });
  const skip = new Set(['.vite', '.vite-temp', '.cache']);
  for (const entry of readdirSync(modulesPath)) {
    if (skip.has(entry)) continue;
    const target = join(modulesPath, entry);
    const linkPath = join(localModules, entry);
    const linkType = process.platform === 'win32'
      ? (statSync(target).isDirectory() ? 'junction' : 'file')
      : undefined;
    symlinkSync(target, linkPath, linkType);
  }
}

function buildVitestConfig(runDir, replacement) {
  const cacheDir = join(runDir, '.vite-cache');
  const setupFiles = replacement ? [join(runDir, 'fixture/evidenceSetup.ts')] : [];
  const config = {
    cacheDir,
    resolve: {
      alias: {
        '@pocketrealm/shared': join(runDir, 'packages/shared/src/constants/gameConstants.ts'),
        '@pocketrealm/game-engine': join(runDir, 'packages/game-engine/src/turns/turnCalculator.ts'),
        '@pocketrealm/database': join(runDir, 'fixture/database.ts'),
      },
    },
    test: {
      include: [
        'packages/game-engine/src/turns/turnCalculator.test.ts',
        'apps/api/src/services/turnBankService.test.ts',
      ],
      exclude: ['node_modules/**'],
      setupFiles,
      isolate: true,
      pool: 'forks',
      maxWorkers: 1,
      fileParallelism: false,
      passWithNoTests: false,
    },
  };
  return `export default ${JSON.stringify(config, null, 2)};\n`;
}

function verifyVitestReport(report, label) {
  assert.ok(report && Array.isArray(report.testResults), `${label}: missing Vitest testResults`);
  const suites = {};
  let totalTests = 0;
  let passedTests = 0;
  let failedTests = 0;

  const failedNames = [];
  for (const [fileName, expectedCount] of Object.entries(EXPECTED_SUITES)) {
    const suite = report.testResults.find((entry) => basename(entry.name) === fileName);
    assert.ok(suite, `${label}: missing test suite ${fileName}`);
    const results = suite.assertionResults;
    assert.ok(Array.isArray(results), `${label}: missing assertionResults for ${fileName}`);
    assert.equal(
      results.length,
      expectedCount,
      `${label}: expected ${expectedCount} cases in ${fileName}, got ${results.length}`,
    );

    const passed = results.filter((r) => r.status === 'passed').length;
    const failedList = results.filter((r) => r.status === 'failed');
    const failed = failedList.length;
    const other = results.length - passed - failed;
    assert.equal(other, 0, `${label}: unexpected skipped/pending tests in ${fileName}`);
    for (const item of failedList) {
      failedNames.push(`${fileName}: ${item.fullName}`);
    }

    suites[fileName] = { total: results.length, passed, failed };
    totalTests += results.length;
    passedTests += passed;
    failedTests += failed;
  }

  const expectedTotal = Object.values(EXPECTED_SUITES).reduce((a, b) => a + b, 0);
  assert.equal(report.testResults.length, Object.keys(EXPECTED_SUITES).length, `${label}: unexpected extra suites`);
  assert.equal(report.numTotalTests, expectedTotal, `${label}: unexpected total test count`);
  assert.equal(report.numPassedTests, passedTests, `${label}: passed test count mismatch`);
  assert.equal(report.numFailedTests, failedTests, `${label}: failed test count mismatch`);
  assert.equal(
    failedTests,
    0,
    `${label}: ${failedTests} test(s) failed (${failedNames.slice(0, 5).join('; ')})`,
  );
  assert.equal(passedTests, expectedTotal, `${label}: expected all ${expectedTotal} tests to pass`);

  return {
    passed: true,
    suites,
    totalTests,
    passedTests,
    failedTests,
  };
}

function verifyNativeEvidence(evidencePath) {
  assert.ok(existsSync(evidencePath), 'replacement: missing native evidence output');
  const lines = readFileSync(evidencePath, 'utf8')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
  const bySuite = {};
  for (const line of lines) {
    const parsed = JSON.parse(line);
    assert.ok(typeof parsed.suite === 'string' && Array.isArray(parsed.counts));
    assert.equal(parsed.counts.length, 6, `replacement: invalid counts vector for ${parsed.suite}`);
    for (const value of parsed.counts) {
      assert.ok(Number.isInteger(value) && value >= 0, `replacement: invalid count ${value}`);
    }
    if (Object.hasOwn(bySuite, parsed.suite)) {
      throw new Error(`replacement: duplicate evidence entry for ${parsed.suite}`);
    }
    bySuite[parsed.suite] = parsed.counts;
  }

  const calcCounts = bySuite['turnCalculator.test.ts'];
  const serviceCounts = bySuite['turnBankService.test.ts'];
  assert.ok(calcCounts, 'replacement: missing native counts for turnCalculator.test.ts');
  assert.ok(serviceCounts, 'replacement: missing native counts for turnBankService.test.ts');

  const allSixOpsExercised = calcCounts.every((n) => n > 0);
  assert.ok(
    allSixOpsExercised,
    `replacement: expected all 6 ops exercised in turnCalculator.test.ts, got ${JSON.stringify(calcCounts)}`,
  );

  // turnBankService.ts imports and invokes calculateTurnProgress (op 2),
  // calculateCurrentTurns (op 3), calculateTimeToCapMs (op 4), spendTurns (op 5).
  const serviceOpsExercised = [1, 2, 3, 4].every((idx) => serviceCounts[idx] > 0);
  assert.ok(
    serviceOpsExercised,
    `replacement: expected service ops 2..5 exercised in turnBankService.test.ts, got ${JSON.stringify(serviceCounts)}`,
  );

  return {
    'turnCalculator.test.ts': calcCounts,
    'turnBankService.test.ts': serviceCounts,
    allSixOpsExercised,
    serviceOpsExercised,
  };
}

function runSuite({
  label,
  runDir,
  modulesPath,
  vitestCli,
  fixtureDir,
  blobs,
  replacement,
  replacementCalcPath,
  workerPath,
}) {
  mkdirSync(runDir, { recursive: true, mode: 0o700 });
  const cacheDir = join(runDir, '.vite-cache');
  const xdgCacheDir = join(runDir, '.xdg-cache');
  const homeDir = join(runDir, '.home');
  const tmpDir = join(runDir, '.tmp');
  for (const dir of [cacheDir, xdgCacheDir, homeDir, tmpDir]) {
    mkdirSync(dir, { recursive: true, mode: 0o700 });
  }

  // Stage unmodified pinned files (excluding original turnCalculator.ts for replacement).
  writeStagedFile(runDir, PINNED_BLOBS.shared[0], blobs.shared);
  writeStagedFile(runDir, PINNED_BLOBS.calculatorTest[0], blobs.calculatorTest);
  writeStagedFile(runDir, PINNED_BLOBS.service[0], blobs.service);
  writeStagedFile(runDir, PINNED_BLOBS.serviceTest[0], blobs.serviceTest);
  writeStagedFile(runDir, PINNED_BLOBS.entitlement[0], blobs.entitlement);

  if (replacement) {
    const stagedCalc = copyStagedFile(
      replacementCalcPath,
      runDir,
      PINNED_BLOBS.calculator[0],
    );
    const stagedHash = sha256(readFileSync(stagedCalc));
    const expectedReplacementHash = sha256(readFileSync(replacementCalcPath));
    assert.equal(stagedHash, expectedReplacementHash, 'replacement: calculator copy mismatch');
    assert.notEqual(
      stagedHash,
      PINNED_BLOBS.calculator[1],
      'replacement: original calculator must not be staged',
    );
    copyStagedFile(join(fixtureDir, 'evidenceSetup.ts'), runDir, 'fixture/evidenceSetup.ts');
    copyStagedFile(join(dirname(replacementCalcPath), 'channel.mjs'), runDir,
                   'packages/game-engine/src/turns/channel.mjs');
  } else {
    writeStagedFile(runDir, PINNED_BLOBS.calculator[0], blobs.calculator);
  }

  // Stage minimal in-memory mocks for database, test setup, and AppError.
  copyStagedFile(join(fixtureDir, 'database.ts'), runDir, 'fixture/database.ts');
  copyStagedFile(join(fixtureDir, 'setup.ts'), runDir, 'apps/api/src/__test__/setup.ts');
  copyStagedFile(join(fixtureDir, 'errorHandler.ts'), runDir, 'apps/api/src/middleware/errorHandler.ts');

  writeStagedFile(runDir, 'vitest.config.mjs', buildVitestConfig(runDir, replacement));
  linkLocalNodeModules(runDir, modulesPath);

  // Re-verify unmodified test, service, entitlement, and constants hashes before launch.
  for (const key of ['shared', 'calculatorTest', 'service', 'serviceTest', 'entitlement']) {
    const [relPath, expectedHash] = PINNED_BLOBS[key];
    assert.equal(
      sha256(readFileSync(join(runDir, relPath))),
      expectedHash,
      `${label}: staged hash mismatch for ${relPath}`,
    );
  }

  const reportPath = join(runDir, 'vitest-report.json');
  const evidencePath = join(runDir, 'native-evidence.jsonl');

  const childEnv = {
    PATH: process.env.PATH ?? '',
    HOME: homeDir,
    TMPDIR: tmpDir,
    XDG_CACHE_HOME: xdgCacheDir,
    TZ: 'UTC',
  };
  if (replacement) {
    childEnv.RATTLE_TURN_WORKER = workerPath;
    childEnv.RATTLE_TURN_MODE = label;
    childEnv.TURNBRIDGE_EVIDENCE_FILE = evidencePath;
  }

  const run = spawnSync(
    process.execPath,
    [
      vitestCli,
      'run',
      '--config',
      join(runDir, 'vitest.config.mjs'),
      '--reporter=json',
      `--outputFile=${reportPath}`,
    ],
    {
      cwd: runDir,
      env: childEnv,
      timeout: 120_000,
      killSignal: 'SIGKILL',
      encoding: 'utf8',
      maxBuffer: 16 * 1024 * 1024,
      windowsHide: true,
    },
  );

  if (run.error) {
    throw new Error(`${label}: failed to execute Vitest: ${run.error.message}`, { cause: run.error });
  }
  if (run.signal) {
    throw new Error(`${label}: Vitest terminated by signal ${run.signal}`);
  }
  if (!existsSync(reportPath)) {
    throw new Error(
      `${label}: Vitest exited with status ${String(run.status)} without writing report.\n${run.stderr || run.stdout}`,
    );
  }

  const report = JSON.parse(readFileSync(reportPath, 'utf8'));
  const summary = verifyVitestReport(report, label);
  if (run.status !== 0) {
    throw new Error(`${label}: Vitest exited with non-zero status ${run.status}\n${run.stderr}`);
  }

  if (replacement) {
    const nativeEvidence = verifyNativeEvidence(evidencePath);
    return {
      executed: true,
      ...summary,
      originalCalculatorStaged: false,
      nativeEvidence,
    };
  }

  return summary;
}

function main() {
  const { modulesPath, baselineOnly } = parseArgs(process.argv.slice(2));
  const scriptDir = dirname(fileURLToPath(import.meta.url));
  const repoRoot = resolve(scriptDir, '..');
  const gameRepo = join(repoRoot, 'game');
  const fixtureDir = join(scriptDir, 'fixture');
  const replacementCalcPath = join(scriptDir, 'turnCalculator.ts');

  const vitestCli = join(modulesPath, 'vitest', 'vitest.mjs');
  const vitestPkgPath = join(modulesPath, 'vitest', 'package.json');
  if (!existsSync(vitestCli) || !existsSync(vitestPkgPath)) {
    throw new Error(`Local Vitest installation not found under ${modulesPath}`);
  }
  const vitestVersion = JSON.parse(readFileSync(vitestPkgPath, 'utf8')).version;

  let workerPath = null;
  if (!baselineOnly) {
    workerPath = validateWorkerEnv();
  }

  // Read exact blobs directly from pinned Git commit in <repo>/game.
  const blobs = Object.fromEntries(Object.entries(PINNED_BLOBS).map(
    ([key, [path, hash]]) => [key, readPinnedBlob(gameRepo, path, hash)],
  ));

  const scratchRoot = realpathSync(mkdtempSync(join(tmpdir(), 'turnbridge-vitest-')));
  if (process.platform !== 'win32') {
    chmodSync(scratchRoot, 0o700);
  }

  try {
    const run = label => runSuite({
      label, runDir: join(scratchRoot, label), modulesPath, vitestCli, fixtureDir, blobs,
      replacement: label !== 'baseline', replacementCalcPath, workerPath,
    });
    const baseline = run('baseline');
    const replacement = baselineOnly ? {executed:false} : run('oneshot');
    const persistent = baselineOnly ? {executed:false} : run('persistent');
    if (!baselineOnly) assert.deepEqual(persistent.nativeEvidence, replacement.nativeEvidence);

    const limitations = [
      'Database access uses an in-memory Vitest mock for Prisma (no live PostgreSQL or Prisma client).',
      'Express error handler is replaced with a minimal AppError class.',
      'The entitlement helper receives synthetic accounts. Live concurrency, persistent storage and arbitrary input behavior remain outside this test.',
    ];
    if (baselineOnly) {
      limitations.push(
        'Replacement suite was skipped (--baseline-only); native worker integration was not validated in this run.',
      );
    }

    const summary = {
      ok: true,
      mode: baselineOnly ? 'baseline-only' : 'full',
      revision: PINNED_REVISION,
      vitestVersion,
      pinnedHashes: Object.fromEntries(
        Object.values(PINNED_BLOBS).map(([relPath, hash]) => [relPath, hash]),
      ),
      baseline,
      replacement,
      persistent,
      limitations,
    };
    process.stdout.write(`${JSON.stringify(summary, null, 2)}\n`);
  } finally {
    rmSync(scratchRoot, { recursive: true, force: true });
  }
}

try {
  main();
} catch (error) {
  const message = error instanceof Error ? error.message : String(error);
  process.stderr.write(`${message}\n`);
  process.exitCode = 1;
}
