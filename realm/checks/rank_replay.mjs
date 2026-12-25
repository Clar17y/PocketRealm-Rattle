// Node 24. node realm/checks/rank_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture,source_sha256} from './rank-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
const max32 = 0xffffffff, max64 = (1n << 64n)-1n;
const ids = n => Array.from({length:n},(_,i) => i+1);
const row = (id,score,flags) => ({id,score:BigInt(score),friend:false,blocked:false,recorded:true,...flags});
const profiles = ids(64).map(id => ({
  id, level:id === 64 ? 100 : id, xp:id === 64 ? max32 : (id-1)*137,
  levels:ids(15).map(i => id === 1 ? 1 : id === 64 ? 100 : 1+(id*17+i*11)%100),
  // No entry, a genuine zero, or nine selected bestiary rows per player.
  kills:id === 1 ? [] : id === 2 ? [0] : ids(9).map(i => id === 64 ? 1000000000 : (id*i)%19),
}));

// Independent arithmetic from the refresh fields. The service uses Number,
// so only this exact-integer projection applies beyond MAX_SAFE_INTEGER.
function scores({level,xp,levels,kills}) {
  return [level,xp,levels.reduce((a,b) => a+b),...levels.slice(0,14),
    kills.reduce((a,b) => a+BigInt(b),0n)].map(BigInt);
}

// Check service observations in numeric ID space, including every rank and
// the viewer's separate record. For synthetic u64 cases this supplies the answer.
export function model(roster,actor,friends,around) {
  const sorted = roster.filter(r => r.recorded && !r.blocked && (!friends || r.friend || r.id === actor))
    .sort((a,b) => a.score === b.score ? b.id-a.id : a.score > b.score ? -1 : 1)
    .map(({id,score},i) => [i+1,id,score]);
  const mine = sorted.find(([,id]) => id === actor) ?? null;
  const end = around && mine ? Math.max(25,Math.min(sorted.length,mine[0]+12)) : 25;
  return {count:sorted.length,mine,rows:sorted.slice(end-25,end)};
}

function request(players,actor,friends,around,roster) {
  return ['RANK',players,actor,+friends,+around,roster.length,
    ...roster.flatMap(r => [r.id,r.score,+r.friend,+r.blocked,+r.recorded])].join('\t');
}

