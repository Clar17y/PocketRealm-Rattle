// Offline Node 24 replay. The default game checkout is relative to this file.
// Usage: node measure/check-regeneration.mjs [game] [--summary|--inputs|--expected]
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const [root = fileURLToPath(new URL('../game/', import.meta.url)),
  mode = '--summary', ...extra] = process.argv.slice(2);
assert.ok(!extra.length && ['--summary', '--inputs', '--expected'].includes(mode));
const revision = '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31';

// Verify once and import exactly the bytes checked. No npm packages or live services.
const sources = new Map();
function checked(path, id) {
  const url = pathToFileURL(resolve(root, path));
  const source = Buffer.from(readFileSync(url, 'utf8').replaceAll('\r\n', '\n'));
  const hash = createHash('sha1').update('blob ' + source.length + '\0').update(source).digest('hex');
  assert.equal(hash, id, 'Use ' + path + ' from ' + revision);
  sources.set(url.href, source);
  return url.href;
}
const constants = checked('packages/shared/src/constants/gameConstants.ts', '0096e977dfa7617d5e9f3f80324382e481e1313a');
const engine = checked('packages/game-engine/src/turns/turnCalculator.ts', '0aac0296478ce4e2b980b950e7737aad03700396');
const service = checked('apps/api/src/services/turnBankService.ts', 'd4517834e94821de5d934c971c06f3389380a6c8');
const stub = code => 'data:text/javascript,' + encodeURIComponent(code);
const aliases = new Map([
  ['@pocketrealm/shared', constants],
  ['@pocketrealm/game-engine', engine],
  ['@pocketrealm/database', stub('export const Prisma = {}, prisma = {};')],
  ['../middleware/errorHandler', stub('export class AppError extends Error {}')],
  ['./premiumEntitlement', stub('export const getHasActivePremiumEntitlement = async db => db.champion;')],
]);
const hooks = registerHooks({
  resolve(name, context, next) {
    const alias = sources.has(context.parentURL) && aliases.get(name);
    const url = alias || name;
    if (sources.has(url)) return { shortCircuit: true, url, format: 'module-typescript' };
    if (alias) return { shortCircuit: true, url };
    return next(name, context);
  },
  load(url, context, next) {
    if (sources.has(url)) return { shortCircuit: true, format: 'module-typescript', source: sources.get(url) };
    return next(url, context);
  },
});
const { TURN_CONSTANTS: free, PREMIUM_CONSTANTS: champion } = await import(constants);
const calc = await import(engine);
const { getTurnState, spendPlayerTurnsTx } = await import(service);
const { prisma } = await import(aliases.get('@pocketrealm/database'));
hooks.deregister();

const tiers = [
  [free.BANK_CAP, free.REGEN_RATE, 100, false],
  [champion.TURN_BANK_CAP, champion.TURN_REGEN_RATE, 110, true],
];
assert.deepEqual(tiers, [[64800, 1, 100, false], [95040, 1.1, 110, true]]);
const start = new Date('2026-01-01T00:00:00.371Z');
const at = elapsed => new Date(start.getTime() + elapsed);
const maxElapsed = 31_536_000_999;

// Find the first full tick by binary search, independent of the game's ceiling division.
// A fresh bank in either tier fills within a day.
function firstFull(scaled, limit, speed) {
  let lo = 0, hi = 86400;
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (scaled + mid * speed >= limit) hi = mid;
    else lo = mid + 1;
  }
  assert.ok(scaled + lo * speed >= limit);
  assert.ok(lo === 0 || scaled + (lo - 1) * speed < limit);
  return lo;
}

function boundaries(fill) {
  const times = new Set([0, 1, 498, 500, 501, 998, maxElapsed - 1, maxElapsed]);
  for (const edge of [1000, 2000, 9000, 10000, 11000, (fill - 1) * 1000,
    fill * 1000, (fill + 1) * 1000, 2 ** 31, 2 ** 32, 31_536_000_000]) {
    for (const t of [edge - 1, edge, edge + 1]) if (t >= 0 && t <= maxElapsed) times.add(t);
  }
  return [...times].sort((a, b) => a - b);
}

// Service reads use an in-memory row. Writes below are separate regression probes.
function fixture(premium, currentTurns, regenProgress) {
  const row = { currentTurns, regenProgress, lastRegenAt: start };
  Object.assign(prisma, {
    champion: premium,
    turnBank: {
      findUnique: async () => ({ ...row }),
      updateMany: async ({ data }) => {
        Object.assign(row, data);
        return { count: 1 };
      },
    },
  });
  return row;
}

