// Node 24. The constants, engine and seed data of the pinned game as modules,
// and the text of every other source that a rule of the wiki comes from.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {registerHooks, stripTypeScriptTypes} from 'node:module';
import {posix} from 'node:path';
import {revision} from '../../inventory/pinned.mjs';

const folders = ['packages/shared/src', 'packages/game-engine/src', 'packages/database/prisma',
  'apps/api/src', 'apps/web/src/components', 'apps/web/src/app/wiki'];
// Digest of the list of all files below these folders with their Git object names.
const expected = 'd630fe92b400c0800caf93a03cb927d583afcb76732ce6b5582d44fd28ba03e2';
const mark = 'pinned:/';

export function original(game) {
  // The files come from this copy of the game or not at all.
  const env = {...process.env, GIT_NO_LAZY_FETCH:'1', GIT_ALLOW_PROTOCOL:'none'};
  const git = (args, input) => execFileSync('git', ['-C', game, ...args], {input, env, maxBuffer:1 << 28});
  const tree = git(['ls-tree', '-r', revision, ...folders]).toString().trim().split('\n')
    .filter(l => /\.tsx?$/.test(l) && !/\.test\.tsx?$/.test(l));
  const digest = createHash('sha256').update(tree.join('\n')).digest('hex');
  assert.equal(digest, expected);
  const paths = tree.map(l => l.split('\t')[1]);
  const all = git(['cat-file', '--batch'], paths.map(p => revision + ':' + p + '\n').join(''));
  const text = new Map();
  let at = 0;
  for (const path of paths) {
    const end = all.indexOf(10, at);
    const size = Number(all.subarray(at, end).toString().split(' ')[2]);
    text.set(path, all.subarray(end + 1, end + 1 + size).toString());
    at = end + size + 2;
  }

  const code = new Map();
  function plain(path) {
    if (!code.has(path)) code.set(path, stripTypeScriptTypes(text.get(path)));
    return code.get(path);
  }
  function find(name, parent) {
    let base = null;
    if (name.startsWith('.')) base = posix.join(posix.dirname(parent), name);
    else if (name === '@pocketrealm/shared') base = 'packages/shared/src';
    else if (name.startsWith('@pocketrealm/shared/')) base = 'packages/shared/src/' + name.slice(20);
    return base && [base + '.ts', base + '/index.ts'].find(p => text.has(p));
  }
  // The names that a module really has when it runs.
  function names(path) {
    const list = [];
    for (const [, own, some, from] of plain(path).matchAll(
      /^export (?:async )?(?:const|let|function|class) (\w+)|^export \{([^}]*)\}|^export \* from '([^']+)'/gm)) {
      if (own) list.push(own);
      if (some) list.push(...some.split(',').map(n => n.trim().split(' as ').pop()));
      if (from) list.push(...names(find(from, path)));
    }
    return list;
  }
  // The original imports types like values. They do not exist here.
  const loaded = path => plain(path).replace(/^import \{([^}]*)\} from '([^']+)';/gm, (line, list, from) => {
    const target = find(from, path);
    if (!target) return line;
    const known = names(target);
    const kept = list.split(',').filter(n => known.includes(n.trim().split(' as ')[0]));
    return 'import {' + kept.join(',') + "} from '" + from + "';";
  });
  const hooks = registerHooks({
    resolve(name, context, next) {
      if (name.startsWith(mark)) return {url:name, shortCircuit:true};
      const path = context.parentURL?.startsWith(mark) && find(name, context.parentURL.slice(mark.length));
      return path ? {url:mark + path, shortCircuit:true} : next(name, context);
    },
    load(url, context, next) {
      if (!url.startsWith(mark)) return next(url, context);
      return {format:'module', source:loaded(url.slice(mark.length)), shortCircuit:true};
    },
  });
  // Numbers written inside a service. The pattern must match exactly once.
  function fact(path, pattern) {
    const found = Array.from(text.get(path).matchAll(new RegExp(pattern, 'g')));
    assert.equal(found.length, 1, path + ' ' + pattern);
    const values = found[0].slice(1).map(v => /^[\d_.]+$/.test(v) ? Number(v.replaceAll('_', '')) : v);
    return values.length === 1 ? values[0] : values;
  }
  // One function of a service on its own, with the names that it needs. The
  // module around it needs a database.
  function part(path, name, scope = {}) {
    const source = plain(path);
    const start = source.search(new RegExp('^(?:export )?(?:async )?function ' + name + '\\b', 'm'));
    assert.ok(start >= 0, path + ' ' + name);
    const own = source.slice(start, source.indexOf('\n}\n', start) + 2).replace(/^export /, '');
    return new Function(...Object.keys(scope), own + '\nreturn ' + name + ';')(...Object.values(scope));
  }
  return {text, digest, fact, part, open:path => import(mark + path), close:() => hooks.deregister()};
}
