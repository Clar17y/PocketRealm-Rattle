import { spawnSync } from 'node:child_process';
import { statSync } from 'node:fs';
import { openChannel } from './channel.mjs';
import { isAbsolute } from 'node:path';

// Verified defaults from pinned packages/shared/src/constants/gameConstants.ts
// (commit 49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31).
const DEFAULT_REGEN_RATE = 1;
const DEFAULT_BANK_CAP = 64_800;

const MAX_U32 = 4_294_967_295;
const MAX_U32_BIGINT = BigInt(MAX_U32);
const MAX_ELAPSED_MS = 31_536_000_999n;
const MAX_CARRY = 99;
// One extra backward tick and rate 110 give the largest signed change.
const MAX_CREDIT = 34_689_602n;
const MAX_WAIT_MS = 2n * MAX_U32_BIGINT * 1000n;

const WORKER_TIMEOUT_MS = 3_000;
const WORKER_MAX_BUFFER = 1024;
const MAX_RESPONSE_BYTES = 128;
const RESPONSE_LINE_RE = /^(0|[1-9][0-9]*)\t(0|[1-9][0-9]*)\t(0|[1-9][0-9]*)\t(0|[1-9][0-9]*)\n$/;

const f64View = new DataView(new ArrayBuffer(8));
const counts: number[] = [0, 0, 0, 0, 0, 0];
let nextSequence = 1;

interface WorkerReply {
  status: 0 | 1 | 2;
  pos: bigint;
  neg: bigint;
}

function resolveWorkerPath(): string {
  const worker = process.env.RATTLE_TURN_WORKER;
  if (typeof worker !== 'string' || worker.length === 0 || worker.includes('\0')) {
    throw new Error('RATTLE_TURN_WORKER must be set to an absolute executable path');
  }
  if (!isAbsolute(worker)) {
    throw new Error('RATTLE_TURN_WORKER must be an absolute path');
  }
  let stat;
  try {
    stat = statSync(worker);
  } catch (error) {
    throw new Error(`RATTLE_TURN_WORKER is not accessible: ${worker}`, { cause: error });
  }
  if (!stat.isFile()) {
    throw new Error(`RATTLE_TURN_WORKER must refer to a regular file: ${worker}`);
  }
  return worker;
}

function encodeElapsed(lastRegenAt: Date, now: Date): [number, number] {
  if (!(lastRegenAt instanceof Date) || !(now instanceof Date)) {
    throw new TypeError('Expected Date arguments');
  }
  const lastMs = lastRegenAt.getTime();
  const nowMs = now.getTime();
  if (!Number.isSafeInteger(lastMs) || !Number.isSafeInteger(nowMs)) {
    throw new RangeError('Invalid Date timestamp');
  }
  const diff = BigInt(nowMs) - BigInt(lastMs);
  const backward = diff < 0n ? 1 : 0;
  const magnitude = diff < 0n ? -diff : diff;
  if (magnitude > MAX_ELAPSED_MS) {
    throw new RangeError('Elapsed milliseconds out of contract range');
  }
  return [backward, Number(magnitude)];
}

function encodeRate(regenRate: number): number {
  if (regenRate === 1) return 0;
  if (regenRate === 1.1) return 1;
  throw new RangeError(`Unsupported regenRate: ${String(regenRate)}`);
}

function encodeCarry(regenProgress: number): number {
  if (
    typeof regenProgress !== 'number'
    || !Number.isInteger(regenProgress)
    || regenProgress < 0
    || regenProgress > MAX_CARRY
  ) {
    throw new RangeError(`Invalid regenProgress: ${String(regenProgress)}`);
  }
  return regenProgress === 0 ? 0 : regenProgress;
}

function encodeCap(bankCap: number): number {
  if (
    typeof bankCap !== 'number'
    || !Number.isInteger(bankCap)
    || bankCap < 1
    || bankCap > MAX_U32
  ) {
    throw new RangeError(`Invalid bankCap: ${String(bankCap)}`);
  }
  return bankCap;
}

function encodeSignedBalance(value: number, label: string): [number, number] {
  if (
    typeof value !== 'number'
    || !Number.isInteger(value)
    || Math.abs(value) > MAX_U32
  ) {
    throw new RangeError(`Invalid ${label}: ${String(value)}`);
  }
  if (value < 0) return [0, -value];
  return [value === 0 ? 0 : value, 0];
}