export async function corpus(game) {
  const f = await fixture(profiles,game);
  const inputs = [], outputs = [], marks = {};
  const coverage = {metrics:f.categories.length,serviceScores:0,serviceBoards:0,
    top:0,around:0,offscreen:0,absent:0,privateBoards:0,exactScores:0,exactBoards:0,
    invalidMetrics:0,invalidRosters:0};
  function score(metric,{level,xp,levels},kills,value) {
    inputs.push(['SCORE',metric,level,xp,kills,...levels].join('\t'));
    outputs.push(String(value));
  }
  function rank(roster,actor,friends,around,observed) {
    const expected = model(roster,actor,friends,around);
    if (observed) {
      assert.deepEqual(observed,expected);
      coverage.serviceBoards++;
    } else {
      coverage.exactBoards++;
    }
    const {count,mine,rows} = observed ?? expected;
    if (around) coverage.around++;
    else coverage.top++;
    if (!mine) coverage.absent++;
    else if (!rows.some(([,id]) => id === actor)) coverage.offscreen++;
    inputs.push(request(roster.length,actor,friends,around,roster));
    outputs.push(['OK',count,mine?.[0] ?? 0,mine?.[2] ?? 0n,rows.length,...rows.flat()].join('\t'));
  }

  // Start with the actual refresh output. Read every personal score even
  // outside Top. Each metric contributes both windows to the probe.
  const matrix = profiles.map(scores);
  for (const [metric,slug] of f.categories.entries()) {
    const roster = profiles.map(({id,kills},i) =>
      row(id,matrix[i][metric],{recorded:slug !== 'total_kills' || kills.length > 0}));
    for (const [i,profile] of profiles.entries()) {
      const {id} = profile;
      const around = id % 2 === 0;
      const board = await f.read(slug,id,around);
      if (!roster[i].recorded) {
        assert.equal(board.mine,null);
        assert.equal(board.count,63);
      } else {
        assert.equal(board.mine[1],id);
        assert.equal(board.mine[2],matrix[i][metric]);
        score(metric,profile,matrix[i][17],board.mine[2]);
        coverage.serviceScores++;
      }
      if ([1,2,31,32,63,64].includes(id)) rank(roster,id,false,around,board);
    }
  }
  for (const metric of [18,19,max32]) {
    score(metric,profiles[2],42n,0n);
    coverage.invalidMetrics++;
  }

  // Give the service exactly the eligible members. For the social scenarios
  // these lists are explicit expectations, independent of model()'s filter.
  async function windows(roster,viewers,friends = false,visible = null) {
    f.seed(visible ? roster.filter(r => visible.includes(r.id)) : roster);
    for (const actor of viewers) {
      for (const around of [false,true]) {
        rank(roster,actor,friends,around,await f.read('character_xp',actor,around));
        if (visible) coverage.privateBoards++;
      }
    }
  }
  for (const n of [2,24,25,26,64]) {
    const members = ids(n);
    for (const tied of [true,false]) {
      const roster = members.map(id => row(id,tied ? 0 : (37*id)%11));
      if (n === 64 && tied) marks.ties = inputs.length; // P01 outside Top
      await windows(roster,members);
      await windows(roster.toReversed(),members);
    }
  }

  // The best player moves from accepted to removed to blocked. A recorded
  // zero stays ranked. A missing record suppresses even the viewer.
  for (const relation of [{friend:true},{},{blocked:true}]) {
    const roster = [row(1,0),row(2,7,{friend:true}),row(3,99,relation),
      row(4,100,{recorded:false,friend:true}),row(5,8,{blocked:true})];
    if (relation.blocked) marks.hidden = inputs.length;
    await windows(roster,[1],false,relation.blocked ? [1,2] : [1,2,3]);
    await windows(roster,[1],true,relation.friend ? [1,2,3] : [1,2]);
  }
  for (const recorded of [true,false]) {
    const solo = [row(2,7),row(1,9,{recorded})];
    await windows(solo,[1],true,recorded ? [1] : []);
    await windows(solo,[1],false,recorded ? [1,2] : [2]);
    // Exclude several high scores before counting and centering, across
    // the 25-row boundary. P01 either ranks last or gets Top with no rank.
    for (const count of [24,25,26,50]) {
      const roster = ids(64).map(id => row(id,id,{
        recorded:id !== 1 || recorded,friend:id > 1 && id <= count+1,blocked:id >= 60,
      }));
      const members = ids(count+1).slice(recorded ? 0 : 1);
      if (!recorded && count === 50) marks.absent = inputs.length;
      await windows(roster,[1],true,members);
      await windows(roster,[1],false,ids(59).slice(recorded ? 0 : 1));
    }
  }

  // Exact local boundaries. Adjacent unequal values would tie if converted
  // to doubles. Deliberately put the larger score on the lower ID.
  const wide = [max64,max64-1n,1n<<63n,(1n<<63n)-1n,(1n<<53n)+1n,1n<<53n,
    (1n<<53n)-1n,1n<<32n,BigInt(max32),0n,max64-1n];
  for (const kills of wide) {
    score(17,profiles[2],kills,kills);
    coverage.exactScores++;
  }
  marks.wide = inputs.length;
  const large = wide.map((value,i) => row(i+1,value));
  for (const roster of [large,large.toReversed(),ids(64).map(i => row(i,max64-BigInt(i)))]) {
    for (const {id} of roster) {
      for (const around of [false,true]) rank(roster,id,false,around);
    }
  }
  for (const recorded of [true,false]) {
    const mixed = ids(64).map(id => row(id,max64-BigInt(id),{
      recorded:id !== 32 || recorded,blocked:id === 1,friend:id > 1 && id % 3 !== 2 && id !== 32,
    }));
    for (const friends of [false,true]) {
      for (const around of [false,true]) rank(mixed,32,friends,around);
    }
  }

  // These are typed inputs with a truthful item count. Invalid data must be
  // rejected even when a row would be hidden or outside the requested window.
  marks.invalid = inputs.length;
  function invalid(players,actor,roster) {
    for (const friends of [false,true]) {
      inputs.push(request(players,actor,friends,friends,roster));
      outputs.push('ERR\tINVALID_RANKING');
      coverage.invalidRosters++;
    }
  }
  const pair = [row(1,1),row(2,2)];
  for (const n of [0,1,65]) invalid(n,1,ids(n).map(i => row(i,i)));
  for (const actor of [0,3,max32]) invalid(2,actor,pair);
  for (const rows of [[],pair.slice(0,1),pair.slice(1),[...pair,pair[1]]]) invalid(2,1,rows);
  for (const recorded of [false,true]) {
    for (const id of [0,1,3,max32]) invalid(2,1,[pair[0],row(id,0,{recorded})]);
    for (const flags of [{friend:true},{blocked:true}]) {
      invalid(2,1,[row(1,1,{recorded,...flags}),pair[1]]);
    }
    invalid(2,1,[pair[0],row(2,2,{friend:true,blocked:true,recorded})]);
  }
  invalid(64,1,[...ids(63).map(i => row(i,i)),row(63,0,{blocked:true})]);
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
  throw Error('Probe mismatch at line '+(line+1)+' byte '+(offset-start+1)+
    ' ['+(inputs[line] ?? 'EOF')+'], expected '+(expected[offset] ?? 'EOF')+
    ', received '+(actual[offset] ?? 'EOF'));
}

