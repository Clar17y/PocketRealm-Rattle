// Exercise actual calculator and service results, with recorded clocks and boosts.
import assert from 'node:assert/strict';
import { openSync, writeSync, closeSync } from 'node:fs';
import { xp, grant, groups } from './game.mjs';

function grid(name) {
  const prefix = 'ordered/progression/' + name;
  const a = openSync(prefix + '.in', 'w'), b = openSync(prefix + '.expected', 'w');
  let count = 0, inputs = '', outputs = '';
  function flush() {
    if (writeSync(a, inputs) !== inputs.length || writeSync(b, outputs) !== outputs.length) throw Error('Short write');
    inputs = outputs = '';
  }
  return {
    write(input, result) {
      count++;
      inputs += count + '\t' + input.join('\t') + '\n';
      outputs += count + '\t' + result.join('\t') + '\n';
      if (inputs.length > 262144) flush();
    },
    close() { flush(); closeSync(a); closeSync(b); return count; },
  };
}
const view = new DataView(new ArrayBuffer(8));
function bits(value) {
  view.setFloat64(0, value, false);
  return view.getBigUint64(0, false);
}

const curve = grid('curve');
assert.equal(xp.xpForLevel(0), 0);
assert.equal(xp.xpForLevel(-1), 0);
assert.equal(xp.levelFromXp(-1), 1);
assert.equal(xp.characterLevelFromXp(-1), 1);
for (let level = 2; level <= 100; level++) {
  const point = xp.xpForLevel(level);
  assert.ok(point > xp.xpForLevel(level-1));
  assert.equal(xp.levelFromXp(point-1), level-1);
  assert.equal(xp.levelFromXp(point), level);
  assert.equal(xp.levelFromXp(point+1), level);
}
function levelCheck(total, supplied) {
  const level = xp.levelFromXp(total);
  assert.equal(xp.characterLevelFromXp(total), level);
  curve.write([total, supplied], [xp.xpForLevel(supplied), level, xp.xpToNextLevel(total, supplied)]);
}
for (let total = 0; total <= 1_000_001; total++) levelCheck(total, total % 100 + 1);
for (let l = 1; l <= 100; l++) {
  for (const total of [0, xp.xpForLevel(l), 2**32-1, 2**32, Number.MAX_SAFE_INTEGER]) levelCheck(total, l);
}
const grants = grid('grant');
const distribution = { reset: 0, capped: 0, newlyOverCap: 0, boostOnlyLevel: 0, boostedWindowDifference: 0,
  multiLevel: 0, positiveRawRoundedToZero: 0, staleHighLevel: 0, boostClipped: 0 };
let count = 0;
const examples = {};
async function sample(row) {
  const [category, , level, window, raw, guild, shop, , , , last, now] = row;
  const output = await grant(row, count++);
  const [cap, , reset, efficiency, base, baseLevel, windowAfter, capped, credited, , finalLevel, skillPoints] = output;
  assert.equal(cap, category ? 10000 : 7000);
  assert.equal(reset, Number(now - last >= 43200000));
  assert.equal(windowAfter, (reset ? 0 : window) + base);
  assert.equal(capped, Number(windowAfter >= cap));
  const observations = {
    reset, capped, newlyOverCap: (reset || window < cap) && windowAfter > cap,
    boostOnlyLevel: baseLevel <= level && finalLevel > level,
    boostedWindowDifference: base !== credited,
    multiLevel: skillPoints > 1,
    positiveRawRoundedToZero: raw > 0 && efficiency > 0 && base === 0,
    staleHighLevel: level > finalLevel, boostClipped: guild + shop > 50,
  };
  for (const [name, applies] of Object.entries(observations)) if (applies) {
    distribution[name]++;
    examples[name] ??= { row: count, input: row, output: [...output] };
  }
  output[3] = bits(efficiency);
  grants.write(row, output);
}

// A 60 XP base award with a combined 50% boost crosses the 80 XP threshold.
// The unboosted award is still what counts towards the window.
await sample([0, 0, 1, 0, 60, 25, 25, 0, 1, 0, 0, 0, 0]);
await sample([0, 0, 1, 6999, 10000, 0, 0, 0, 1, 0, 0, 0, 11]);
for (let cat = 0; cat < groups.length; cat++) {
  const limit = cat === 0 ? 7000 : 10000;
  for (let current = 0; current <= limit + 1; current++) {
    for (const raw of [1, 30, 10000]) {
      await sample([cat, 79, 1, current, raw, 13, 0, 79, 1, 10, 0, 43199999, current % 24]);
    }
  }
  for (const level of [1, 2, 9, 10, 99, 100])
  for (const window of [0, 1, limit/2, limit-1, limit, limit+1])
  for (const raw of [0, 1, 2, 3, 60, 100, 10000, 1_000_000_000])
  for (const [guild, shop] of [[0, 0], [13, 0], [0, 15], [25, 25], [49, 2], [50, 0], [100, 100]])
  for (const [last, now, hour] of [[100, 99, 0], [0, 43199999, 11], [0, 43200000, 12], [0, 31536000999, 23]]) {
    const total = xp.xpForLevel(level);
    await sample([cat, total, level, window, raw, guild, shop, total, level, 0, last, now, hour]);
  }
}
const directed = count;
let state = 20261222;
function draw(n) {
  state ^= state << 13;
  state ^= state >>> 17;
  state ^= state << 5;
  return (state >>> 0) % n;
}
while (count < 200000) {
  const cat = draw(4), total = draw(1_000_001), char = draw(1_000_001);
  await sample([cat, total, draw(4) ? xp.levelFromXp(total) : draw(100)+1, draw(12000),
    draw(5000), draw(51), draw(51), char, draw(4) ? xp.levelFromXp(char) : draw(100)+1,
    draw(101), draw(1000000), draw(86400000), draw(24)]);
}
assert.ok(Object.values(distribution).every(n => n > 0));

// A separate follow-up after the percentage comparison. Keep both cases
// outside the original distribution and the timed data.
const edge = grid('threshold');
const before = [1, 155, 2, 0, 100, 15, 0, 0, 1, 0, 0, 0, 0];
const first = await grant(before);
assert.deepEqual(first.slice(8, 12), [114, 269, 2, 0]);
assert.equal(xp.levelFromXp(before[1] + 115), 3);
const after = [1, first[9], first[10], first[6], 1, 0, 0, first[13], first[14], first[15], 0, 1, 0];
const second = await grant(after);
assert.deepEqual(second.slice(8, 12), [1, 270, 3, 1]);
for (const [input, result] of [[before, first], [after, second]]) {
  const fields = [...result];
  fields[3] = bits(fields[3]);
  edge.write(input, fields);
}
assert.equal(edge.close(), 2);
console.log(JSON.stringify({ curve: curve.close(), grants: grants.close(), directed, distribution, examples,
  thresholdProbe: { before, first, after, second },
  skills: groups.flat().length, windows: xp.getWindowsPerDay() }, null, 2));
