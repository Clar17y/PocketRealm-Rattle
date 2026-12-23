// Persistent synchronous request/response transport for a trusted local worker
// binary. Owns one child_process inside a dedicated worker_thread and uses a
// MessageChannel (with receiveMessageOnPort) plus a 3-slot SharedArrayBuffer
// for bounded Atomics.wait synchronization and single-writer control flags.

import { spawn } from 'node:child_process';
import { isAbsolute } from 'node:path';
import { performance } from 'node:perf_hooks';
import {
  MessageChannel,
  Worker,
  isMainThread,
  receiveMessageOnPort,
  workerData,
} from 'node:worker_threads';

const WORKER_SENTINEL = 'turnbridge.channel.worker.v2';

const DEFAULT_TIMEOUT_MS = 3_000;
const MAX_TIMEOUT_MS = 2_147_483_647;
const MAX_U32 = 4_294_967_295;
const MAX_REQUEST_BYTES = 512;
const MAX_RESPONSE_BYTES = 128;

// Single-writer Int32Array slots in a 12-byte SharedArrayBuffer:
//   SIG_WAKE      (worker -> host): monotonic counter incremented after every
//                                   port.postMessage() or worker finalization.
//   SIG_CLOSED    (worker -> host): 0 -> 1 once worker cleanup is complete.
//   SIG_CLOSE_REQ (host -> worker): 0 = open, 1 = graceful close, 2 = force close.
const SIG_WAKE = 0;
const SIG_CLOSED = 1;
const SIG_CLOSE_REQ = 2;
const SIG_SLOT_COUNT = 3;

const CLOSE_NONE = 0;
const CLOSE_GRACEFUL = 1;
const CLOSE_FORCE = 2;

// Worker lifecycle phases (strictly monotonic: RUNNING -> CLOSING -> CLOSED).
const PHASE_RUNNING = 0;
const PHASE_CLOSING = 1;
const PHASE_CLOSED = 2;

// Bounded shutdown and EOF-correlation budgets (milliseconds).
const GRACEFUL_EOF_MS = 250;
const SIGTERM_WAIT_MS = 150;
const SIGKILL_REAP_MS = 150;
const EOF_EXIT_GRACE_MS = 25;

/**
 * Parse a canonical positive u32 decimal integer from ASCII bytes [start, end).
 * Rejects empty slices, leading zeros, non-digits, zero, and values > MAX_U32.
 * Returns -1 if malformed.
 */
function parsePositiveU32Bytes(bytes, start, end) {
  const len = end - start;
  if (len < 1 || len > 10) return -1;
  const first = bytes[start];
  if (first < 0x31 || first > 0x39) return -1; // '1'..'9'
  let value = first - 0x30;
  for (let i = start + 1; i < end; i++) {
    const b = bytes[i];
    if (b < 0x30 || b > 0x39) return -1; // '0'..'9'
    value = value * 10 + (b - 0x30);
  }
  return value <= MAX_U32 ? value : -1;
}

/**
 * Validate and encode an outbound request line.
 * Requires a single LF-terminated line (<= MAX_REQUEST_BYTES) beginning with a
 * canonical positive u32 sequence word followed by a tab.
 */
