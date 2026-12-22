// Load the exact TypeScript bytes from the pinned game without importing a DB.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

export const revision = '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31';

export function pinned(game, files, aliases) {
  const sources = new Map();
  const urls = {};
  for (const [name, [path, hash]] of Object.entries(files)) {
    const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
    if (createHash('sha256').update(bytes).digest('hex') !== hash) throw Error('Wrong source ' + path);
    const url = pathToFileURL(resolve(game, path)).href;
    sources.set(url, bytes);
    urls[name] = url;
  }
  const hooks = registerHooks({
    resolve(name, context, next) {
      const alias = sources.has(context.parentURL) && Object.hasOwn(aliases, name) ? aliases[name] : null;
      const url = alias ? urls[alias] ?? alias : name;
      if (sources.has(url)) return { url, shortCircuit: true, format: 'module-typescript' };
      if (alias) return { url, shortCircuit: true };
      return next(name, context);
    },
    load(url, context, next) {
      if (sources.has(url)) return { shortCircuit: true, format: 'module-typescript', source: sources.get(url) };
      return next(url, context);
    },
  });
  return { urls, close: () => hooks.deregister() };
}

export const stub = code => 'data:text/javascript,' + encodeURIComponent(code);
export const database = stub('export const prisma = {}, Prisma = { sql: (strings, ...values) => ({ strings, values }) };');
export const errors = stub('export class AppError extends Error { constructor(status, message, code) { super(message); this.status = status; this.code = code; } }');
export const shared = ['packages/shared/src/constants/gameConstants.ts',
  'f01b19810d3b73cf50e1280d163014e29d42658b7ce5bd119fe714352522710e'];
