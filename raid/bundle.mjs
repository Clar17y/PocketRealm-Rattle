// Bundle only pinned source from a disposable Git archive. No app or services.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [game, modules, out] = process.argv.slice(2);
const revision = '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31';
const esbuild = resolve(modules, 'esbuild');
if (JSON.parse(readFileSync(join(esbuild, 'package.json'))).version !== '0.27.2') {
  throw Error('Use the esbuild 0.27.2 version from the pinned game lockfile');
}
const { buildSync } = await import(pathToFileURL(join(esbuild, 'lib/main.js')));
const scratch = mkdtempSync(resolve(out, 'sources-'));
try {
  const archive = execFileSync('git', ['-C', game, 'archive', revision, 'packages/game-engine/src',
    'packages/shared/src'], { maxBuffer: 64 * 1024 * 1024 });
  execFileSync('tar', ['-xf', '-'], { input: archive, cwd: scratch });
  buildSync({
    absWorkingDir: scratch,
    stdin: {
      contents: [
        "export {resolveRaidRound} from './packages/game-engine/src/combat/raidRoundResolver';",
        "export {calculateFinalDamage} from './packages/game-engine/src/combat/damageCalculator';",
        "export {BASE_ACTION_DEFINITIONS} from './packages/shared/src/constants/combatActionDefinitions';",
        "export {BOSS_ACTION_DEFINITIONS} from './packages/shared/src/constants/bossTemplateDefinitions';",
      ].join('\n'),
      resolveDir: scratch,
      loader: 'ts',
    },
    platform: 'node', format: 'esm', target: 'node24', bundle: true,
    alias: { '@pocketrealm/shared': join(scratch, 'packages/shared/src') },
    outfile: resolve(out, 'game.mjs'),
  });
} finally {
  rmSync(scratch, { recursive: true, force: true });
}