function encodeRequestLine(line) {
  let bytes;
  if (typeof line === 'string') {
    if (line.length === 0 || line.length > MAX_REQUEST_BYTES) {
      throw new RangeError(`Request line length out of bounds (1..${MAX_REQUEST_BYTES} bytes)`);
    }
    bytes = Buffer.from(line, 'utf8');
  } else if (line instanceof Uint8Array) {
    bytes = line;
  } else {
    throw new TypeError('Request line must be a string or Uint8Array');
  }

  if (bytes.byteLength === 0 || bytes.byteLength > MAX_REQUEST_BYTES) {
    throw new RangeError(`Request line byte length out of bounds (1..${MAX_REQUEST_BYTES})`);
  }
  if (bytes[bytes.byteLength - 1] !== 0x0a) {
    throw new RangeError('Request line must be terminated by a single LF');
  }

  let tabIdx = -1;
  for (let i = 0; i < bytes.byteLength - 1; i++) {
    const b = bytes[i];
    if (b === 0x0a) {
      throw new RangeError('Request line must not contain embedded LF');
    }
    if (b === 0x00) {
      throw new RangeError('Request line must not contain NUL bytes');
    }
    if (tabIdx === -1 && b === 0x09) {
      tabIdx = i;
    }
  }

  if (tabIdx <= 0) {
    throw new RangeError('Request line must begin with a sequence number followed by a tab');
  }

  const seq = parsePositiveU32Bytes(bytes, 0, tabIdx);
  if (seq < 1) {
    throw new RangeError('Request line sequence must be a canonical positive u32');
  }

  return { bytes, seq };
}

function waitWhileEqual(signal, index, expected, timeoutMs) {
  const deadline = performance.now() + timeoutMs;
  while (Atomics.load(signal, index) === expected) {
    const remaining = deadline - performance.now();
    if (remaining <= 0) return 'timed-out';
    const res = Atomics.wait(signal, index, expected, remaining);
    if (res === 'not-equal') return 'not-equal';
    if (res === 'timed-out' && performance.now() >= deadline) return 'timed-out';
  }
  return 'ok';
}

function formatExitReason(code, sig) {
  return sig !== null
    ? `Turn worker terminated by signal ${sig}`
    : `Turn worker exited with status ${String(code)}`;
}

function formatSpawnError(prefix, err) {
  const code = err && typeof err === 'object' && 'code' in err ? ` (${err.code})` : '';
  const msg = err instanceof Error ? err.message : String(err);
  return `${prefix}${code}: ${msg}`;
}

function closeWorkerPort(port, signal) {
  Atomics.store(signal, SIG_CLOSED, 1);
  Atomics.add(signal, SIG_WAKE, 1);
  Atomics.notify(signal, SIG_CLOSED);
  Atomics.notify(signal, SIG_WAKE);
  try {
    port.close();
  } catch {
    // Ignore already-closed port.
  }
}

// ============================================================================
// Worker Thread Implementation (single centralized state machine)
// ============================================================================

