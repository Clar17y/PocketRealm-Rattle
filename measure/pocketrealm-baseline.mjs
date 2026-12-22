// PocketRealm turn experiment. Run with Node 24 against a trusted local checkout.
// No npm install, external connections, game servers or file writes.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { once } from 'node:events';

const revision = '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31';
const [root = '.', mode = '--summary', ...extra] = process.argv.slice(2);
if (root === '--help' || extra.length || !['--summary', '--inputs', '--expected'].includes(mode)) {
  console.error('node pocketrealm-baseline.mjs [PocketRealm root] [--summary|--inputs|--expected]');
  process.exit(root === '--help' ? 0 : 2);
}

// Check Git blob IDs before importing. Allow CRLF in Windows working copies.
function source(path, id) {
  const url = pathToFileURL(resolve(root, path));
  const bytes = Buffer.from(readFileSync(url, 'utf8').replaceAll('\r\n', '\n'));
  const actual = createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex');
  assert.equal(actual, id, 'Unexpected source in ' + path + '. Use commit ' + revision);
  return url.href;
}
const constants = source('packages/shared/src/constants/gameConstants.ts', '0096e977dfa7617d5e9f3f80324382e481e1313a');
const engine = source('packages/game-engine/src/turns/turnCalculator.ts', '0aac0296478ce4e2b980b950e7737aad03700396');
const service = source('apps/api/src/services/turnBankService.ts', 'd4517834e94821de5d934c971c06f3389380a6c8');

// Redirect dependencies for these two modules only. Leave all gameplay logic intact.
const stub = code => 'data:text/javascript,' + encodeURIComponent(code);
const modules = new Map([
  ['@pocketrealm/shared', constants],
  ['@pocketrealm/game-engine', engine],
  ['@pocketrealm/database', stub('export const Prisma = {}, prisma = {};')],
  ['../middleware/errorHandler', stub('export class AppError extends Error {}')],
  ['./premiumEntitlement', stub('export const getHasActivePremiumEntitlement = async db => db.champion;')],
]);
// Each variant has its own module URL. Mutations only touch the in-memory copy.
const variants = new Map();
if (mode === '--summary') {
  const original = readFileSync(new URL(engine), 'utf8');
  for (const [name, before, after] of [
    ['round-elapsed', 'Math.floor(elapsedMs', 'Math.round(elapsedMs'],
    ['lose-carry', '+ regenProgress + elapsedSeconds', '+ elapsedSeconds'],
    ['round-wait-down', 'Math.ceil(scaledTurnsNeeded', 'Math.floor(scaledTurnsNeeded'],
    ['reject-exact-spend', 'currentTurns < amount', 'currentTurns <= amount'],
    ['equivalent-on-grid', 'storedTurns >= bankCap', 'storedTurns > bankCap'],
  ]) {
    assert.equal(original.split(before).length, 2, 'Edit must have one match for ' + name);
    variants.set(engine + '?' + name, { name, source: original.replace(before, after) });
  }
}
const hooks = registerHooks({
  resolve(specifier, context, next) {
    const local = [service, engine].includes(context.parentURL) || variants.has(context.parentURL);
    const alias = local && modules.get(specifier);
    const url = alias || specifier;
    if ([constants, engine, service].includes(url) || variants.has(url)) {
      return { shortCircuit: true, url, format: 'module-typescript' };
    }
    if (alias) return { shortCircuit: true, url };
    return next(specifier, context);
  },
  load(url, context, next) {
    if (!variants.has(url)) return next(url, context);
    return { shortCircuit: true, format: 'module-typescript', source: variants.get(url).source };
  },
});
const { TURN_CONSTANTS: free, PREMIUM_CONSTANTS: champ } = await import(constants);
const original = await import(engine);
const controls = [];
for (const [url, { name }] of variants) {
  controls.push({ name, api: await import(url), detectedRows: 0, firstRow: null });
}
const { getTurnState, spendPlayerTurnsTx } = await import(service);
const { prisma } = await import(modules.get('@pocketrealm/database'));
hooks.deregister();

const start = new Date(0);
const tiers = [
  [free.BANK_CAP, free.REGEN_RATE, 100],
  [champ.TURN_BANK_CAP, champ.TURN_REGEN_RATE, 110],
];
assert.deepEqual(tiers, [[64800, 1, 100], [95040, 1.1, 110]]);
const seconds = [
  ...Array.from({ length: 80 }, (_, i) => i),
  99, 100, 101, 599, 600, 3599, 3600, 43199, 43200, 58908,
  58909, 58910, 64799, 64800, 64801, 86399, 86400, 86401, 172800, 31536000,
];