function encodeSpendCost(amount: number): number {
  if (typeof amount !== 'number' || !Number.isInteger(amount) || amount > MAX_U32) {
    throw new RangeError(`Invalid spend amount: ${String(amount)}`);
  }
  return amount <= 0 ? 0 : amount;
}

function encodeBinary64Bits(value: number, label: string): bigint {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new RangeError(`Expected finite binary64 ${label}`);
  }
  f64View.setFloat64(0, value, false);
  return f64View.getBigUint64(0, false);
}

function oneShot(worker: string, requestLine: string): Buffer {
  const result = spawnSync(worker, [], {
    input: requestLine,
    shell: false,
    env: {},
    stdio: ['pipe', 'pipe', 'ignore'],
    timeout: WORKER_TIMEOUT_MS,
    maxBuffer: WORKER_MAX_BUFFER,
    killSignal: 'SIGKILL',
    windowsHide: true,
  });

  if (result.error) {
    throw new Error(`Turn worker execution failed: ${result.error.message}`, {
      cause: result.error,
    });
  }
  if (result.signal !== null) {
    throw new Error(`Turn worker terminated by signal ${result.signal}`);
  }
  if (result.status !== 0) {
    throw new Error(`Turn worker exited with status ${String(result.status)}`);
  }
  return result.stdout;
}

function decodeReply(bytes: Buffer, sequence: number): WorkerReply {
  if (!Buffer.isBuffer(bytes)) {
    throw new Error('Turn worker produced no stdout buffer');
  }
  if (bytes.length === 0 || bytes.length > MAX_RESPONSE_BYTES) {
    throw new Error(`Turn worker response length out of bounds: ${bytes.length}`);
  }

  const raw = bytes.toString('latin1');
  const match = RESPONSE_LINE_RE.exec(raw);
  if (!match) {
    throw new Error('Turn worker returned malformed response frame');
  }

  const respSequence = BigInt(match[1]);
  if (respSequence !== BigInt(sequence)) {
    throw new Error(`Turn worker sequence mismatch: expected ${sequence}, got ${match[1]}`);
  }

  const rawStatus = BigInt(match[2]);
  if (rawStatus !== 0n && rawStatus !== 1n && rawStatus !== 2n) {
    throw new Error(`Turn worker returned invalid status: ${match[2]}`);
  }
  const status = Number(rawStatus) as 0 | 1 | 2;
  const pos = BigInt(match[3]);
  const neg = BigInt(match[4]);

  if (status !== 0) {
    if (pos !== 0n || neg !== 0n) {
      throw new Error('Turn worker returned nonzero magnitude with nonzero status');
    }
  } else if (pos !== 0n && neg !== 0n) {
    throw new Error('Turn worker returned simultaneous positive and negative magnitudes');
  }

  return { status, pos, neg };
}

type Channel = ReturnType<typeof openChannel>;
let live: { worker: string; connection: Channel } | undefined;

export function closeTurnWorker(): void {
  const previous = live;
  live = undefined;
  previous?.connection.close();
}

function exchange(worker: string, request: string): Buffer {
  const mode = process.env.RATTLE_TURN_MODE ?? 'oneshot';
  if (live && (live.worker !== worker || mode !== 'persistent')) {
    throw new Error('Close the active turn worker before changing its configuration');
  }
  if (mode === 'oneshot') return oneShot(worker, request);
  if (mode !== 'persistent') throw new Error('Expected oneshot or persistent mode');
  live ??= {worker, connection:openChannel(worker, WORKER_TIMEOUT_MS)};
  return live.connection.request(request);
}

function callWorker<T>(
  op: 1 | 2 | 3 | 4 | 5 | 6,
  operands: (number | bigint)[],
  validate: (reply: WorkerReply) => T,
): T {
  const sequence = nextSequence;
  nextSequence = sequence === MAX_U32 ? 1 : sequence + 1;
  while (operands.length < 7) operands.push(0);
  const line = [sequence, op, ...operands].join('\t') + '\n';
  try {
    const raw = exchange(resolveWorkerPath(), line);
    const result = validate(decodeReply(raw, sequence));
    counts[op - 1] += 1;
    return result;
  } catch (error) {
    // A structurally valid frame with an invalid result also ends this session.
    closeTurnWorker();
    throw error;
  }
}

function signedResult(reply: WorkerReply, max: bigint, debt: bigint): number {
  if (reply.status !== 0 || reply.pos > max || reply.neg > debt) {
    throw new Error('Turn worker returned unexpected status or magnitude');
  }
  return Number(reply.pos) - Number(reply.neg);
}

