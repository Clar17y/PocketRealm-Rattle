import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { assign, layout, promotion, sizes } from './game.mjs';

const next = generator(20261222);
const unit = () => ((next() >>> 5) * 67108864 + (next() >>> 6)) / 2 ** 53;
const top = fromBits(bits(1)-1n);
const near = n => [fromBits(bits(n)-1n), n, fromBits(bits(n)+1n)];
const make = name => grid('ordered/roles/' + name);
const single = make('single'), layouts = make('layout'), linked = make('site'), exhaustive = make('mask');
const quarters = make('quarters');
const flags = { mini: 0, replaced: 0, earlierMoved: 0, finalFull: 0, belowTwo: 0 };
let sites = 0, checksum = 0, maxMobs = 0, linkedUsed = 0, changed = 0;
const examples = {};
const outcomes = new Set();

function one(draw) {
  let used = 0;
  const rng = () => { used++; return draw; };
  const regular = promotion.rollNormalExplorationMobRole({rng});
  const [inside] = promotion.assignEncounterRolesToRooms([{roomNumber:1, mobCount:1}], {rng});
  assert.equal(used, 2);
  single.write([bits(draw)], [Number(regular === 'elite'), Number(inside.role === 'elite')]);
}
for (const draw of [0, top, ...near(0.05), ...near(0.10)]) one(draw);
for (let i = 0; i < 10000; i++) one(unit());

function site(size, draw, perRoom, mobs, bossDraw) {
  const stream = size === 2 ? [draw, ...perRoom] : perRoom;
  let cursor = 0;
  const result = layout.generateRoomAssignments(sizes[size], () => {
    assert.ok(cursor < stream.length);
    return stream[cursor++];
  });
  const count = result.rooms.length;
  assert.equal(cursor, count + Number(size === 2));
  const lengths = [0,0,0,0];
  for (const [i,room] of result.rooms.entries()) {
    assert.equal(room.roomNumber, i+1);
    lengths[i] = room.mobCount;
  }
  const n = result.totalMobs;
  assert.equal(n, lengths.reduce((a,b) => a+b, 0));
  assert.ok(n <= 20);
  const input = [size, bits(draw), ...perRoom.map(bits)];
  layouts.write(input, [count, ...lengths, n, cursor]);

  let mask = 0;
  for (let i = 0; i < n; i++) if (mobs[i] < 0.10) mask |= 1 << i;
  const prefix = [count,...lengths,mask,bossDraw];
  const original = assign(...prefix, mobs);
  const projected = assign(...prefix);
  assert.deepEqual(projected, original);
  const [used, elite, mini, early, final, total] = original;
  assert.equal(used, n + Number(count >= 3));
  assert.equal(early+final, total);
  assert.equal(elite & mini, 0);
  if (count >= 3) assert.ok(final >= 1);
  if (count >= 4) assert.ok(total >= 2);
  const roomSize = lengths[count-1];
  const oldEarly = mask & ((1 << (n-roomSize))-1);
  flags.mini += Number(Boolean(mini));
  flags.replaced += Number(Boolean(mini & mask));
  flags.earlierMoved += Number(Boolean(oldEarly & ~elite));
  flags.finalFull += Number(final+Number(Boolean(mini)) === roomSize);
  flags.belowTwo += Number(count === 4 && total < 2);
  maxMobs = Math.max(maxMobs,n);
  linkedUsed += cursor+used;
  outcomes.add(lengths.join(','));
  changed += Number(elite !== mask || mini !== 0);
  sites = linked.write([...prefix.slice(0,6),bits(bossDraw)], original);
  for (const value of original) checksum += value;
}

// Enumerate every layout the original ranges can generate. The inputs are
// addressed by purpose, so an unused size draw never shifts the room draws.
function enumerate(size, rooms, draws = []) {
  if (draws.length === rooms) {
    const per = draws.concat(Array(4-rooms).fill(0));
    const rolls = Array.from({length:20}, unit);
    site(size, rooms === 4 ? 0.5 : 0, per, rolls, 0.35);
    return;
  }
  const width = size === 2 ? 4 : 3;
  for (let j = 0; j < width; j++) enumerate(size, rooms, [...draws, (j+0.5)/width]);
}
enumerate(0,1);
enumerate(1,2);
enumerate(2,3);
enumerate(2,4);
const layoutCount = outcomes.size;
assert.equal(layoutCount, 332);
for (const x of [0, top, ...near(0.5), ...near(1/3), ...near(2/3)]) {
  for (const y of near(0.35)) for (const size of [0,1,2]) {
    site(size,x,[x,x,x,x],Array(20).fill(x),y);
  }
}
while (sites < 50000) {
  const size = next()%3;
  site(size,unit(),Array.from({length:4},unit),Array.from({length:20},unit),unit());
}
assert.ok(Number.isSafeInteger(checksum));

// Separate layout-only comparisons preserve the exact linked timing sample.
for (const x of [...near(0.25), ...near(0.75)]) {
  let used = 0;
  const tape = [0.5, x, x, x, x];
  const result = layout.generateRoomAssignments('large', () => tape[used++]);
  const lengths = result.rooms.map(r => r.mobCount);
  assert.equal(used, 5);
  assert.equal(lengths.length, 4);
  quarters.write([2, ...tape.map(bits)], [4, ...lengths, result.totalMobs, used]);
}

function check(count, lengths, mask, draw, label) {
  const row = [count,...lengths,mask];
  const output = assign(...row,draw);
  const id = exhaustive.write([...row, bits(draw)],output);
  if (label) examples[label] = {id, row, draw, output};
}
check(4,[1,1,1,1],1,0,'clearThenReplace');
check(3,[2,1,0,0],3,0,'emptyFinal');
check(3,[1,0,2,0],4,0,'bossOverwritesElite');
check(4,[0,0,0,0],0,0,'emptySite');
check(1,[0,0,0,0],0,0);
check(0,[0,0,0,0],0,0);
// For fixed room count and a fixed final suffix, the promotion code only
// needs the order of the earlier mobs. Use a canonical earlier-room split.
for (let n = 0; n <= 12; n++) for (let f = 0; f <= n; f++) {
  for (let mask = 0; mask < 2**n; mask++) for (const draw of [0,0.35]) {
    check(3,[n-f,0,f,0],mask,draw);
    check(4,[n-f,0,0,f],mask,draw);
  }
}
console.log(JSON.stringify({single:single.close(), layouts:layouts.close(), quarters:quarters.close(), sites:linked.close(),
  masks:exhaustive.close(), layoutCount, checksum, linkedUsed, maxMobs, changed, flags, examples},null,2));
