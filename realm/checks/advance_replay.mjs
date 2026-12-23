// Build the service transcript before starting the native probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './advance-reference.mjs';

const period = 14400000;
const layout = sizes => sizes.flatMap((n, i) =>
  Array.from({length:n}, (_, j) => [i + 1, [2,1,0,1,0][j]]));

export async function transcript(advance, seeds = 256) {
  const requests = [], responses = [];
  const coverage = {partial:0, retry:0, expired:0, completed:0, fourClears:0,
    defeatedElite:0, defeatedMini:0, skipped:0};
  const rooms = new Set(), sizes = new Set();
  async function run(slots, steps) {
    let prior = [0,0,0], lastRoom = 0, lost = false;
    for (const [age, strike] of steps) {
      const {plan, killed, cleared, status, roles} = await advance(slots, prior, age, strike);
      const [room, count, , decayed, live] = plan;
      assert.equal(plan.length, 10);
      assert.equal(live | decayed | prior[0], (1 << slots.length) - 1);
      assert.equal((live & decayed) | ((live | decayed) & prior[0]), 0);
      assert.equal(decayed & prior[1], prior[1]);
      requests.push([age,...prior,killed,cleared,slots.length,...slots.flat()].join(' '));
      responses.push(['OK',...plan,...(status ?? []),...(roles ?? [])].join('\t'));
      if (!room) {
        assert.equal(live, 0);
        coverage.expired++;
        break;
      }
      rooms.add(room);
      sizes.add(count);
      assert.equal(status[1], decayed);
      assert.equal(status[0] & prior[0], prior[0]);
      if (!cleared && killed) coverage.partial++;
      if (lost && room === lastRoom) coverage.retry++;
      if (room > lastRoom + 1) coverage.skipped++;
      if (roles[0]) coverage.defeatedElite++;
      if (roles[1]) coverage.defeatedMini++;
      if (status[2] === 4) coverage.fourClears++;
      if ((status[0] | status[1]) === (1 << slots.length) - 1) {
        assert.equal(cleared, 1);
        coverage.completed++;
        break;
      }
      prior = status;
      lastRoom = room;
      lost = !cleared;
    }
  }

  const full = layout([5,5,5,5]);
  for (let n = 1; n <= 20; n++) {
    const slots = full.slice(0, n);
    for (let gone = 1; gone <= n; gone++) {
      await run(slots, [[gone*period - 1, 0], [gone*period, 0], [gone*period, 31]]);
    }
  }
  // Every subset in a full room followed by a same-clock retry or next
  // room. Also let decay finish a partially defeated room before retry.
  for (let strike = 0; strike < 32; strike++) {
    await run(full, [[0,strike], [0,31], [0,31], [0,31], [0,31]]);
    await run(full, [[0,strike], [12*period,10], [13*period,31], [13*period,31]]);
  }
  let word = 0x71ee1919;
  function draw(n) {
    word = (Math.imul(word, 1664525) + 1013904223) >>> 0;
    return Math.floor(word * n / 2**32);
  }
  for (let i = 0; i < seeds; i++) {
    const slots = layout(Array.from({length:1 + i%4}, () => 1 + draw(5)));
    for (const slot of slots) slot[1] = draw(3);
    let elapsed = 0;
    const steps = Array.from({length:12}, (_, j) => {
      elapsed += [0, 1, period - 1, period, 3*period][draw(5)];
      return [elapsed, j >= 8 ? 31 : draw(32)];
    });
    await run(slots, steps);
  }
  assert.equal(rooms.size, 4);
  assert.equal(sizes.size, 5);
  for (const [key, n] of Object.entries(coverage)) assert.ok(n, key);
  return {requests, responses, coverage};
}

if (import.meta.main) {
  const probe = process.argv[2];
  if (process.argv.length !== 3) throw Error('usage: node realm/checks/advance_replay.mjs PROBE|--reference-only');
  const {requests, responses, coverage} = await transcript(await fixture());
  const input = requests.join('\n') + '\n';
  const expected = responses.join('\n') + '\n';
  if (probe !== '--reference-only') {
    const actual = execFileSync(probe, [], {input, encoding:'utf8', env:{}, timeout:60000, maxBuffer:8*1024**2});
    if (actual !== expected) {
      const lines = actual.split('\n');
      const i = expected.split('\n').findIndex((row, i) => row !== lines[i]);
      if (i < 0) throw Error('Unexpected trailing output');
      assert.fail(`Row ${i+1} [${requests[i] ?? 'EOF'}] expected ${responses[i] ?? 'EOF'}, got ${lines[i]}`);
    }
  }
  const hash = text => createHash('sha256').update(text).digest('hex');
  console.log(JSON.stringify({revision, rows:requests.length, coverage,
    input_sha256:hash(input), output_sha256:hash(expected)}, null, 2));
}
