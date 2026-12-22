import fs from "node:fs";
import readline from "node:readline";

const U32_MAX = 0xffffffff;

/**
 * Pure numeric FIFO consumption plan with early exit.
 * Writes [status, deleted, partial_left, missing, committed_deletes, consumed]
 * into `output` starting at `offset`.
 */
export function plan(stacks, request, rollback, output, offset = 0) {
  if (request === 0) {
    output[offset] = 1;
    output[offset + 1] = 0;
    output[offset + 2] = 0;
    output[offset + 3] = 0;
    output[offset + 4] = 0;
    output[offset + 5] = 0;
    return;
  }

  let remaining = request;
  let deleted = 0;
  let partialLeft = 0;
  const len = stacks.length;

  for (let i = 0; i < len; i++) {
    const x = stacks[i];
    if (remaining < x) {
      partialLeft = x - remaining;
      remaining = 0;
      break;
    }
    remaining -= x;
    deleted++;
    if (remaining === 0) {
      break;
    }
  }

  const missing = remaining;
  const status = missing > 0 ? 2 : 0;
  const keep = rollback === 0 || missing === 0;

  output[offset] = status;
  output[offset + 1] = deleted;
  output[offset + 2] = partialLeft;
  output[offset + 3] = missing;
  output[offset + 4] = keep ? deleted : 0;
  output[offset + 5] = keep ? request - missing : 0;
}

function parseInput(path) {
  const buf = fs.readFileSync(path);
  const len = buf.length;
  const rows = [];
  let pos = 0;
  let expectedId = 1;

  const readUint = (maxVal) => {
    if (pos >= len) {
      throw new Error("Unexpected EOF while reading integer");
    }
    const first = buf[pos];
    if (first < 48 || first > 57) {
      throw new Error(`Invalid digit at byte ${pos}`);
    }
    if (first === 48) {
      pos++;
      if (pos < len && buf[pos] >= 48 && buf[pos] <= 57) {
        throw new Error(`Leading zero at byte ${pos - 1}`);
      }
      return 0;
    }
    let val = first - 48;
    if (val > maxVal) throw new Error(`Field exceeds ${maxVal} at byte ${pos}`);
    pos++;
    while (pos < len) {
      const c = buf[pos];
      if (c < 48 || c > 57) break;
      val = val * 10 + (c - 48);
      if (val > maxVal) {
        throw new Error(`Integer exceeds maximum ${maxVal} at byte ${pos}`);
      }
      pos++;
    }
    return val;
  };

  const expectByte = (byteVal) => {
    if (pos >= len || buf[pos] !== byteVal) {
      throw new Error(`Expected byte ${byteVal} at ${pos}`);
    }
    pos++;
  };

  while (pos < len) {
    const id = readUint(Number.MAX_SAFE_INTEGER);
    if (id !== expectedId) {
      throw new Error(`Expected row ID ${expectedId}, got ${id}`);
    }
    expectedId++;

    expectByte(9); // '\t'
    const amount = readUint(U32_MAX);
    expectByte(9);
    const rollback = readUint(1);
    expectByte(9);
    const count = readUint(U32_MAX);

    // Guard against untrusted count: each stack entry requires at least '\t' + 1 digit.
    if (count > (len - pos) / 2) {
      throw new Error(`Stack count ${count} exceeds remaining input`);
    }

    const stacks = new Uint32Array(count);
    for (let j = 0; j < count; j++) {
      expectByte(9);
      stacks[j] = readUint(U32_MAX);
    }

    expectByte(10);

    rows.push({ amount, rollback, stacks });
  }

  return rows;
}

function batch(rows, output) {
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    plan(r.stacks, r.amount, r.rollback, output, i * 6);
  }
}

function checksum(output) {
  let sum = 0;
  for (let i = 0; i < output.length; i++) {
    sum += output[i];
  }
  if (!Number.isSafeInteger(sum)) {
    throw new Error(`Checksum ${sum} exceeds Number.MAX_SAFE_INTEGER`);
  }
  return sum;
}

function dumpTsv(path, output, rowCount) {
  const fd = fs.openSync(path, "w");
  try {
    let chunk = "";
    for (let i = 0; i < rowCount; i++) {
      const off = i * 6;
      chunk += `${i + 1}\t${output[off]}\t${output[off + 1]}\t${output[off + 2]}\t${output[off + 3]}\t${output[off + 4]}\t${output[off + 5]}\n`;
      if (chunk.length >= 65536 || i + 1 === rowCount) {
        if (fs.writeSync(fd, chunk) !== chunk.length) throw Error("Short write");
        chunk = "";
      }
    }
  } finally {
    fs.closeSync(fd);
  }
}

async function main() {
  fs.writeSync(1, "START\n");

  const startNs = process.hrtime.bigint();
  const rows = parseInput("fifo.in");
  const parseNs = process.hrtime.bigint() - startNs;
  const output = new Uint32Array(rows.length * 6).fill(U32_MAX);

  fs.writeSync(1, `READY ${parseNs}\n`);

  const rl = readline.createInterface({
    input: process.stdin,
    crlfDelay: Infinity,
  });

  for await (const line of rl) {
    if (line === "RUN") {
      const beginNs = process.hrtime.bigint();
      batch(rows, output);
      const elapsedNs = process.hrtime.bigint() - beginNs;
      const sum = checksum(output);
      fs.writeSync(1, `RESULT ${elapsedNs} ${sum}\n`);
    } else if (line === "DUMP") {
      dumpTsv("fifo.node.tsv", output, rows.length);
      fs.writeSync(1, "DUMPED\n");
    } else if (line === "QUIT") {
      rl.close();
      break;
    } else {
      throw new Error(`Unknown command: ${line}`);
    }
  }
}

if (import.meta.main) {
  await main();
}
