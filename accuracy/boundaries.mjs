// Exercise the native and game decision paths at every separating V8 grid
// value and the immediate grid neighbors. Pass only inputs to the executable.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { bits } from '../measure/grid.mjs';
import { modes, resolve } from './game.mjs';

const report = JSON.parse(readFileSync(process.argv[2],'utf8'));
let input = '', expected = '', count = 0, different = 0;
for (const row of report.chance_examples) {
  const {hit,avoid,grid_start:start,grid_end:end} = row;
  const m = modes.indexOf(row.mode);
  assert.ok(m >= 0 && Number.isSafeInteger(start) && Number.isSafeInteger(end));
  assert.ok(0 < start && start <= end && end < 2 ** 53 && end - start <= 2);
  for (let numerator=start-1; numerator<=end; numerator++) {
    const draw = numerator / 2 ** 53;
    const game = resolve(m,hit,avoid,draw);
    assert.equal(game.hitChance,row.v8_chance);
    const native = draw < row.rattle_chance;
    assert.equal(game.didHit !== native, start <= numerator && numerator < end);
    different += Number(game.didHit !== native);
    count++;
    input += [count,m,bits(hit),bits(avoid),bits(draw)].join('\t') + '\n';
    expected += [count,bits(game.hitScore),bits(game.avoidScore),bits(game.hitRollValue),Number(native)].join('\t') + '\n';
  }
}
assert.equal(different,report.total.grid_rolls);
const observed = execFileSync('bazel-bin/accuracy/replay/replay',['hit'],{input, encoding:'utf8'});
assert.equal(observed,expected);
console.log('Replayed',count,'grid rolls including',different,'changed decisions');