let rows = 0, buffer = '';
const stats = [];
for (const [cap, rate, speed, premium] of tiers) {
  const counts = { cap, reads: 0, full: 0, waiting: 0, exact: 0, partial: 0, insufficient: 0 };
  const limit = cap * 100;
  const storedValues = new Set([0, 1, 2, 37, 32767, 32768, 64799, 64800, 64801, 65535, 65536,
    86399, 86400, 86401, 95039, 95040, 95041, cap - 12, cap - 10, cap - 3, cap - 2]);
  for (const stored of storedValues) {
    for (let carry = 0; carry < 100; carry++) {
      const initial = stored * 100 + carry;
      const fill = firstFull(initial, limit, speed);
      const row = fixture(premium, stored, carry);
      for (const ms of boundaries(fill)) {
        const now = at(ms);
        const ticks = Number(BigInt(ms) / 1000n);
        const total = initial + ticks * speed;
        const full = ticks >= fill;
        const balance = full ? cap : Math.trunc(total / 100);
        const progress = full ? 0 : total % 100;
        const wait = full ? null : (fill - ticks) * 1000;
        const actual = calc.calculateCurrentTurns(stored, start, now, rate, cap, carry);
        const fraction = actual >= cap ? 0 : calc.calculateTurnProgress(start, now, rate, carry);
        const remaining = calc.calculateTimeToCapMs(actual, rate, cap, fraction);
        const read = await getTurnState('fixture', now);
        if (actual !== balance || fraction !== progress || remaining !== wait ||
            read.currentTurns !== balance || read.timeToCapMs !== wait ||
            row.currentTurns !== stored || row.regenProgress !== carry) {
          throw new Error(JSON.stringify({ stored, carry, ms, speed, cap, actual, fraction, remaining,
            read, expected: { balance, progress, wait } }));
        }
        counts.reads++;
        if (full) counts.full++;
        else {
          counts.waiting++;
          const filled = total + remaining / 1000 * speed;
          assert.ok(remaining > 0 && remaining % 1000 === 0 && filled >= limit && filled - speed < limit);
        }
        for (const cost of new Set([1, Math.max(1, balance - 1), Math.max(1, balance), balance + 1, 95042])) {
          const after = calc.spendTurns(actual, cost);
          const expected = cost > balance ? null : balance - cost;
          if (after !== expected) throw new Error(JSON.stringify({stored, carry, ms, speed, cap, cost, after, expected}));
          counts[after === null ? 'insufficient' : after === 0 ? 'exact' : 'partial']++;
          rows++;
          if (mode !== '--summary') {
            const fields = mode === '--inputs' ? [stored, carry, ms, speed, cap, cost]
              : [actual, fraction, remaining ?? -1, after ?? -1];
            buffer += [rows, ...fields].join('\t') + '\n';
            if (buffer.length >= 65536) {
              if (!process.stdout.write(buffer)) await once(process.stdout, 'drain');
              buffer = '';
            }
          }
        }
      }
    }
  }
  stats.push(counts);
}
if (buffer) process.stdout.write(buffer);
assert.equal(rows, 765900);
assert.equal(stats[0].reads + stats[1].reads, 155280);

// A returned wait is in whole seconds from the credited snapshot. There may
// already be a fraction of a second on the wall clock since the latest tick.
fixture(false, 64799, 0);
const before = await getTurnState('fixture', at(999));
const tick = await getTurnState('fixture', at(1000));
assert.deepEqual([before.currentTurns, before.timeToCapMs, tick.currentTurns, tick.timeToCapMs],
  [64799, 1000, 64800, null]);

const serviceWrites = [];
for (const [ms, cost, saved, wait] of [[1000, 1, 10, 1000], [9000, 2, 90, 1000]]) {
  const row = fixture(true, 95039, 0);
  const read = await getTurnState('fixture', at(ms));
  assert.deepEqual([read.currentTurns, read.timeToCapMs], [95040, null]);
  const write = await spendPlayerTurnsTx(prisma, 'fixture', cost, at(ms));
  assert.deepEqual([write.previousTurns, row.currentTurns, row.regenProgress, write.timeToCapMs],
    [95040, 95040 - cost, saved, wait]);
  const zeroCarryWait = firstFull(row.currentTurns * 100, 95040 * 100, 110) * 1000;
  serviceWrites.push({ stored: 95039, ms, cost, saved, wait, zeroCarryWait });
}
assert.equal(serviceWrites[1].zeroCarryWait, 2000);
if (mode === '--summary') {
  console.log(JSON.stringify({ revision, node: process.version, stats, rows, mismatches: 0,
    lastMillisecond: { reportedWait: before.timeToCapMs, msUntilFull: 1 }, serviceWrites }, null, 2));
}