function runWorker({ port, signal, executable, timeoutMs }) {
  const frameBuf = new Uint8Array(MAX_RESPONSE_BYTES);
  let frameLen = 0;

  let child = null;
  let spawned = false;
  let childExited = false;
  let childClosed = false;
  let stdoutEnded = false;
  let phase = PHASE_RUNNING;
  let deferredExitReason = null;

  // Active request: { seq: number, writeDone: boolean, frame: Uint8Array | null }
  let req = null;

  let reqTimer = null;
  let eofTimer = null;
  let shutdownTimer = null;

  function clearTimer(handle) {
    if (handle !== null) clearTimeout(handle);
    return null;
  }

  function clearAllTimers() {
    reqTimer = clearTimer(reqTimer);
    eofTimer = clearTimer(eofTimer);
    shutdownTimer = clearTimer(shutdownTimer);
  }

  function emit(message, transfer) {
    if (phase === PHASE_CLOSED) return;
    try {
      port.postMessage(message, transfer);
    } catch {
      return;
    }
    Atomics.add(signal, SIG_WAKE, 1);
    Atomics.notify(signal, SIG_WAKE);
  }

  function signalChild(sig) {
    if (!child || !spawned || childExited) return;
    try {
      child.kill(sig);
    } catch {
      // Child already exited or cannot be signaled.
    }
  }

  function destroyPipes() {
    if (!child) return;
    for (const stream of [child.stdout, child.stdin]) {
      try {
        if (stream && !stream.destroyed) stream.destroy();
      } catch {
        // Ignore pipe teardown errors.
      }
    }
  }

  function finalize() {
    if (phase === PHASE_CLOSED) return;
    phase = PHASE_CLOSED;
    clearAllTimers();
    closeWorkerPort(port, signal);
  }

  function scheduleShutdown(delayMs, step) {
    shutdownTimer = clearTimer(shutdownTimer);
    shutdownTimer = setTimeout(() => {
      shutdownTimer = null;
      step();
    }, delayMs);
  }

  function escalateKill() {
    if (phase === PHASE_CLOSED || childClosed) {
      finalize();
      return;
    }
    destroyPipes();
    signalChild('SIGKILL');
    scheduleShutdown(Math.min(timeoutMs, SIGKILL_REAP_MS), finalize);
  }

  function beginShutdown(graceful) {
    if (phase === PHASE_CLOSED) return;
    if (phase === PHASE_CLOSING) {
      if (!graceful) escalateKill();
      return;
    }
    phase = PHASE_CLOSING;
    clearAllTimers();
    req = null;
    frameLen = 0;

    if (!child || !spawned || childClosed) {
      finalize();
      return;
    }
    if (!graceful || childExited) {
      escalateKill();
      return;
    }

    // End the child normally via stdin EOF where possible, then escalate.
    try {
      if (child.stdin && !child.stdin.destroyed && !child.stdin.writableEnded) {
        child.stdin.end();
      }
    } catch {
      // Fall through to bounded escalation timers.
    }

    scheduleShutdown(Math.min(timeoutMs, GRACEFUL_EOF_MS), () => {
      if (phase === PHASE_CLOSED || childClosed) {
        finalize();
        return;
      }
      signalChild('SIGTERM');
      scheduleShutdown(Math.min(timeoutMs, SIGTERM_WAIT_MS), escalateKill);
    });
  }

  // Record a terminal channel failure behind any already-committed reply in
  // the MessagePort FIFO queue, then tear down the child with bounded waits.
  function fail(message) {
    if (phase !== PHASE_RUNNING) return;
    emit({ kind: 'error', message });
    beginShutdown(false);
  }

  function scheduleEofFailure(eofMessage) {
    if (childExited) {
      fail(deferredExitReason ?? eofMessage);
      return;
    }
    // Wait briefly for a concurrent child 'exit' event so crashes report the
    // actual exit status/signal instead of generic EOF, while staying bounded
    // if the child closed stdout without exiting.
    eofTimer = clearTimer(eofTimer);
    eofTimer = setTimeout(() => {
      eofTimer = null;
      if (phase === PHASE_RUNNING) {
        fail(eofMessage);
      }
    }, Math.min(timeoutMs, EOF_EXIT_GRACE_MS));
  }

  function tryCompleteRequest() {
    if (phase !== PHASE_RUNNING) return;
    if (req === null || !req.writeDone || req.frame === null) return;

    reqTimer = clearTimer(reqTimer);
    const { seq, frame } = req;
    req = null;

    const closeReq = Atomics.load(signal, SIG_CLOSE_REQ);
    if (closeReq !== CLOSE_NONE) {
      beginShutdown(closeReq === CLOSE_GRACEFUL);
      return;
    }

    // Publish the committed reply independently of future channel health.
    emit({ kind: 'reply', seq, frame }, [frame.buffer]);

    if (deferredExitReason !== null) {
      fail(deferredExitReason);
    } else if (stdoutEnded) {
      scheduleEofFailure('Turn worker closed stdout after completing response');
    }
  }

  function handleStdoutData(chunk) {
    if (phase !== PHASE_RUNNING) return;

    if (req === null || req.frame !== null) {
      fail('Turn worker emitted unsolicited or trailing output');
      return;
    }

    const lfIdx = chunk.indexOf(0x0a);
    if (lfIdx === -1) {
      // Even 128 bytes without LF would require >= 129 bytes once terminated.
      if (frameLen + chunk.length >= MAX_RESPONSE_BYTES) {
        fail(`Turn worker response exceeded ${MAX_RESPONSE_BYTES} bytes`);
        return;
      }
      frameBuf.set(chunk, frameLen);
      frameLen += chunk.length;
      return;
    }

    const totalLen = frameLen + lfIdx + 1;
    if (totalLen > MAX_RESPONSE_BYTES) {
      fail(`Turn worker response exceeded ${MAX_RESPONSE_BYTES} bytes`);
      return;
    }
    if (lfIdx + 1 < chunk.length) {
      fail('Turn worker emitted trailing bytes after response frame');
      return;
    }

    frameBuf.set(chunk.subarray(0, lfIdx + 1), frameLen);
    frameLen = totalLen;

    const tabIdx = frameBuf.subarray(0, frameLen - 1).indexOf(0x09);
    if (tabIdx <= 0) {
      fail('Turn worker returned malformed response sequence');
      return;
    }

    const respSeq = parsePositiveU32Bytes(frameBuf, 0, tabIdx);
    if (respSeq < 1) {
      fail('Turn worker returned malformed response sequence');
      return;
    }
    if (respSeq !== req.seq) {
      fail(`Turn worker sequence mismatch: expected ${req.seq}, got ${respSeq}`);
      return;
    }

    req.frame = frameBuf.slice(0, frameLen);
    frameLen = 0;
    tryCompleteRequest();
  }

  function handleStdoutEnd() {
    if (phase !== PHASE_RUNNING) return;
    stdoutEnded = true;
    if (req !== null && req.frame !== null) {
      return;
    }

    const eofMessage = req !== null && frameLen > 0
      ? 'Turn worker closed stdout with truncated response (missing LF)'
      : 'Turn worker closed stdout unexpectedly (EOF)';

    if (childExited && req !== null && frameLen > 0 && deferredExitReason !== null) {
      fail(`${deferredExitReason} with truncated response (missing LF)`);
      return;
    }
    scheduleEofFailure(eofMessage);
  }

  function handleRequest(msg) {
    if (phase !== PHASE_RUNNING) return;

    const closeReq = Atomics.load(signal, SIG_CLOSE_REQ);
    if (closeReq !== CLOSE_NONE) {
      beginShutdown(closeReq === CLOSE_GRACEFUL);
      return;
    }
    if (req !== null) {
      fail('Turn channel already has a request in flight');
      return;
    }
    if (!child || !spawned || childExited || stdoutEnded) {
      fail(deferredExitReason ?? 'Turn worker is not available (EOF)');
      return;
    }

    req = { seq: msg.seq, writeDone: false, frame: null };
    frameLen = 0;

    reqTimer = setTimeout(() => {
      reqTimer = null;
      if (req !== null) {
        fail(`Turn worker request timed out after ${timeoutMs}ms`);
      }
    }, timeoutMs);

    try {
      child.stdin.write(msg.data, (err) => {
        if (err) {
          fail(`Turn worker stdin write failed: ${err.message}`);
          return;
        }
        if (req !== null) {
          req.writeDone = true;
          tryCompleteRequest();
        }
      });
    } catch (err) {
      fail(
        `Turn worker stdin write threw: ${err instanceof Error ? err.message : String(err)}`,
      );
    }
  }

  function handleClose(graceful) {
    beginShutdown(graceful && phase === PHASE_RUNNING && req === null);
  }

  port.on('message', (msg) => {
    if (!msg || typeof msg !== 'object') return;
    if (msg.kind === 'close') {
      handleClose(Boolean(msg.graceful));
    } else if (msg.kind === 'req') {
      handleRequest(msg);
    }
  });

  port.on('messageerror', () => {
    fail('Channel port message error');
  });

  // Bail out before spawning if the caller already timed out or closed startup.
  if (Atomics.load(signal, SIG_CLOSE_REQ) !== CLOSE_NONE) {
    finalize();
    return;
  }

  try {
    child = spawn(executable, [], {
      shell: false,
      env: {},
      stdio: ['pipe', 'pipe', 'ignore'],
      windowsHide: true,
    });
  } catch (err) {
    fail(formatSpawnError('Turn worker spawn failed', err));
    return;
  }

  child.on('error', (err) => {
    if (phase !== PHASE_RUNNING) {
      finalize();
      return;
    }
    fail(formatSpawnError('Turn worker spawn error', err));
  });

  child.on('spawn', () => {
    spawned = true;
    const closeReq = Atomics.load(signal, SIG_CLOSE_REQ);
    if (phase !== PHASE_RUNNING || closeReq !== CLOSE_NONE) {
      handleClose(closeReq === CLOSE_GRACEFUL);
      return;
    }
    emit({ kind: 'ready' });
  });

  child.stdin.on('error', (err) => {
    if (phase !== PHASE_RUNNING) return;
    fail(`Turn worker stdin error: ${err.message}`);
  });

  child.stdout.on('error', (err) => {
    if (phase !== PHASE_RUNNING) return;
    fail(`Turn worker stdout error: ${err.message}`);
  });

  child.stdout.on('data', handleStdoutData);
  child.stdout.on('end', handleStdoutEnd);

  child.on('exit', (code, sig) => {
    childExited = true;
    if (phase !== PHASE_RUNNING) return;

    const reason = formatExitReason(code, sig);

    // On clean exit (status 0, no signal) during an active request, let any
    // buffered stdout frame or pending stdin.write callback finish so a
    // complete final reply survives while marking the channel non-reusable.
    if (req !== null && code === 0 && sig === null && (!stdoutEnded || req.frame !== null)) {
      deferredExitReason = reason;
      return;
    }

    if (req !== null && req.frame === null && frameLen > 0) {
      fail(`${reason} with truncated response (missing LF)`);
      return;
    }

    fail(reason);
  });

  child.on('close', (code, sig) => {
    childClosed = true;
    childExited = true;
    if (phase !== PHASE_RUNNING) {
      finalize();
      return;
    }

    const reason = formatExitReason(code, sig);
    if (req !== null && req.frame !== null) {
      deferredExitReason ??= reason;
      return;
    }
    if (req !== null && frameLen > 0) {
      fail(`${reason} with truncated response (missing LF)`);
      return;
    }
    fail(reason);
  });
}

