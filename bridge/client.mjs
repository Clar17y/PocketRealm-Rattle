import { spawn } from 'node:child_process';
import { addAbortListener } from 'node:events';
import { endianness } from 'node:os';
import { isUint16Array } from 'node:util/types';

const fightSize = 822;
const bigEndian = endianness() === 'BE';

function pack(input, mode, sequence) {
  if (mode !== 0 && mode !== 1) throw new RangeError('Invalid duel mode');
  if (!isUint16Array(input)) throw new TypeError('Expected a Uint16Array');
  const count = input.length / fightSize;
  if (!Number.isInteger(count) || count < 1 || count > 128) {
    throw new RangeError('Invalid duel batch size');
  }

  // Own one bounded snapshot even if the caller reuses a subarray during I/O.
  const frame = Buffer.allocUnsafeSlow(16 + count * fightSize * 2);
  frame.writeUInt32LE(0x314c5544, 0);
  frame.writeUInt32LE(sequence, 4);
  frame.writeUInt32LE(count, 8);
  frame.writeUInt32LE(mode, 12);
  const words = new Uint16Array(frame.buffer, 16);
  words.set(input);
  for (let start = 0; start < words.length; start += fightSize) {
    for (let i = start; i < start + 20; i += 10) {
      if (!words[i] || words[i] > 100 || words[i+1] > 100 || words[i+2] > 100 ||
          words[i+3] > 30 || words[i+4] > 100 || words[i+5] > 100 ||
          !words[i+6] || words[i+6] > words[i+7] || words[i+7] > 60 ||
          words[i+8] > 14 || words[i+9] > 14) {
        throw new RangeError('Invalid fighter');
      }
    }
    for (let i = start + 20; i < start + fightSize; i++) {
      if (words[i] > 999) throw new RangeError('Invalid draw code');
    }
  }
  if (bigEndian) frame.subarray(16).swap16();
  return { frame, count };
}

function bodySize({ header, sequence, count, mode }) {
  const bytes = header.readUInt32LE(16);
  if (header.readUInt32LE(0) !== 0x31534e41 || header.readUInt32LE(4) !== sequence ||
      header.readUInt32LE(8) !== count || header.readUInt32LE(12) !== mode) {
    throw new Error('Mismatched duel reply header');
  }
  // Each additional trace round adds fourteen words to the one-round minimum.
  if (mode === 0 ? bytes !== 44 * count :
      bytes < 76 * count || bytes > 5620 * count || (bytes - 76 * count) % 56 !== 0) {
    throw new Error('Invalid duel reply size');
  }
  return bytes;
}

function checkBalances(row, start, last) {
  for (let i = start; i < start + 6; i++) {
    if (row[i] > 100) throw new Error('Invalid closing balance');
  }
  const a = row[start], b = row[start+1];
  if (!last) {
    if (!a || !b) throw new Error('Duel continued after knockout');
    return;
  }
  const outcome = (a > 0) === (b > 0) ? 3 : a ? 1 : 2;
  if (row[0] !== outcome || (a && b && row[1] !== 100)) {
    throw new Error('Duel outcome disagrees with HP');
  }
}

function decode({ body, count, mode }) {
  if (bigEndian) body.swap32();
  const words = new Uint32Array(body.buffer);
  const rows = [];
  let pos = 0;
  for (let i = 0; i < count; i++) {
    if (pos + 5 > words.length) throw new Error('Missing duel result');
    const width = words[pos++];
    const rounds = words[pos+1];
    if (rounds < 1 || rounds > 100 ||
        width !== (mode ? 4 + 14 * rounds : 10) || pos + width > words.length) {
      throw new Error('Invalid duel result length or rounds');
    }
    const row = words.subarray(pos, pos + width);
    if (row[0] < 1 || row[0] > 3 || row[2] < 2 || row[2] > 2 + 8 * rounds) {
      throw new Error('Invalid duel outcome or draw count');
    }
    if (!mode) {
      checkBalances(row, 4, true);
    } else {
      for (let j = 4; j < width; j += 14) {
        const last = j + 14 === width;
        const a = row[j+2], b = row[j+3];
        // Missing and potion slots resolve to defend. Only a dead second
        // actor can skip execution, on the last round of a decisive win.
        if (row[j] > 11 || row[j+1] > 11 || a > 1 || b > 1 ||
            (!a && (!last || row[0] !== 2)) || (!b && (!last || row[0] !== 1))) {
          throw new Error('Invalid duel action or execution flags');
        }
        checkBalances(row, j+8, last);
      }
    }
    rows.push(row);
    pos += width;
  }
  if (pos !== words.length) throw new Error('Excess duel result words');
  return rows;
}

