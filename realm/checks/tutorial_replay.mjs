// Node 24. node realm/checks/tutorial_replay.mjs (PROBE | --reference-only)
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {deeds, explore, first, highest, lesson, perform, source_sha256, submit, wild} from './tutorial-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
const max32 = 0xffffffff;
const answers = {INVALID_STEP:1,TUTORIAL_COMPLETE:2};
const inputs = [], outputs = [], marks = {}, coverage = {};
function ask(kind,fields,expected) {
  marks[kind] ??= inputs.length;
  coverage[kind.toLowerCase()] = (coverage[kind.toLowerCase()] ?? 0)+1;
  inputs.push([kind,...fields].join('\t'));
  outputs.push([expected].flat().join('\t'));
}

// Every pair of steps against the route. The needs of a form are local: the
// original accepts any next step and never looks at the character.
coverage.route = {};
for (let step = 0; step < 15; step++) {
  for (let requested = 0; requested < 15; requested++) {
    const {code,step:next} = await submit(step,requested);
    coverage.route[code ?? 'accepted'] = (coverage.route[code ?? 'accepted'] ?? 0)+1;
    assert.equal(code ? answers[code] > 0 : next === requested,true);
    for (let shown = 0; shown < 8; shown++) {
      const flags = [shown & 1,shown >> 1 & 1,shown >> 2];
      const met = requested < 4 || requested > 12 || (requested < 7 && flags[requested-4]);
      ask('FORM',[step,requested,...flags],code ? answers[code] : Number(!met));
    }
  }
}
for (let step = 0; step < 15; step++) {
  for (let deed = 0; deed < deeds; deed++) ask('DEED',[step,deed],await perform(step,deed));
  for (const deed of [deeds,max32]) ask('DEED',[step,deed],step);
}

const refusals = [];
const faults = {recovering:true,hp:0,here:0,turns:99,tier:5,bank:99};
for (const fixed of [null,...Object.keys(faults)]) {
  delete faults[fixed];
  refusals.push((await explore({step:6,...faults})).code);
}
assert.deepEqual(refusals,
  ['IS_RECOVERING','NO_HP','WRONG_ZONE','INVALID_TURNS','INVALID_TIER','INSUFFICIENT_TURNS',null]);
assert.equal((await explore({step:6,zone:0})).code,'TOWN_ZONE');
assert.equal((await explore({step:6,turns:2501})).code,'INVALID_TURNS');
// Only the guided cost must be in the bank, whatever the form offers.
assert.equal((await explore({step:6,turns:2500,bank:100})).paid,100);
assert.equal((await explore({step:7,turns:2500,bank:100})).code,'INSUFFICIENT_TURNS');

coverage.guided = {won:0,lost:0,progress:0,paused:0};
for (const zone of wild) {
  for (const progress of [0,7499,7500,29950,29999,30000]) {
    const top = highest(zone,progress);
    for (let tier = 1; tier <= top; tier++) {
      for (const turns of [100,101,2500]) {
        for (const won of [true,false]) {
          const walk = await explore({step:6,zone,progress,tier,turns,won});
          assert.equal(walk.special,true);
          coverage.guided[won ? 'won' : 'lost']++;
          coverage.guided[walk.gained ? 'progress' : 'paused']++;
          ask('WALK',[6,turns,zone,first(zone),+won],[walk.paid,walk.at,walk.mob,walk.used]);
        }
      }
    }
  }
}
for (let step = 0; step < 15; step++) {
  if (step === 6) continue;
  for (const turns of [100,101,2500]) {
    const walk = await explore({step,turns});
    assert.equal(walk.special,false);
    assert.ok(walk.draws > 0);
    ask('WALK',[step,turns,1,0,1],walk.paid);
  }
}