// ============================================================================
// Process Cleanup Registry (lazily attached only while channels are open)
// ============================================================================

const activeChannels = new Set();
let processHooksInstalled = false;

function onProcessBeforeExit() {
  for (const closeChannel of Array.from(activeChannels)) {
    closeChannel(true);
  }
}

function onProcessExit() {
  for (const closeChannel of Array.from(activeChannels)) {
    closeChannel(false);
  }
}

function registerActiveChannel(closeChannel) {
  activeChannels.add(closeChannel);
  if (!processHooksInstalled) {
    processHooksInstalled = true;
    process.on('beforeExit', onProcessBeforeExit);
    process.on('exit', onProcessExit);
  }
}

function unregisterActiveChannel(closeChannel) {
  activeChannels.delete(closeChannel);
  if (processHooksInstalled && activeChannels.size === 0) {
    processHooksInstalled = false;
    process.off('beforeExit', onProcessBeforeExit);
    process.off('exit', onProcessExit);
  }
}

// ============================================================================
// Public Synchronous Host API
// ============================================================================

export function openChannel(executable, timeoutMs = DEFAULT_TIMEOUT_MS) {
  if (typeof executable !== 'string' || executable.length === 0 || executable.includes('\0')) {
    throw new TypeError('executable must be a non-empty absolute path without NUL bytes');
  }
  if (!isAbsolute(executable)) {
    throw new TypeError('executable must be an absolute path');
  }
  if (
    typeof timeoutMs !== 'number'
    || !Number.isInteger(timeoutMs)
    || timeoutMs < 1
    || timeoutMs > MAX_TIMEOUT_MS
  ) {
    throw new RangeError(`timeoutMs must be an integer in 1..${MAX_TIMEOUT_MS}`);
  }

  const signal = new Int32Array(new SharedArrayBuffer(SIG_SLOT_COUNT * 4));
  const { port1, port2 } = new MessageChannel();

  let workerFailure = null;
  let workerExited = false;

  const worker = new Worker(new URL(import.meta.url), {
    execArgv: [],
    env: {},
    workerData: {
      sentinel: WORKER_SENTINEL,
      port: port2,
      signal,
      executable,
      timeoutMs,
    },
    transferList: [port2],
  });

  worker.on('error', (err) => {
    workerFailure = err;
  });
  worker.on('exit', (code) => {
    workerExited = true;
    if (code !== 0 && workerFailure === null) {
      workerFailure = new Error(`Turn channel worker thread exited with code ${code}`);
    }
  });

  // Never keep the parent event loop alive solely because a channel is open.
  worker.unref();
  port1.unref();

  let closed = false;
  let teardownDone = false;
  let inFlight = false;
  let terminalError = null;

  function nextMessage(deadlineMs) {
    while (true) {
      // Load SIG_WAKE before checking port1 so no message posted concurrently
      // can cause a lost wakeup in Atomics.wait.
      const wakeBefore = Atomics.load(signal, SIG_WAKE);
      const received = receiveMessageOnPort(port1);
      if (received !== undefined) {
        return { ok: true, message: received.message };
      }
      if (Atomics.load(signal, SIG_CLOSED) !== 0 || workerExited) {
        const trailing = receiveMessageOnPort(port1);
        if (trailing !== undefined) {
          return { ok: true, message: trailing.message };
        }
        return { ok: false, reason: 'closed' };
      }
      const remaining = deadlineMs - performance.now();
      if (remaining <= 0) {
        return { ok: false, reason: 'timeout' };
      }
      Atomics.wait(signal, SIG_WAKE, wakeBefore, remaining);
    }
  }

  function teardown(graceful) {
    if (teardownDone) return;
    teardownDone = true;

    Atomics.store(signal, SIG_CLOSE_REQ, graceful ? CLOSE_GRACEFUL : CLOSE_FORCE);

    if (Atomics.load(signal, SIG_CLOSED) === 0 && !workerExited) {
      try {
        port1.postMessage({ kind: 'close', graceful });
      } catch {
        // Port or worker already closed.
      }

      const budgetMs = graceful
        ? Math.min(timeoutMs, GRACEFUL_EOF_MS)
          + Math.min(timeoutMs, SIGTERM_WAIT_MS)
          + Math.min(timeoutMs, SIGKILL_REAP_MS)
          + 100
        : Math.min(timeoutMs, SIGKILL_REAP_MS) + 150;

      waitWhileEqual(signal, SIG_CLOSED, 0, budgetMs);
    }

    try {
      port1.close();
    } catch {
      // Ignore already-closed port.
    }

    if (Atomics.load(signal, SIG_CLOSED) === 0 && !workerExited) {
      worker.terminate().catch(() => {});
    }
  }

  function closeWithMode(graceful) {
    if (closed) return;
    closed = true;
    unregisterActiveChannel(closeWithMode);
    teardown(graceful && terminalError === null);
  }

  function failTerminal(error) {
    if (terminalError === null) {
      terminalError = error;
    }
    closed = true;
    unregisterActiveChannel(closeWithMode);
    teardown(false);
    return terminalError;
  }

  function workerFailureMessage(fallback) {
    return workerFailure !== null
      ? `Turn channel worker failed: ${workerFailure.message}`
      : fallback;
  }

  // Wait synchronously (bounded) for worker thread and child process startup.
  const initRes = nextMessage(performance.now() + timeoutMs);
  if (!initRes.ok || initRes.message?.kind !== 'ready') {
    let err;
    if (initRes.ok && initRes.message?.kind === 'error') {
      err = new Error(initRes.message.message);
    } else if (!initRes.ok && initRes.reason === 'timeout') {
      err = new Error(`Turn worker startup timed out after ${timeoutMs}ms`);
    } else if (workerFailure !== null) {
      err = new Error(workerFailureMessage('Turn worker failed to start'), { cause: workerFailure });
    } else {
      err = new Error('Turn worker failed to become ready');
    }
    teardown(false);
    throw err;
  }

  registerActiveChannel(closeWithMode);

  function request(line) {
    if (terminalError !== null) {
      throw terminalError;
    }
    if (closed) {
      throw new Error('Turn channel is closed');
    }
    if (inFlight) {
      throw new Error('Turn channel already has a request in flight');
    }

    // Validate caller input before modifying channel state.
    const { bytes, seq } = encodeRequestLine(line);

    if (workerFailure !== null) {
      throw failTerminal(
        new Error(workerFailureMessage('Turn channel worker failed'), { cause: workerFailure }),
      );
    }

    // Drain any unsolicited output or asynchronous exit error before sending.
    const pre = receiveMessageOnPort(port1);
    if (pre !== undefined) {
      const msg = pre.message?.kind === 'error'
        ? pre.message.message
        : 'Turn worker emitted unexpected message while idle';
      throw failTerminal(new Error(msg));
    }
    if (Atomics.load(signal, SIG_CLOSED) !== 0 || workerExited) {
      throw failTerminal(new Error(workerFailureMessage('Turn worker is no longer healthy')));
    }

    inFlight = true;
    try {
      try {
        port1.postMessage({ kind: 'req', seq, data: bytes });
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        throw failTerminal(new Error(`Turn channel worker unavailable: ${msg}`));
      }

      const res = nextMessage(performance.now() + timeoutMs);
      if (!res.ok) {
        if (res.reason === 'timeout') {
          throw failTerminal(new Error(`Turn worker request timed out after ${timeoutMs}ms`));
        }
        throw failTerminal(new Error(workerFailureMessage('Turn worker request failed')));
      }

      const msg = res.message;
      if (msg && msg.kind === 'reply') {
        if (
          msg.seq !== seq
          || !(msg.frame instanceof Uint8Array)
          || msg.frame.byteLength === 0
          || msg.frame.byteLength > MAX_RESPONSE_BYTES
        ) {
          throw failTerminal(new Error('Turn worker returned invalid reply payload'));
        }
        return Buffer.from(msg.frame.buffer, msg.frame.byteOffset, msg.frame.byteLength);
      }

      const errMsg = msg && msg.kind === 'error'
        ? msg.message
        : workerFailureMessage('Turn worker request failed');
      throw failTerminal(new Error(errMsg));
    } finally {
      inFlight = false;
    }
  }

  function close() {
    closeWithMode(true);
  }

  return { request, close };
}

// Only enter the worker loop when explicitly launched by openChannel() with
// our internal sentinel. Safe to import on the main thread, under Vitest, or
// inside any unrelated worker_thread.
if (
  !isMainThread
  && workerData !== null
  && typeof workerData === 'object'
  && workerData.sentinel === WORKER_SENTINEL
  && workerData.signal instanceof Int32Array
  && typeof workerData.executable === 'string'
  && workerData.port
) {
  try {
    runWorker(workerData);
  } catch (err) {
    const { port, signal } = workerData;
    const msg = `Turn channel worker startup threw: ${err instanceof Error ? err.message : String(err)}`;
    try {
      port.postMessage({ kind: 'error', message: msg });
    } catch {
      // Ignore if port is unusable.
    }
    closeWorkerPort(port, signal);
  }
}
