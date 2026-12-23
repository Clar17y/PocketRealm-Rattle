import assert from 'node:assert/strict';
import { ChildProcess } from 'node:child_process';
import { getEventListeners, once } from 'node:events';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { DuelWorker } from './client.mjs';

const fixture = fileURLToPath(new URL('./fixtures/worker.mjs', import.meta.url));

function start(t, scenario = 'normal', ...args) {
  // Observe real pipe and close events without exposing handles in the client API.
  const spawn = t.mock.method(ChildProcess.prototype, 'spawn', { times: 1 });
  const worker = new DuelWorker(process.execPath, [fixture, scenario, ...args.map(String)]);
  const child = spawn.mock.calls[0].this;
  t.after(() => worker.close());
  return { worker, child };
}

function batch(rounds = [2]) {
  const storage = new Uint16Array(822 * rounds.length + 7).fill(65535);
  const input = storage.subarray(3, -4).fill(0);
  for (const [i, n] of rounds.entries()) {
    input.set([1,100,0,30,0,100,1,60,0,14, 100,0,100,0,100,0,60,60,14,0, n,999], i * 822);
    input[i * 822 + 821] = 999 - i;
  }
  return input;
}

function expected(rounds, mode) {
  return rounds.map((n, i) => {
    const row = [1,n,2 + n * 8,999 - i];
    if (mode) {
      for (let r = 1; r <= n; r++) {
        row.push(11,0,1,1,r,0,0,0,100,Number(r < n),0,100,r,0);
      }
    } else {
      row.push(100,0,0,100,n,0);
    }
    return Uint32Array.from(row);
  });
}

async function retired(worker) {
  await assert.rejects(worker.run(batch(), 0));
  await Promise.all([worker.close(), worker.close()]);
  await assert.rejects(worker.run(batch(), 1));
}

// Rechunk a bounded reply on the real stream. OS pipes can merge or split
// adjacent writes, even when the peer deliberately fragments the message.
function rechunk(t, stream, size) {
  const emit = stream.emit;
  const buffer = Buffer.alloc(size);
  let offset = 0;
  return t.mock.method(stream, 'emit', function(event, ...args) {
    if (event !== 'data') return emit.call(this, event, ...args);
    const [chunk] = args;
    for (let i = 0; i < chunk.length;) {
      const n = chunk.copy(buffer, offset, i);
      offset += n;
      i += n;
      if (offset === size) {
        emit.call(this, 'data', Buffer.from(buffer));
        offset = 0;
      }
    }
    return true;
  });
}

test('fragmented headers and bodies, mixed batches and persistent sequence', async t => {
  const { worker, child } = start(t, 'fragment');
  const split = rechunk(t, child.stdout, 1);
  const rounds = [1, 2, 99];
  const input = batch(rounds);
  const first = worker.run(input, 0);
  input.fill(0);
  const results = await first;
  assert.deepEqual(results, expected(rounds, 0));
  split.mock.restore();
  assert.deepEqual(await worker.run(batch(rounds), 1), expected(rounds, 1));
  assert.deepEqual(await worker.run(batch([1]), 0), expected([1], 0));
  assert.deepEqual(results, expected(rounds, 0));
  await worker.close();
  assert.equal(child.exitCode, 0);
});

test('128 full traces fill 719360 body bytes and preserve row order', async t => {
  const { worker } = start(t);
  const rounds = Array(128).fill(100);
  const rows = await worker.run(batch(rounds), 1);
  assert.equal(rows.reduce((n, row) => n + 4 + row.byteLength, 0), 719360);
  assert.deepEqual(rows, expected(rounds, 1));
  assert.deepEqual(await worker.run(batch(rounds), 0), expected(rounds, 0));
});

test('invalid arguments and pre-abort never write or consume the sequence', async t => {
  const { worker, child } = start(t);
  const write = t.mock.method(child.stdin, 'write');
  for (const input of [null, [], new Uint32Array(822), new Uint16Array(0),
    new Uint16Array(821), new Uint16Array(823), batch(Array(129).fill(1))]) {
    await assert.rejects(worker.run(input, 0), /Uint16Array|size/);
  }
  for (const mode of [-1, 2, false, '1', undefined, NaN]) {
    await assert.rejects(worker.run(batch(), mode), /mode/);
  }
  for (const options of [null, [], 1, { signal: null }, { signal: {} },
    ...[0, -1, 0.5, NaN, Infinity, '5', 2147483648].map(timeoutMs => ({ timeoutMs }))]) {
    await assert.rejects(worker.run(batch(), 0, options), /options|AbortSignal|timeout/);
  }
  for (const side of [0, 10]) {
    for (const [field, value] of [[0,0],[0,101],[1,101],[2,101],[3,31],[4,101],
      [5,101],[6,0],[6,61],[7,0],[7,61],[8,15],[9,15]]) {
      const input = batch([1, 2]);
      input[822 + side + field] = value;
      await assert.rejects(worker.run(input, 1), /fighter/);
    }
  }
  for (const index of [20, 821, 822 + 821]) {
    const input = batch([1, 1]);
    input[index] = 1000;
    await assert.rejects(worker.run(input, 0), /draw code/);
  }
  await assert.rejects(worker.run(batch(), 1, { signal: AbortSignal.abort() }), { name: 'AbortError' });
  assert.equal(write.mock.callCount(), 0);
  assert.deepEqual(await worker.run(batch(), 0), expected([2], 0));
});

