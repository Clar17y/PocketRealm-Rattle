// Node 24. node realm/checks/season_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture,source_sha256} from './season-reference.mjs';

const FROZEN = {
  input_sha256:'7ccea9eedb2fd837e3719c66f5bdbe742fac2579fd5382a0334cda7d3f467621',
  output_sha256:'ff1d9b51dd5ea619a5421d9b970b650e93c75fe9ccd3eb07574f9c966dca632f',
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
const WEEK = 604800000, FIRST = 946684800000, END = 4102444800000;
const MONDAY = Date.UTC(2026,3,27);

// The game's own generator keeps the corpus the same on every machine.
let seed = 20261225;
function draw(n) {
  seed = (Math.imul(seed,1664525) + 1013904223) >>> 0;
  return Math.floor(seed / 4294967296 * n);
}
const letters = 'abcXYZ019_';
function name(length = 3 + draw(4)) {
  let out = '';
  while (out.length < length) out += letters[draw(letters.length)];
  return out;
}

export async function corpus(game) {
  const f = await fixture(game);
  const inputs = [], outputs = [], marks = {};
  const coverage = {categories:0,lifeCycle:0,guards:0,winnerSets:0,cutTies:0,weeks:0,windows:0,
    nameOrders:0,collectorPages:0,tiers:0,merges:0,columnLimits:0,nativeLimits:0,rounded:0,mergeRuns:0,modelled:0};
  const add = (line,reply) => { inputs.push(line.join('\t')); outputs.push(Array.isArray(reply) ? reply.join('\t') : String(reply)); };

  for (let c = 0; c < 27; c++) { add(['CATEGORY',c],f.category(c)); coverage.categories++; }
  for (let status = 0; status < 4; status++) {
    for (const prepared of [0,1]) {
      add(['PREPARE',status,prepared],await f.prepare(status,!!prepared));
      for (const other of [0,1]) add(['ACTIVATE',status,prepared,other],await f.activate(status,!!prepared,!!other));
      coverage.lifeCycle += 3;
    }
    add(['END',status],await f.end(status));
    add(['SETTLE',status],await f.settle(status));
    coverage.lifeCycle += 2;
    for (const seasonal of [0,1]) { add(['GUARD',seasonal,status],await f.guard(!!seasonal,status)); coverage.guards++; }
  }

  async function win(rows) {
    const won = await f.win(rows);
    const best = Math.max(0,...rows.map(r => r[1]));
    const gain = id => rows.find(r => r[0] === id)[1];
    const lowest = won.length === 5 ? gain(won[4][0]) : -1;
    if (rows.filter(r => r[1] === lowest).length > won.filter(w => gain(w[0]) === lowest).length) coverage.cutTies++;
    assert.ok(won.length <= 5 && won.every(w => w[1] >= 1 && w[1] <= 3) && (best < 1) === (won.length === 0));
    add(['WIN',...rows.flat()],[won.length,...won.flat()]);
    coverage.winnerSets++;
  }
  marks.podium = inputs.length;
  await win([[1,5],[2,9],[3,7],[4,1]]);
  marks.cut = inputs.length;
  await win([1,2,3,4,5,6].map(id => [id,9]));
  await win([]);
  await win([[1,0],[2,0]]);
  await win([[7,9007199254740991],[8,9007199254740990]]);
  for (let round = 0; round < 400; round++) {
    const size = 1 + draw(round % 4 ? 12 : 64), spread = 1 + draw(6);
    const ids = Array.from({length:64},(_,i) => i+1);
    const rows = [];
    for (let i = 0; i < size; i++) rows.push([ids.splice(draw(ids.length),1)[0],draw(spread + 1)]);
    await win(rows);
  }

  function week(now) {
    const reply = f.week(now);
    add(['WEEK',now],reply);
    coverage.weeks++;
    coverage.windows += reply[2];
  }
  marks.week = inputs.length;
  for (const offset of [0,1,30000,119999,120000,120001,86400000,WEEK-1,-1,-120000,3*86400000+7]) week(MONDAY+offset);
  for (const now of [FIRST,END-1,Date.UTC(2028,1,29,23,59,59,999),Date.UTC(2099,11,31)]) week(now);
  for (let round = 0; round < 300; round++) week(FIRST + draw(1 << 20) * 3009 * 1000 + draw(1000));

  for (let round = 0; round < 300; round++) {
    const a = name(), b = round % 5 === 0 ? a : round % 5 === 1 ? a.toUpperCase() : round % 5 === 2 ? a + '_' : name();
    add(['ORDER',a,b],f.order(a,b));
    coverage.nameOrders++;
  }

  async function collect(size,crowns,viewer,limit,around) {
    const names = [];
    while (names.length < size) {
      const next = name(4 + draw(3));
      if (!names.includes(next)) names.push(next);
    }
    const rows = Array.from({length:crowns},() => [1 + draw(size),draw(25),1 + draw(3)]);
    const counts = names.map(() => [0,0,0,0,0,0,0,0,0,0]);
    for (const [id,category,rank] of rows) {
      counts[id-1][rank-1]++;
      counts[id-1][3 + f.category(category)[0]]++;
    }
    const board = await f.collect(names,rows,viewer,limit,around);
    add(['COLLECT',viewer,limit ?? '-',+around,...names.flatMap((n,i) => [n,...counts[i]])],
      [board.count,board.mine,...board.rows.map(r => r.join(':'))]);
    coverage.collectorPages++;
  }
  marks.collect = inputs.length;
  await collect(64,400,40,undefined,true);
  await collect(64,400,40,undefined,false);
  await collect(2,0,1,undefined,true);
  for (let round = 0; round < 120; round++) {
    const size = 2 + draw(63);
    await collect(size,draw(round % 3 ? 40 : 300),draw(size + 1),round % 4 ? undefined : draw(40),draw(2) === 1);
  }

  for (const [count,first,last] of [[64,1,3],[2,1,3],[2,3,9],[10,4,10],[0,1,1],[64,1,64],[64,64,64],[5,6,6]]) {
    add(['TIER',count,first,last],await f.tier(count,first,last));
    coverage.tiers++;
  }
  for (let round = 0; round < 60; round++) {
    const count = draw(65), first = 1 + draw(70), last = first + draw(70);
    add(['TIER',count,first,last],await f.tier(count,first,last));
    coverage.tiers++;
  }

  marks.merge = inputs.length;
  const LIMIT = 1000000000, COLUMN = 2147483647;
  // The native game holds no more than a billion experience. The original has
  // no such bound, so its own answer is checked before the refusal is written.
  function experience(line,held,earned,total,reply) {
    const exact = BigInt(held) + BigInt(earned);
    if (total !== exact) { assert.ok(exact > 2n ** 53n); coverage.rounded++; }
    if (exact > BigInt(LIMIT)) coverage.nativeLimits++;
    add(line,exact > BigInt(LIMIT) ? 'ERR\tPROGRESS_LIMIT' : reply);
  }
  for (let round = 0; round < 200; round++) {
    const level = 1 + draw(100), near = round % 9 === 0;
    const m = {xp:near ? LIMIT - draw(1000) : draw(9e8),level,spare:draw(50),earned:round % 4 ? draw(near ? 2000 : 1e8) : 0,
      reached:round % 7 ? Math.min(100,level + draw(5)) : draw(101),gold:round % 3 ? draw(1e9) : 0,purse:draw(1e9),
      skill:draw(5e8),trained:round % 5 ? draw(5e8) : 0,killed:draw(1e6),slain:draw(1e5),
      badge:{at:FIRST + draw(1e6),claimed:draw(2) === 1},other:{at:FIRST + draw(1e6),claimed:draw(2) === 1}};
    if (round % 11 === 0) m.other.at = m.badge.at;
    const r = await f.merge(m);
    experience(['GROW',m.xp,m.level,m.spare,m.earned,m.reached],m.xp,m.earned,r.xp,[r.xp,r.level,r.points]);
    add(['ADD','gold',m.purse,m.gold],r.gold);
    experience(['ADD','skill',m.skill,m.trained],m.skill,m.trained,r.skill,r.skill);
    add(['BADGE',m.badge.at,+m.badge.claimed,m.other.at,+m.other.claimed],[r.badge.at,+r.badge.claimed]);
    add(['ADD','kills',m.killed,m.slain],r.kills);
    coverage.merges++;
  }

  const plain = {xp:0,level:1,spare:0,earned:0,reached:1,gold:0,purse:0,skill:0,trained:0,badge:null,other:null,killed:0,slain:0};
  marks.limits = inputs.length;
  for (const [held,gained] of [[COLUMN-5,5],[COLUMN-5,6],[COLUMN,0],[COLUMN,1],[0,COLUMN],[1,COLUMN],[COLUMN,COLUMN]]) {
    for (const [kind,mine,theirs,code] of [['gold','purse','gold','GOLD_LIMIT'],['kills','killed','slain','PROGRESS_LIMIT']]) {
      const r = await f.merge({...plain,[mine]:held,[theirs]:gained}).catch(error => error);
      const full = r instanceof Error;
      assert.equal(full,held + gained > COLUMN);
      if (full) assert.match(r.message,/INT4/);
      add(['ADD',kind,held,gained],full ? 'ERR\t'+code : r[kind]);
      coverage.columnLimits++;
    }
  }
  for (const [held,earned] of [[LIMIT-5,5],[LIMIT-5,6],[LIMIT,0],[LIMIT,1],[2**52,2**31],[2**53-1,1],[2**53,1],[2**53,2**53]]) {
    const r = await f.merge({...plain,xp:held,earned,skill:held,trained:earned});
    experience(['GROW',held,1,0,earned,1],held,earned,r.xp,[r.xp,r.level,r.points]);
    experience(['ADD','skill',held,earned],held,earned,r.skill,r.skill);
  }
  // Only 2^53 + 1 is not a number of the original. It loses the point.
  assert.equal(coverage.rounded,2);

  // One member that fails keeps the season ended. The next run finishes it.
  const run = async (status,rows,expected) => { assert.deepEqual(await f.settleAll(status,rows),expected); coverage.mergeRuns++; };
  await run(2,[{gold:5,purse:7},{gold:1,purse:COLUMN},{gold:3,purse:null},{gold:0,purse:2}],
    {merged:2,failed:2,status:2,gold:[12,COLUMN,null,2],left:[false,true,true,false]});
  await run(2,[{gold:1,purse:COLUMN-1},{gold:0,purse:0}],{merged:2,failed:0,status:3,gold:[COLUMN,0],left:[false,false]});
  await run(2,[],{merged:0,failed:0,status:3,gold:[],left:[]});
  // This refusal has no code in the original, unlike the one of the evaluation.
  for (const status of [0,1,3]) {
    await assert.rejects(f.settleAll(status,[]),error => error.code === undefined && /must be in "ended" state/.test(error.message));
    coverage.mergeRuns++;
  }

  // No pinned function isolates these. The expected values restate the contract.
  const model = (line,reply) => { add(line,reply); coverage.modelled++; };
  marks.model = inputs.length;
  for (const [row,snapshot,current,start] of [[1,1,10,4],[1,1,4,10],[0,1,10,4],[1,0,10,4],[1,1,7,7],[1,1,9007199254740992,1]]) {
    model(['GAIN',row,snapshot,current,start],row && snapshot && current > start ? current - start : 0);
  }
  for (const [now,done,taken] of [[MONDAY,0,MONDAY-WEEK],[MONDAY+5,MONDAY,MONDAY],[MONDAY+WEEK,MONDAY,MONDAY+9],
    [MONDAY+2*WEEK+8,MONDAY,MONDAY+9],[MONDAY+2*WEEK+9,MONDAY,MONDAY+9],[MONDAY+5*WEEK,MONDAY+5*WEEK,MONDAY]]) {
    model(['JOB',now,done,taken],[+(done < f.week(now)[0]),+(now < taken + 1209600000)]);
  }
  for (const [active,has,taken] of [[0,1,1],[1,1,1],[1,0,1],[1,0,0]]) {
    model(['JOIN','abc',active,has,taken],!active ? 'ERR\tNO_ACTIVE_SEASON' : has ? 'ERR\tSEASON_CHARACTER_EXISTS' : taken ? 'ERR\tUSERNAME_TAKEN' : 'OK');
  }
  for (const bad of ['ab','a'.repeat(33),'a-b','']) model(['JOIN',bad,1,0,0],'ERR\tINVALID_FORM');
  for (const [seasonal,status] of [[0,2],[1,1],[1,0],[1,2],[1,3]]) {
    model(['SWITCH',seasonal,status],seasonal && status !== 1 ? 'ERR\tSEASON_CHARACTER_UNPLAYABLE' : 'OK');
  }
  for (const [before,after] of [[1,0],[1,1],[0,1],[0,0]]) model(['RESUME',before,after],before ? 0 : after ? 1 : 2);
  for (const bad of [['WEEK',FIRST-1],['WEEK',END],['WIN',1],['NOPE'],['ADD','xp',1,1],['GROW',1,101,0,1,1]]) {
    model(bad,'ERR\t'+(bad[0] === 'WEEK' ? 'CLOCK_RANGE' : bad[0] === 'GROW' ? 'INVALID_STATE' : 'INVALID_FORM'));
  }
  // Written as text, because JavaScript cannot hold this number.
  model(['ADD','skill','9007199254740993','0'],'ERR\tPROGRESS_LIMIT');
  return {inputs,outputs,marks,coverage};
}

// Compare the unmodified stdout bytes, including the final line terminator.
function compare(inputs,expected,actual) {
  if (expected.equals(actual)) return;
  let offset = 0, line = 0, start = 0;
  while (offset < expected.length && expected[offset] === actual[offset]) {
    if (expected[offset] === 10) { line++; start = offset+1; }
    offset++;
  }
  throw Error('Probe mismatch at line '+(line+1)+' byte '+(offset-start+1)+' ['+(inputs[line] ?? 'EOF')+']');
}

function controls(inputs,outputs,expected,marks) {
  const labels = [];
  compare(inputs,expected,encode(outputs));
  function change(label,index,replacement) {
    assert.notEqual(outputs[index],replacement,label);
    assert.throws(() => compare(inputs,expected,encode(outputs.with(index,replacement))),
      new RegExp('Probe mismatch at line '+(index+1)+' '));
    labels.push(label);
  }
  change('sharedPodium',marks.podium,'3\t2\t1\t3\t1\t1\t3');
  change('reversedPodium',marks.podium,'3\t1\t1\t3\t2\t2\t3');
  change('sixthTiedCrown',marks.cut,'6\t6\t1\t5\t1\t4\t1\t3\t1\t2\t1\t1\t1');
  change('lowMemberFirst',marks.cut,'5\t1\t1\t2\t1\t3\t1\t4\t1\t5\t1');
  change('sundayWeek',marks.week,outputs[marks.week].split('\t').with(0,Date.UTC(2026,3,26)).join('\t'));
  change('noWindow',marks.week,outputs[marks.week].split('\t').with(2,0).join('\t'));
  change('unrankedViewer',marks.collect,outputs[marks.collect].split('\t').with(1,0).join('\t'));
  change('topPage',marks.collect,outputs[marks.collect+1]);
  change('lostExperience',marks.merge,outputs[marks.merge].split('\t').with(0,0).join('\t'));
  change('acceptedColumnOverflow',marks.limits+2,'2147483648');
  change('acceptedRefusal',marks.model+6+6,'OK');
  change('crlf',0,outputs[0]+'\r');
  return labels;
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/season_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs,outputs,marks,coverage} = await corpus(values.game);
  assert.equal(inputs.length,outputs.length);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs,outputs,expected,marks);
  const hashes = {source_sha256,input_sha256:hash(requests),output_sha256:hash(expected)};
  if (!values['reference-only']) {
    // Both streams are frozen before the independent probe runs.
    assert.equal(hashes.input_sha256,FROZEN.input_sha256);
    assert.equal(hashes.output_sha256,FROZEN.output_sha256);
    const result = spawnSync(positionals[0],[],{env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536});
    if (result.error) throw result.error;
    assert.equal(result.status,0);
    assert.equal(result.stderr.length,0);
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,...hashes,cases:inputs.length,coverage,negativeControls,
    probe:values['reference-only'] ? 'not run' : 'equal'}));
}

if (import.meta.main) await replay();
