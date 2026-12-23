// Interrupt the real native path at each side of a conditional service write.
// The store makes an accepted write visible immediately, without an enclosing transaction.
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, symlinkSync, unlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { isAbsolute, join } from 'node:path';
import { load, store } from './service.mjs';

const binary = process.env.RATTLE_TURN_WORKER;
assert.ok(binary && isAbsolute(binary));
const { calculator, service, prisma } = await load('rattle');
const now = new Date('2026-01-10T14:33:21.900Z');

async function probe(mode, kind, afterWrite) {
  const dir = mkdtempSync(join(tmpdir(), 'turnbridge-outage-'));
  const worker = join(dir, 'worker');
  process.env.RATTLE_TURN_MODE = mode;
  process.env.RATTLE_TURN_WORKER = worker;
  const db = store({currentTurns:10, regenProgress:0, lastRegenAt:now});
  Object.assign(prisma, db.client);
  const update = prisma.turnBank.updateMany;
  const spend = kind === 'spend';
  const call = () => service[spend ? 'spendPlayerTurns' : 'refundPlayerTurns']('synthetic', 3, now);
  const delta = spend ? -3 : 3;
  const before = calculator.nativeCounts();
  try {
    if (afterWrite) {
      symlinkSync(binary, worker);
      prisma.turnBank.updateMany = async request => {
        const result = await update(request);
        assert.equal(result.count, 1);
        unlinkSync(worker);
        return result;
      };
    }
    await assert.rejects(call(), /RATTLE_TURN_WORKER is not accessible/);
    const accepted = db.calls.writes.length;
    const stored = db.stored().currentTurns;
    const counts = calculator.nativeCounts().map((n, i) => n - before[i]);
    assert.equal(accepted, Number(afterWrite));
    assert.equal(stored, 10 + delta * accepted);
    assert.deepEqual(counts, afterWrite ? [0,1,1,0,Number(spend),0] : [0,0,0,0,0,0]);

    // Only the probe retries. The adapter must not silently retry or fall back.
    prisma.turnBank.updateMany = update;
    symlinkSync(binary, worker);
    const receipt = await call();
    assert.equal(receipt.previousTurns, stored);
    assert.equal(receipt.currentTurns, stored + delta);
    assert.equal(db.stored().currentTurns, receipt.currentTurns);
    assert.deepEqual(db.calls.writes.map(w => w.count), Array(accepted + 1).fill(1));
    return {mode, kind, afterWrite, accepted, stored, counts, afterRetry:receipt.currentTurns};
  } finally {
    calculator.closeTurnWorker();
    rmSync(dir, {recursive:true, force:true});
  }
}

const results = [];
for (const mode of ['oneshot', 'persistent']) {
  for (const kind of ['spend', 'refund']) {
    for (const after of [false, true]) results.push(await probe(mode, kind, after));
  }
}
console.log(JSON.stringify(results, null, 2));