// The native record is local. State the oldest possible revision per step.
const least = {6:10,7:11,8:12,9:13,10:14,11:15,12:16,13:17,14:11};
for (let first = 0; first < 16; first++) {
  for (let step = 0; step < 17; step++) {
    for (const flag of [0,1,2,3,max32]) {
      for (const version of [0,1,9,10,11,12,13,14,15,16,17,18,max32]) {
        ask('SAVED',[first,step,flag,version],
          Number(first === 5 && version >= (least[step] ?? Infinity) && (flag === 0 || (flag < 3 && step !== 6))));
      }
    }
  }
}
for (let step = 0; step < 15; step++) ask('TEXT',[step],lesson(step) ?? 'NONE');
marks.invalid = inputs.length;
for (const line of ['FORM\t15\t0\t0\t0\t0','FORM\t0\t15\t0\t0\t0','FORM\t0\t1\t2\t0\t0','FORM\t0\t1\t0\t0',
  'DEED\t15\t0','DEED\t-1\t0','WALK\t6\t100\t1\t0\t2','SAVED\t5\t6\t0\t4294967296','TEXT\t','TEXT\tx','OTHER\t1','TEXT']) {
  inputs.push(line);
  outputs.push('ERR\tINVALID_FORM');
}
coverage.invalid = inputs.length-marks.invalid;

function compare(expected,actual) {
  const [want,got] = [expected,actual].map(bytes => bytes.toString().split('\n'));
  for (let i = 0; i < Math.max(want.length,got.length); i++) {
    if (want[i] !== got[i]) throw Error('Probe mismatch at line '+(i+1)+' ['+(inputs[i] ?? 'EOF')+
      '], expected '+want[i]+', received '+got[i]);
  }
  assert.ok(expected.equals(actual));
}

const expected = encode(outputs), negativeControls = [];
compare(expected,encode(outputs));
function reject(name,lines,line) {
  assert.throws(() => compare(expected,encode(lines)),new RegExp('mismatch at line '+(line+1)+' '),name);
  negativeControls.push(name);
}
const find = line => { const i = inputs.indexOf(line); assert.ok(i >= 0,line); return i; };
for (const [name,line,reply] of [
  ['unprovenStep','FORM\t3\t4\t0\t1\t1','0'], ['formForDeed','FORM\t6\t7\t1\t1\t1','0'],
  ['endBeforeOrder','FORM\t13\t1\t1\t1\t1','2'], ['skipTwice','FORM\t14\t14\t1\t1\t1','0'],
  ['twoStepsPerCraft','DEED\t10\t5','12'], ['lostDeed','DEED\t6\t1','6'],
  ['offeredCost','WALK\t6\t2500\t1\t0\t1','2500\t50\t1\t2500'], ['wrongEnemy','WALK\t6\t100\t1\t0\t1','100\t50\t0\t100'],
  ['noRefund','WALK\t6\t100\t1\t0\t0','100\t50\t1\t100'], ['youngRecord','SAVED\t5\t13\t0\t16','1'],
  ['plainQuote','TEXT\t0',outputs[find('TEXT\t0')].replace('\u2019','\'')],
]) {
  const i = find(line);
  assert.notEqual(outputs[i],reply,name);
  reject(name,outputs.with(i,reply),i);
}
reject('omittedLine',outputs.slice(0,-1),outputs.length-1);
reject('extraLine',[...outputs,'0'],outputs.length);
reject('reordered',outputs.with(marks.TEXT,outputs[marks.TEXT+1]).with(marks.TEXT+1,outputs[marks.TEXT]),marks.TEXT);

const [probe,...rest] = process.argv.slice(2);
assert.ok(probe && !rest.length,'Usage: node realm/checks/tutorial_replay.mjs PROBE|--reference-only');
const compared = probe !== '--reference-only', requests = encode(inputs);
if (compared) {
  const result = spawnSync(probe,[],{env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536});
  if (result.error) throw result.error;
  assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
  assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
  compare(expected,result.stdout);
}
console.log(JSON.stringify({revision,compared,rows:inputs.length,...coverage,refusals,negativeControls,
  source_sha256,input_sha256:hash(requests),output_sha256:hash(expected),
  observed:'Pinned step route, browser hook with the calls of each action file, texts and startExploration '+
    'with its tutorial branch up to the first fight.',
  supplied:'Bank, health, place, progress and the result of the fight. The needs of a form, the refusal of '+
    'forms for steps 7 to 12 and the saved record are native rules.'}));