function timeInputs(last: Date, now: Date, rate: number, carry: number): number[] {
  return [...encodeElapsed(last, now), encodeRate(rate), encodeCarry(carry)];
}

/** Successful native protocol replies per operation, including valid nulls and spend errors. */
export function nativeCounts(): readonly number[] {
  return counts.slice();
}

export function calculateAccruedTurns(
  lastRegenAt: Date,
  now: Date = new Date(),
  regenRate: number = DEFAULT_REGEN_RATE,
  regenProgress: number = 0,
): number {
  return callWorker(1, timeInputs(lastRegenAt, now, regenRate, regenProgress),
    reply => signedResult(reply, MAX_CREDIT, MAX_CREDIT));
}

export function calculateTurnProgress(
  lastRegenAt: Date,
  now: Date = new Date(),
  regenRate: number = DEFAULT_REGEN_RATE,
  regenProgress: number = 0,
): number {
  return callWorker(2, timeInputs(lastRegenAt, now, regenRate, regenProgress), reply => {
    if (reply.status !== 0 || reply.neg !== 0n || reply.pos > BigInt(MAX_CARRY)) {
      throw new Error('Unexpected status or progress outside 0..99');
    }
    return Number(reply.pos);
  });
}

export function calculateCurrentTurns(
  storedTurns: number,
  lastRegenAt: Date,
  now: Date = new Date(),
  regenRate: number = DEFAULT_REGEN_RATE,
  bankCap: number = DEFAULT_BANK_CAP,
  regenProgress: number = 0,
): number {
  const operands = [
    ...encodeSignedBalance(storedTurns, 'storedTurns'), ...encodeElapsed(lastRegenAt, now),
    encodeRate(regenRate), encodeCap(bankCap), encodeCarry(regenProgress),
  ];
  return callWorker(3, operands,
    reply => signedResult(reply, BigInt(bankCap), MAX_U32_BIGINT + MAX_CREDIT));
}

export function calculateTimeToCapMs(
  currentTurns: number,
  regenRate: number = DEFAULT_REGEN_RATE,
  bankCap: number = DEFAULT_BANK_CAP,
  regenProgress: number = 0,
): number | null {
  const operands = [
    ...encodeSignedBalance(currentTurns, 'currentTurns'), encodeRate(regenRate),
    encodeCap(bankCap), encodeCarry(regenProgress),
  ];
  return callWorker(4, operands, reply => {
    if (reply.status !== (currentTurns >= bankCap ? 1 : 0)) {
      throw new Error('Unexpected status for calculateTimeToCapMs');
    }
    if (reply.status === 1) return null;
    if (reply.neg !== 0n || reply.pos === 0n || reply.pos > MAX_WAIT_MS || reply.pos % 1000n !== 0n) {
      throw new Error('Turn worker returned invalid timeToCapMs magnitude');
    }
    return Number(reply.pos);
  });
}

export function spendTurns(currentTurns: number, amount: number): number | null {
  const balance = encodeSignedBalance(currentTurns, 'currentTurns');
  const cost = encodeSpendCost(amount);
  const remaining = callWorker(5, [...balance, cost], reply => {
    const expected = cost === 0 ? 2 : currentTurns < cost ? 1 : 0;
    if (reply.status !== expected) {
      throw new Error(`Expected worker status ${expected} for spendTurns, got ${reply.status}`);
    }
    if (reply.status !== 0) return null;
    if (reply.neg !== 0n || reply.pos + BigInt(cost) !== BigInt(currentTurns)) {
      throw new Error('Turn worker returned invalid remaining balance');
    }
    return Number(reply.pos);
  });
  // This is an expected application error. The channel remains usable.
  if (cost === 0) throw new Error('Turn amount must be positive');
  return remaining;
}

export function isValidTurnAmount(amount: number, min: number, max: number): boolean {
  const operands = [
    encodeBinary64Bits(amount, 'amount'), encodeBinary64Bits(min, 'min'), encodeBinary64Bits(max, 'max'),
  ];
  return callWorker(6, operands, reply => {
    if (reply.status !== 0 || reply.neg !== 0n || reply.pos > 1n) {
      throw new Error('Unexpected status or non-boolean value for isValidTurnAmount');
    }
    return reply.pos === 1n;
  });
}
