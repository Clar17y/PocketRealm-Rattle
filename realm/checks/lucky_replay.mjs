// Compare both sides of every gem threshold in the pinned gathering route.
// Prepare all service replies before starting the native executable.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {chance, gather, resources, zones} from './harvest-reference.mjs';

const probe = process.argv[2];
if (!probe || process.argv.length > 4) throw Error('Usage: node realm/checks/lucky_replay.mjs PROBE|--reference-only [GAME]');
const at = Date.UTC(2028, 2, 1) + 123;
const rows = [], answers = [];
let changed = 0, checks = 0;
const luckValues = [0, 1, 2, 3, 5, 7, 10];
for (const [id, node] of resources.entries()) {
  const need = node.levelRequired;
  const zone = zones.findIndex(z => z.id === node.zoneId);
  assert.ok(zone >= 0 && zones[zone].zoneType === 'wild');
  for (const level of [need,100]) {
    for (const champion of [0,1]) {
      for (const luck of luckValues) {
        const boundary = Math.ceil(chance(level, need, champion, luck) * 2**32);
        // Each route consumes its first campaign word on this sole gem roll.
        assert.ok(boundary > 0 && boundary < 2**32);
        for (const draw of [boundary-1, boundary]) {
          const seed = Math.imul(draw - 1013904223, 4276115653) >>> 0;
          const request = [id,node.maxCapacity,0,at,at,zone,30,level,champion,seed];
          const expected = await gather(...request,luck);
          assert.ok(Array.isArray(expected));
          assert.deepEqual([expected[2], expected[5], expected[7]], [1,Number(draw < boundary),draw]);
          if (luck && draw < boundary) {
            const control = await gather(...request,0);
            checks++;
            if (control[5] !== expected[5]) changed++;
            assert.deepEqual(control.with(5,expected[5]),expected);
          }
          rows.push([5,...request,luck].join(' '));
          answers.push(['OK',...expected].join('\t'));
        }
      }
    }
  }
}
assert.ok(changed > 0);
const input = rows.join('\n')+'\n', output = answers.join('\n')+'\n';
if (probe !== '--reference-only') {
  const actual = execFileSync(probe,[],{input,encoding:'utf8',env:{},timeout:60000}).split('\n');
  assert.equal(actual.pop(), '');
  assert.equal(actual.length, rows.length);
  for (const [i,row] of rows.entries()) assert.equal(actual[i],answers[i],row);
}
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({revision,compared:probe!=='--reference-only',nodes:resources.length,
  luckValues,rows:rows.length,checks,changed,input_sha256:hash(input),output_sha256:hash(output)}));
