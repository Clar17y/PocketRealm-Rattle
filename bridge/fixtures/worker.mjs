// Synthetic wire peer. The tape's first and last codes tag the round count
// and the row, so tests can check alignment and order without running a game.
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { setImmediate } from 'node:timers/promises';

const [scenario, ...parameters] = process.argv.slice(2);
const { stdin, stdout } = process;
let sequence = 0;
let previous;

function reply(request) {
  assert.equal(request.toString('ascii', 0, 4), 'DUL1');
  assert.equal(request.readUInt32LE(4), ++sequence);
  const count = request.readUInt32LE(8);
  const mode = request.readUInt32LE(12);
  assert.ok(count >= 1 && count <= 128 && mode <= 1);
  const frame = Buffer.alloc(20 + count * 5620);
  frame.write('ANS1');
  request.copy(frame, 4, 4, 16);
  let pos = 20;
  function put(word) {
    pos = frame.writeUInt32LE(word, pos);
  }
  for (let i = 0; i < count; i++) {
    const base = 16 + i * 1644;
    const fields = [1,100,0,30,0,100,1,60,0,14, 100,0,100,0,100,0,60,60,14,0];
    for (const [index, value] of fields.entries()) {
      assert.equal(request.readUInt16LE(base + index * 2), value);
    }
    const rounds = request.readUInt16LE(base + 40);
    const tag = request.readUInt16LE(base + 1642);
    assert.ok(rounds >= 1 && rounds <= 100);
    assert.equal(request.readUInt16LE(base + 42), 999);
    put(mode ? 4 + 14 * rounds : 10);
    put(1);
    put(rounds);
    put(2 + 8 * rounds);
    put(tag);
    for (let round = mode ? 1 : rounds; round <= rounds; round++) {
      if (mode) {
        for (const n of [11,0,1,1,round,0,0,0]) put(n);
      }
      for (const n of [100,round === rounds ? 0 : 1,0,100,round,0]) put(n);
    }
  }
  frame.writeUInt32LE(pos - 20, 16);
  return frame.subarray(0, pos);
}

async function write(bytes) {
  if (!stdout.write(bytes)) await once(stdout, 'drain');
}

function hold() {
  stdin.pause();
  process.on('SIGTERM', () => {});
  setInterval(() => {}, 60000);
}

async function serve() {
  if (scenario === 'noise') {
    hold();
    return write(Buffer.from('!'));
  }
  const request = Buffer.alloc(16 + 128 * 1644);
  let offset = 0;
  let size = 16;
  for await (const chunk of stdin.iterator({ destroyOnReturn: false })) {
    let pos = 0;
    while (pos < chunk.length) {
      const copied = chunk.copy(request, offset, pos, pos + size - offset);
      offset += copied;
      pos += copied;
      if (offset !== size) continue;
      if (size === 16) {
        const count = request.readUInt32LE(8);
        assert.ok(count >= 1 && count <= 128);
        size += count * 1644;
        continue;
      }
      let answer = reply(request.subarray(0, size));
      offset = 0;
      size = 16;
      switch (scenario) {
        case 'edit':
          for (let i = 0; i < parameters.length; i += 2) {
            answer.writeUInt32LE(Number(parameters[i+1]), 4 * Number(parameters[i]));
          }
          break;
        case 'fragment':
          for (const length of [1, 3, 13, 5, 1, 2, 7]) {
            await write(answer.subarray(0, length));
            answer = answer.subarray(length);
            await setImmediate();
          }
          break;
        case 'extra':
          answer = Buffer.concat([answer, Buffer.from([1])]);
          break;
        case 'stale':
          previous ??= answer;
          answer = previous;
          break;
        case 'truncate':
          stdin.destroy();
          return stdout.end(answer.subarray(0, Number(parameters[0])));
        case 'exit':
          stdin.destroy();
          process.exitCode = 7;
          return;
        case 'final':
          stdin.destroy();
          return stdout.end(answer);
        case 'stall':
          hold();
          return write(answer.subarray(0, 21));
        case 'ignore':
          hold();
          return write(answer);
      }
      await write(answer);
    }
  }
  assert.equal(offset, 0);
  assert.equal(size, 16);
}

await serve();