// Use the distance to a full bank in hundredths. This model uses integer
// arithmetic and never calls the calculator. -1 represents an absent answer.
function reference(stored, progress, ms, speed, cap, cost) {
  const rate = BigInt(speed);
  const gap = BigInt(cap - stored) * 100n - BigInt(progress) - BigInt(ms) / 1000n * rate;
  const missing = gap > 0n ? (gap + 99n) / 100n : 0n;
  const balance = cap - Number(missing);
  const carry = gap > 0n ? Number(missing * 100n - gap) : 0;
  const wait = gap > 0n ? Number((gap + rate - 1n) / rate) * 1000 : -1;
  return [balance, carry, wait, cost <= balance ? balance - cost : -1];
}

// Check the read path and a separate pure spend against that balance.
// The stored fraction after a service write is a distinct question, probed below.
function evaluate(api, stored, p, now, rate, cap, cost) {
  const balance = api.calculateCurrentTurns(stored, start, now, rate, cap, p);
  const carry = balance >= cap ? 0 : api.calculateTurnProgress(start, now, rate, p);
  const wait = api.calculateTimeToCapMs(balance, rate, cap, carry) ?? -1;
  return [balance, carry, wait, api.spendTurns(balance, cost) ?? -1];
}

let count = 0;
let buffer = '';
for (const [cap, rate, speed] of tiers) {
  const balances = [0, 1, 100, cap / 2, cap - 11, cap - 2, cap - 1, cap, cap + 1, free.STARTING_TURNS];
  assert.equal(new Set(balances).size, 10);
  for (const stored of balances) {
    const costs = [1, 2, 50, Math.max(1, stored), stored + 1, cap, cap + 1];
    for (let p = 0; p < 100; p++) {
      for (const s of seconds) {
        for (const tail of [0, 1, 499, 500, 999]) {
          const ms = 1000 * s + tail;
          const now = new Date(ms);
          const cost = costs[count % costs.length];
          const input = [stored, p, ms, speed, cap, cost];
          const actual = evaluate(original, stored, p, now, rate, cap, cost);
          const expected = reference(...input);
          if (expected.some((v, i) => v !== actual[i])) {
            throw new Error(JSON.stringify({ row: count + 1, input, actual, expected }));
          }
          count++;
          for (const control of controls) {
            const changed = evaluate(control.api, stored, p, now, rate, cap, cost);
            if (expected.some((v, i) => v !== changed[i])) {
              control.detectedRows++;
              control.firstRow ??= count;
            }
          }
          if (mode !== '--summary') {
            buffer += [count, ...(mode === '--inputs' ? input : actual)].join('\t') + '\n';
            if (buffer.length >= 65536) {
              if (!process.stdout.write(buffer)) await once(process.stdout, 'drain');
              buffer = '';
            }
          }
        }
      }
    }
  }
}
assert.equal(count, 1_000_000);
if (buffer) process.stdout.write(buffer);

// Service probes use a one-row store and a fixed entitlement. No real DB,
// account creation, locking or transaction isolation is involved.
function fixture(champion, currentTurns) {
  const row = { currentTurns, lastRegenAt: start, regenProgress: 0 };
  return { champion, row, turnBank: {
    findUnique: async () => ({ ...row }),
    updateMany: async ({ data }) => {
      Object.assign(row, data);
      return { count: 1 };
    },
  } };
}
Object.assign(prisma, fixture(false, free.STARTING_TURNS));
const read = await getTurnState('fixture', start);
assert.equal(read.currentTurns, 64800);
const db = fixture(true, champ.TURN_BANK_CAP - 1);
const write = await spendPlayerTurnsTx(db, 'fixture', 1, new Date(1000));
assert.deepEqual([write.previousTurns, db.row.currentTurns, db.row.regenProgress], [95040, 95039, 10]);
if (mode === '--summary') {
  for (const control of controls) {
    assert.equal(control.detectedRows > 0, control.name !== 'equivalent-on-grid', control.name);
  }
  console.log(JSON.stringify({
    revision, node: process.version, compared: count, mismatches: 0,
    controls: controls.map(({ name, detectedRows, firstRow }) => ({ name, detectedRows, firstRow })),
    freeRead: { stored: prisma.row.currentTurns, returned: read.currentTurns },
    championSpend: { atSpend: write.previousTurns, after: db.row.currentTurns, savedHundredths: db.row.regenProgress },
  }, null, 2));
}