test('busy rejection and abort after success leave the next request intact', async t => {
  const { worker } = start(t);
  const controller = new AbortController();
  const { signal } = controller;
  const first = worker.run(batch(), 1, { signal });
  await assert.rejects(worker.run(batch(), 0), /busy/);
  assert.deepEqual(await first, expected([2], 1));
  assert.equal(getEventListeners(signal, 'abort').length, 0);
  const next = worker.run(batch(), 0);
  controller.abort();
  assert.deepEqual(await next, expected([2], 0));
});

// Word indices include the five header words and the record length at 5.
for (const [name, mode, error, ...edits] of [
  ['magic', 0, /header/, 0, 0],
  ['sequence', 1, /header/, 1, 0],
  ['count', 0, /header/, 2, 2],
  ['mode', 1, /header/, 3, 0],
  ['summary bytes', 0, /size/, 4, 48],
  ['short trace', 1, /size/, 4, 72],
  ['oversized trace', 1, /size/, 4, 0xffffffff],
  ['unaligned trace', 1, /size/, 4, 131],
  ['partial round', 1, /size/, 4, 128],
  ['summary width', 0, /length/, 5, 9],
  ['trace width', 1, /length/, 5, 0xffffffff],
  ['rounds disagree with width', 1, /length/, 7, 1],
  ['excess words', 1, /Excess/, 5, 18, 7, 1, 8, 2, 19, 0],
  ['zero rounds', 0, /rounds/, 7, 0],
  ['too many rounds', 0, /rounds/, 7, 101],
  ['zero outcome', 1, /outcome/, 6, 0],
  ['unknown outcome', 0, /outcome/, 6, 4],
  ['missing initiative draws', 0, /draw count/, 8, 1],
  ['too many draws for two rounds', 1, /draw count/, 8, 19],
  ['summary HP', 0, /balance/, 10, 101],
  ['summary mana', 0, /balance/, 15, 101],
  ['early stamina', 1, /balance/, 20, 101],
  ['final mana', 1, /balance/, 37, 101],
  ['A wins with both dead', 0, /HP/, 10, 0],
  ['B wins with B dead', 1, /HP/, 6, 2],
  ['early live draw', 0, /HP/, 6, 3, 11, 1],
  ['draw with one dead', 1, /HP/, 6, 3],
  ['early knockout', 1, /knockout/, 19, 0],
  ['missing action', 1, /action/, 10, 12],
  ['unavailable potion', 1, /action/, 25, 14],
  ['nonbinary flag', 1, /flags/, 12, 2],
  ['early skipped actor', 1, /flags/, 13, 0],
  ['skipped winner', 1, /flags/, 26, 0],
  ['neither executed', 1, /flags/, 26, 0, 27, 0],
]) {
  test(`reject malformed ${name} and retire`, async t => {
    const { worker } = start(t, 'edit', ...edits);
    await assert.rejects(worker.run(batch(), mode), error);
    await retired(worker);
  });
}

test('legal terminal states include both kinds of draw and either actor order', async t => {
  for (const [mode, rounds, ...edits] of [
    [0, 100, 6, 3, 11, 99, 8, 2],
    [1, 2, 6, 3, 32, 0],
    [1, 2, 6, 2, 26, 0, 32, 0, 33, 100],
    [1, 2, 27, 0],
  ]) {
    const { worker } = start(t, 'edit', ...edits);
    const rows = expected([rounds], mode);
    for (let i = 0; i < edits.length; i += 2) rows[0][edits[i] - 6] = edits[i+1];
    assert.deepEqual(await worker.run(batch([rounds]), mode), rows);
    await worker.close();
  }
});

test('excess byte in one read, unsolicited data and stale sequence retire the stream', async t => {
  const extra = start(t, 'extra');
  rechunk(t, extra.child.stdout, 20 + 44 + 1);
  await assert.rejects(extra.worker.run(batch(), 0), /Excess/);
  await retired(extra.worker);
  const noise = start(t, 'noise');
  await once(noise.child, 'close');
  await assert.rejects(noise.worker.run(batch(), 0), /Unsolicited/);
  const stale = start(t, 'stale').worker;
  await stale.run(batch(), 1);
  await assert.rejects(stale.run(batch(), 1), /header/);
  await retired(stale);
});

test('a malformed second record rejects the whole batch', async t => {
  const { worker } = start(t, 'edit', 5 + 19, 18);
  await assert.rejects(worker.run(batch([1, 2]), 1), /length/);
  await retired(worker);
});

