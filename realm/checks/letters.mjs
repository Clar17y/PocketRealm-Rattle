// `letters.mjs PROBE` compares the server's account letters with those of the later original.
// `letters.mjs record GAME` writes the latter anew. GAME is a clone of PocketRealm with COMMIT.
// `compareLetters` in mail-reference.mjs is for the probe before that change. That file stays, because older records name it.
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {readFileSync, writeFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
import {gunzipSync, gzipSync} from 'node:zlib';

// The merge of PocketRealm's pull request 396.
const COMMIT = 'e3c3ecaa81f1f8d1d1f82ea420718e01a495dc52';
const RECORD = new URL('../online/mail/letters.json.gz', import.meta.url);
const NAMES = ['<&"\'>', 'plain', 'Ĝ雪🙂', '&amp;', 'A B', 'a\\b', 'ß', ''];
const SITES = [['noreply@pocketrealm.gg', 'http://localhost:3002'], ['The Game <game@example.org>', 'https://play.example.org']];

async function record(game) {
  const sources = {
    service: 'apps/api/src/services/emailService.ts',
    '../utils/emailLayout': 'apps/api/src/utils/emailLayout.ts',
    './sanitize': 'apps/api/src/utils/sanitize.ts',
    '@pocketrealm/shared': 'packages/shared/src/constants/gameConstants.ts',
  };
  const sent = globalThis.sent = [];
  const resend = 'data:text/javascript,export class Resend { emails = {send: async letter => (sent.push(letter), {})}; }';
  registerHooks({
    resolve(name, context, next) {
      const [key, site = ''] = name.split('?');
      if (key === 'resend') return {url: resend, shortCircuit: true};
      return sources[key] ? {url: `later:${sources[key]}?${site}`, shortCircuit: true} : next(name, context);
    },
    load(url, context, next) {
      if (!url.startsWith('later:')) return next(url, context);
      const path = url.slice('later:'.length).split('?')[0];
      return {format: 'module-typescript', shortCircuit: true, source: execFileSync('git', ['-C', game, 'show', `${COMMIT}:${path}`])};
    },
  });
  const letters = [];
  for (const [from, app] of SITES) {
    Object.assign(process.env, {EMAIL_FROM: from, APP_URL: app, RESEND_API_KEY: 're_local_fixture'});
    const service = await import('service?' + app);
    for (const [i, name] of NAMES.entries()) {
      const email = `name+${i}@example.invalid`, token = i.toString(16).padStart(64, '0');
      for (const kind of ['welcome', 'verify', 'reset']) {
        if (kind === 'reset') await service.sendPasswordResetEmail(email, token, name);
        else await service.sendVerificationEmail(email, token, name, kind === 'welcome');
        letters.push({kind, from, app, email, token, name, letter: sent.pop()});
      }
    }
  }
  writeFileSync(RECORD, gzipSync(JSON.stringify(letters), {level: 9}));
  console.log(letters.length + ' letters of the later original written');
}

function compare(probe) {
  const letters = JSON.parse(gunzipSync(readFileSync(RECORD)));
  assert.equal(letters.length, SITES.length * NAMES.length * 3);
  const input = letters.map(({kind, from, app, email, token, name}) => [kind, from, app, email, token, name].join('\t') + '\n').join('');
  const run = spawnSync(probe, {input, encoding: 'utf8', maxBuffer: 8 << 20});
  assert.equal(run.status, 0, run.error?.code ?? 'probe failed');
  const actual = run.stdout.trimEnd().split('\n');
  assert.equal(actual.length, letters.length);
  for (const [i, line] of actual.entries()) assert.deepEqual(JSON.parse(line), letters[i].letter, 'letter ' + i);
  console.log(actual.length + ' letters equal to those of the later original');
}

const [first, game] = process.argv.slice(2);
if (first === 'record') await record(game);
else compare(first);