function controls(inputs,outputs,expected,{ties,hidden,absent,wide,invalid}) {
  const labels = [];
  const check = bytes => compare(inputs,expected,bytes);
  check(encode(outputs));
  function reject(name,index,bytes) {
    assert.throws(() => check(bytes),new RegExp('Probe mismatch at line '+(index+1)+' '));
    labels.push(name);
  }
  function change(name,index,replacement) {
    assert.notEqual(outputs[index],replacement,name);
    reject(name,index,encode(outputs.with(index,replacement)));
  }
  const top = outputs[ties].split('\t');
  change('tieOrder',ties,top.with(6,63).with(9,64).join('\t'));
  change('sharedRank',ties,top.with(8,1).join('\t'));
  change('offscreenRank',ties,top.with(2,0).join('\t'));
  change('clippedPage',ties,top.slice(0,-3).with(4,24).join('\t'));
  change('wrongWindow',ties+1,outputs[ties]);
  change('hiddenPlayer',hidden,outputs[hidden].replace('\t1\t2\t7','\t1\t3\t99'));
  change('hiddenCount',hidden,outputs[hidden].split('\t').with(1,3).join('\t'));
  change('inventedRank',absent+1,outputs[absent+1].split('\t').with(2,1).join('\t'));
  const large = outputs[wide].split('\t');
  change('myScore',wide,large.with(3,0).join('\t'));
  change('roundedScore',wide,large.with(7,Number(max64)).join('\t'));
  change('wrongMetric',0,'2');
  change('invalidAccepted',invalid,'OK\t0\t0\t0\t0');
  change('extraTab',0,outputs[0]+'\t');
  change('crlf',0,outputs[0]+'\r');
  reject('reorderedReplies',ties,encode(outputs.with(ties,outputs[ties+1]).with(ties+1,outputs[ties])));
  reject('omittedFinalLine',outputs.length-1,encode(outputs.slice(0,-1)));
  reject('missingLF',outputs.length-1,expected.subarray(0,-1));
  reject('extraLine',outputs.length,encode([...outputs,'']));
  return labels;
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/rank_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs,outputs,marks,coverage} = await corpus(values.game);
  assert.equal(inputs.length,outputs.length);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs,outputs,expected,marks);
  const hashes = {source_sha256,input_sha256:hash(requests),output_sha256:hash(expected)};
  // Freeze both streams before invoking the independent probe.
  assert.equal(hashes.input_sha256,'ab8a4a418bc94d46f675968602bc3a060efa5a7fba0c3b1ed4cf9c8604689996');
  assert.equal(hashes.output_sha256,'f52228c19a1372f41198a1a7d0de017ecfb00d7c89215938426066db874a8f69');
  if (positionals.length) {
    const result = spawnSync(positionals[0],[],{
      env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536,
    });
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:inputs.length,
    ...coverage,negativeControls,...hashes,
    observed:'Pinned refresh, categories, personal scores and Top/Around reads on synthetic data.',
    supplied:'In-memory Redis reverse ASCII ties, local eligibility and invalid inputs. '+
      'Exact u64 cases use source-derived BigInt arithmetic and numeric ID ordering.'}));
}

if (import.meta.main) await replay();