test('missing reply, truncated header and body, or unsuccessful exit', async t => {
  for (const args of [['truncate', 0], ['truncate', 19], ['truncate', 20], ['truncate', -1], ['exit']]) {
    const { worker } = start(t, ...args);
    await assert.rejects(worker.run(batch(), 1), /end|exit|closed/i);
    await retired(worker);
  }
});

test('complete final reply survives clean process exit, then no reuse', async t => {
  const { worker, child } = start(t, 'final');
  const closed = once(child, 'close');
  const rounds = Array(128).fill(100);
  assert.deepEqual(await worker.run(batch(rounds), 1), expected(rounds, 1));
  assert.deepEqual(await closed, [0, null]);
  await retired(worker);
});

test('missing executable rejects and concurrent close waits for spawn failure', async () => {
  const worker = new DuelWorker(fixture + '.missing');
  await assert.rejects(worker.run(batch(), 0), /ENOENT|spawn|pipe/i);
  await retired(worker);
  const other = new DuelWorker(fixture + '.missing');
  await Promise.all([other.close(), other.close()]);
});

test('abort during a partial response, close twice and recover on a fresh process', async t => {
  const { worker, child } = start(t, 'stall');
  const controller = new AbortController();
  const { signal } = controller;
  const received = once(child.stdout, 'data');
  const pending = worker.run(batch(), 1, { signal });
  await received;
  controller.abort();
  const closing = Promise.all([worker.close(), worker.close()]);
  await assert.rejects(pending, { name: 'AbortError' });
  assert.equal(getEventListeners(signal, 'abort').length, 0);
  await closing;
  await retired(worker);
  assert.deepEqual(await start(t).worker.run(batch(), 0), expected([2], 0));
});

test('abort wins when the reply is already queued for delivery', async t => {
  const { worker, child } = start(t);
  const controller = new AbortController();
  child.stdout.prependOnceListener('data', () => controller.abort(null));
  await assert.rejects(worker.run(batch(), 0, { signal: controller.signal }), e => e === null);
  await retired(worker);
});

test('complete reply waits for write success and cannot mask a late write error', async t => {
  for (const failure of [null, new Error('late write error')]) {
    const { worker, child } = start(t);
    const write = child.stdin.write.bind(child.stdin);
    const { promise, resolve } = Promise.withResolvers();
    t.mock.method(child.stdin, 'write', (frame, callback) =>
      write(frame, error => resolve(() => callback(error ?? failure))), { times: 1 });
    rechunk(t, child.stdout, 20 + 44);
    const reply = once(child.stdout, 'data');
    const pending = worker.run(batch(), 0);
    const [finishWrite] = await Promise.all([promise, reply]);
    await assert.rejects(worker.run(batch(), 1), /busy/);
    finishWrite();
    if (failure) {
      await assert.rejects(pending, failure);
      await retired(worker);
    } else {
      assert.deepEqual(await pending, expected([2], 0));
      await worker.close();
    }
  }
});

test('timeout retires a live worker and removes the cancellation listener', async t => {
  const { worker, child } = start(t, 'ignore');
  await worker.run(batch(), 0);
  const { signal } = new AbortController();
  const closed = once(child, 'close');
  await assert.rejects(worker.run(batch(), 0, { timeoutMs: 30, signal }), /timed out/);
  assert.equal(getEventListeners(signal, 'abort').length, 0);
  await closed;
  await retired(worker);
});

test('close waits for actual closure even when idle and stdin is ignored', async t => {
  const { worker, child } = start(t, 'ignore');
  await worker.run(batch(), 0);
  let closed = false;
  child.once('close', () => { closed = true; });
  await Promise.all([worker.close(), worker.close()]);
  assert.ok(closed);
  await retired(worker);
});

test('close during backpressure wins over subsequent cancellation', async t => {
  const { worker, child } = start(t, 'ignore');
  await worker.run(batch(), 0);
  const controller = new AbortController();
  const { signal } = controller;
  // Hold the write in Node as even a max batch may fit in a kernel pipe.
  child.stdin.cork();
  const pending = worker.run(batch(Array(128).fill(100)), 1, { signal });
  assert.ok(child.stdin.writableNeedDrain);
  let closed = false;
  child.once('close', () => { closed = true; });
  const closing = Promise.all([worker.close(), worker.close()]);
  controller.abort();
  await assert.rejects(pending, /closed/);
  await closing;
  assert.ok(closed);
  await retired(worker);
});

test('write failure, broken pipe and read error each retire the child', async t => {
  for (const failure of ['throw', 'callback', 'stdin', 'stdout']) {
    const { worker, child } = start(t, 'stall');
    const error = Object.assign(new Error('pipe failure'), { code: 'EPIPE' });
    if (failure === 'throw' || failure === 'callback') {
      t.mock.method(child.stdin, 'write', (frame, callback) => {
        if (failure === 'throw') throw error;
        queueMicrotask(() => callback(error));
        return false;
      });
    }
    const pending = worker.run(batch(), 0);
    if (failure === 'stdin' || failure === 'stdout') child[failure].destroy(error);
    await assert.rejects(pending, { code: 'EPIPE' });
    await retired(worker);
  }
});
