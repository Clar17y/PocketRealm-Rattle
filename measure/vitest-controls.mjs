// Run the project's actual test cases and Vitest config on throwaway copies.
// Requires Node 24, Git, tar and an existing Vitest 4.0.18 installation.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { mutations } from './turn-mutations.mjs';

const game = resolve(process.argv[2] ?? 'game');
const modules = resolve(process.argv[3] ?? join(game, 'node_modules'));
const cli = join(modules, 'vitest/vitest.mjs');
const revision = '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31';
assert.equal(JSON.parse(readFileSync(join(modules, 'vitest/package.json'))).version, '4.0.18');
const archive = execFileSync('git', ['-C', game, 'archive', revision, 'tsconfig.json',
  'packages/game-engine/tsconfig.json', 'packages/game-engine/vitest.config.ts',
  'packages/game-engine/src/turns', 'packages/shared'], { maxBuffer: 16 * 1024 * 1024 });
const temp = mkdtempSync(join(tmpdir(), 'turn-vitest-'));
try {
  for (const [name, before, after] of [['original'], ...mutations]) {
    const dir = join(temp, name);
    mkdirSync(dir);
    execFileSync('tar', ['-xf', '-'], { cwd: dir, input: archive });
    symlinkSync(modules, join(dir, 'node_modules'), process.platform === 'win32' ? 'junction' : 'dir');
    const cwd = join(dir, 'packages/game-engine');
    const calculator = join(cwd, 'src/turns/turnCalculator.ts');
    if (before) {
      const source = readFileSync(calculator, 'utf8');
      assert.equal(source.split(before).length, 2, name);
      writeFileSync(calculator, source.replace(before, after));
    }
    // Run the original file and keep the new regression cases separate in the report.
    copyFileSync(new URL('../regen/cap-wait.test.ts', import.meta.url), join(cwd, 'src/turns/cap-wait.test.ts'));
    const run = spawnSync(process.execPath, [cli, 'run', 'src/turns',
      '--reporter=json', '--outputFile=report.json'], { cwd, encoding: 'utf8' });
    if (run.error || run.signal || ![0, 1].includes(run.status)) {
      throw run.error ?? Error(run.stderr || 'Vitest terminated unexpectedly');
    }
    const report = JSON.parse(readFileSync(join(cwd, 'report.json')));
    function failures(file, count) {
      const results = report.testResults.find(suite => basename(suite.name) === file)?.assertionResults;
      assert.equal(results?.length, count, run.stderr);
      assert.ok(results.every(test => ['passed', 'failed'].includes(test.status)));
      return results.filter(test => test.status === 'failed').map(test => test.fullName);
    }
    const original = failures('turnCalculator.test.ts', 28);
    const added = failures('cap-wait.test.ts', 2);
    const total = original.length + added.length;
    assert.equal(report.numFailedTests, total);
    assert.equal(run.status, total ? 1 : 0, run.stderr);
    const expected = ['round-elapsed', 'lose-carry', 'reject-exact-spend'].includes(name) ? 1 : 0;
    assert.equal(original.length, expected, name);
    assert.equal(added.length, name === 'round-wait-down' ? 2 : 0, name);
    console.log(JSON.stringify({ name, originalFailures: original, addedFailures: added }));
  }
} finally {
  rmSync(temp, { recursive: true, force: true });
}