export class DuelWorker {
  #child;
  #closed;
  #retired;
  #pending;
  #killTimer;
  #sequence = 0;

  constructor(executable, args = []) {
    if (!Array.isArray(args)) throw new TypeError('Expected an argument list');
    const child = this.#child = spawn(executable, args, {
      stdio: ['pipe', 'pipe', 'ignore'], windowsHide: true,
    });
    const fail = error => this.#fail(error);
    child.on('error', fail);
    child.stdin.on('error', fail);
    child.stdout.on('error', fail);
    child.stdout.on('data', chunk => {
      try {
        this.#receive(chunk);
      } catch (error) {
        fail(error);
      }
    });
    child.stdout.once('end', () => {
      if (this.#pending && !this.#pending.rows) fail(new Error('Unexpected end of duel reply'));
      else this.#end();
    });
    child.once('exit', (code, signal) => {
      // A clean exit can precede the last readable bytes in stdout.
      this.#retired ??= new Error(`Duel worker exited (${signal ?? code})`);
      if (code !== 0) fail(this.#retired);
    });
    this.#closed = new Promise(resolve => {
      child.once('close', () => {
        clearTimeout(this.#killTimer);
        this.#retired ??= new Error('Duel worker closed');
        this.#finish(this.#retired);
        resolve();
      });
    });
  }

  // Used only for the lab's per-process memory reading.
  get pid() {
    return this.#child.pid;
  }

  async run(input, mode, options = {}) {
    if (!options || typeof options !== 'object' || Array.isArray(options)) {
      throw new TypeError('Invalid duel options');
    }
    const { signal, timeoutMs = 10000 } = options;
    if (signal !== undefined && !(signal instanceof AbortSignal)) {
      throw new TypeError('Expected an AbortSignal');
    }
    if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 0x7fffffff) {
      throw new RangeError('Invalid duel timeout');
    }
    if (this.#retired) throw this.#retired;
    if (this.#pending) throw new Error('Duel worker busy');
    signal?.throwIfAborted();
    const sequence = this.#sequence === 0xffff_ffff ? 1 : this.#sequence + 1;
    const { frame, count } = pack(input, mode, sequence);

    return new Promise((resolve, reject) => {
      const pending = {
        sequence, count, mode, resolve, reject, header: Buffer.allocUnsafe(20), offset: 0,
        abort: signal && addAbortListener(signal, () => this.#fail(signal.reason)),
        timer: setTimeout(() => this.#fail(new Error('Duel worker timed out')), timeoutMs),
      };
      this.#pending = pending;
      this.#sequence = sequence;
      try {
        // Only one bounded write can be outstanding. Drain stdout concurrently.
        this.#child.stdin.write(frame, error => {
          if (error) return this.#fail(error);
          pending.written = true;
          if (pending.rows) this.#finish(undefined, pending.rows);
        });
      } catch (error) {
        this.#fail(error);
      }
    });
  }

  #receive(chunk) {
    const p = this.#pending;
    if (!p || p.rows) throw new Error('Unsolicited duel data');
    let pos = 0;
    if (!p.body) {
      pos = chunk.copy(p.header, p.offset);
      p.offset += pos;
      if (p.offset < p.header.length) return;
      p.body = Buffer.allocUnsafeSlow(bodySize(p));
      p.offset = 0;
    }
    if (chunk.length - pos > p.body.length - p.offset) throw new Error('Excess duel data');
    p.offset += chunk.copy(p.body, p.offset, pos);
    if (p.offset === p.body.length) {
      p.rows = decode(p);
      if (p.written) this.#finish(undefined, p.rows);
    }
  }

  #finish(error, rows) {
    const p = this.#pending;
    if (!p) return;
    this.#pending = undefined;
    clearTimeout(p.timer);
    p.abort?.[Symbol.dispose]();
    if (rows) p.resolve(rows);
    else p.reject(error);
  }

  #fail(error) {
    this.#retired ??= error instanceof Error ? error : new Error('Duel worker retired', { cause: error });
    this.#finish(error);
    const child = this.#child;
    if (child.pid && child.exitCode === null && child.signalCode === null && !child.killed) {
      child.kill('SIGKILL');
    }
  }

  #end() {
    if (this.#retired) return;
    this.#retired = new Error('Duel worker closed');
    // Give an idle worker clean EOF, but bound the wait for an unresponsive peer.
    this.#killTimer = setTimeout(() => this.#fail(this.#retired), 250);
    this.#child.stdin.end();
  }

  async close() {
    if (this.#pending) this.#fail(new Error('Duel worker closed'));
    else this.#end();
    await this.#closed;
  }
}
