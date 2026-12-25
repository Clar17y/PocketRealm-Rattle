// Node 24. node realm/checks/casino_replay.mjs PROBE|--reference-only
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {column,decide,dozen,kinds} from '../../roulette/game.mjs';
import {casino,source_sha256} from './casino-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
export const range = (from,to) => Array.from({length:Math.max(0,to-from+1)},(_,i) => from+i);
export const sum = list => list.reduce((a,b) => a+b,0);
const SPAN = 2**32, INTEGER = 2_147_483_647, ROUNDS = 230;
const phases = ['idle','betting','spinning','result'];

// Every bet that the pinned rules accept, once, with its numbers in ascending
// order. They accept no other pair or set of four numbers from 0 to 36.
function board({engine,texts}) {
  const of = (type,sets) => sets.map(n => ({type,value:n.join(','),n}))
    .filter(({value}) => engine.validateBet(type,value,1).valid);
  const wheel = range(0,36), after = n => range(n+1,36);
  const pairs = of('split',wheel.flatMap(a => after(a).map(b => [a,b])));
  const squares = of('corner',wheel.flatMap(a => after(a).flatMap(b => after(b).flatMap(c =>
    after(c).map(d => [a,b,c,d])))));
  assert.deepEqual(squares.map(s => s.value),texts.CORNER_POSITIONS.map(c => c.value));
  assert.deepEqual(texts.BOARD_ROWS.flat(),wheel.slice(1));
  return [
    ...of('straight',range(-1,40).map(n => [n])),
    ...['red','black','odd','even'].map(type => ({type,value:type,n:[]})),
    ...[1,2,3].map(i => ({type:'dozen',value:dozen[i],n:[i]})),
    ...[1,2,3].map(i => ({type:'column',value:column[i],n:[i]})),
    ...squares, ...pairs.filter(({n:[a]}) => !a),
    ...[1,3].flatMap(step => pairs.filter(({n:[a,b]}) => a && b-a === step)),
  ];
}

// How many states of the game's own 32-bit generator fit seven results.
function guesses(start) {
  const step = word => (Math.imul(word,1_664_525)+1_013_904_223)>>>0;
  const slot = word => Math.floor(word/SPAN*37);
  const seen = [];
  for (let word = start, i = 0; i < 7; i++, word = step(word)) seen.push(slot(word));
  let left = 0;
  for (let word = Math.ceil(seen[0]*SPAN/37); word < (seen[0]+1)*SPAN/37; word++) {
    let state = word, i = 0;
    while (i < 7 && slot(state) === seen[i]) { i++; state = step(state); }
    left += i === 7;
  }
  return left;
}

export async function corpus() {
  const c = await casino(), {engine,draws} = c;
  const inputs = [], outputs = [], marks = {};
  const row = (verb,input,output) => {
    outputs.push(['OK',...output].join('\t'));
    return inputs.push([verb,...input].join('\t'))-1;
  };
  const coverage = {places:0,payments:0,spins:0,rounds:0,lateBets:0,accepted:0,refused:{},winners:0,
    bigWins:0,ownBets:0,roundReads:0,historyReads:0,exchanges:0,exchangeRefused:{},outsideTown:0,lostStakes:0};
  let seed = 20_261_224;
  const next = () => seed = (Math.imul(seed,1_103_515_245)+12_345)>>>0;
  const pick = n => Math.floor(next()/SPAN*n);

  // The board, all payments and the wheel.
  const places = board(c), place = (type,value) => places.findIndex(p => p.type === type && p.value === value);
  assert.equal(coverage.places = places.length,129);
  for (const [id,{type,value,n}] of places.entries()) {
    row('SPOT',[id],[kinds.indexOf(type),...n,0,0,0,0].slice(0,5));
    for (const result of range(0,36)) for (const amount of [1,2,10,999,1000]) {
      const at = row('PAYS',[id,amount,result],[decide(type,value,amount,result)[3]]);
      if (id === 47 && result === 5 && amount === 10) marks.square = at;
      coverage.payments++;
    }
  }
  for (const id of [129,130,SPAN-1]) row('SPOT',[id],[9,0,0,0,0]);
  function spin(word) {
    const {random} = Math;
    Math.random = () => word/SPAN;
    try { return engine.generateSpinResult(); } finally { Math.random = random; }
  }
  const edges = range(0,37).flatMap(n => [-1,0,1].map(d => Math.ceil(n*SPAN/37)+d)).filter(w => w >= 0 && w < SPAN);
  for (const word of [...edges,...range(1,400).map(next)]) {
    for (const elapsed of [60_000,SPAN-1]) row('REVEAL',[elapsed,word],[spin(word)]);
    for (const elapsed of [0,49_999,50_000,59_999]) marks.silent = row('REVEAL',[elapsed,word],[]);
    coverage.spins++;
  }

  // One table. `round` is what a native table file holds, `held` the bets that
  // each player's own file still has to settle, `past` the player's own list.
  let now, round, held, results, past, view;
  const rounds = new Map(), wait = until => c.at(now = until);
  function open(players) {
    wait(1_800_000_000_000);
    round = {number:0,started:now};
    held = Object.fromEntries(players.map(p => [p.id,[]]));
    results = [], past = [], view = c.open(players);
  }
  // Only the request that settles a round may draw. Record what it paid.
  async function send(run) {
    const due = round.id && round.result === undefined && now-round.started >= 60_000;
    const before = Object.fromEntries(c.db.players.map(p => [p.id,{...p}]));
    if (due) draws.push(round.word);
    const answer = await run();
    assert.equal(draws.length,0);
    if (due) settle(before);
    return answer;
  }
  function settle(before) {
    const {id,number,word} = round, elapsed = now-round.started, mine = held.me;
    const {result} = c.db.rounds.at(-1);
    assert.equal(result,spin(word));
    round.result = result;
    for (const [player,bets] of Object.entries(held)) {
      if (!bets.length) continue;
      const {gold,peak} = before[player], after = c.player(player);
      const stored = c.db.bets.filter(b => b.roundId === id && b.playerId === player);
      assert.deepEqual(stored.map(b => [place(b.betType,b.betValue),b.amount]),bets);
      const payout = sum(stored.map(b => b.payout)), input = [word,gold,peak,...bets.flat()];
      const at = row('SETTLE',[elapsed,...input],[1,result,payout,after.gold,after.peak]);
      row('SETTLE',[59_999,...input],[0,37,0,gold,peak]);
      if (payout) { marks.settled = at; coverage.winners++; }
      if (payout >= c.constants.BIG_WIN_THRESHOLD) coverage.bigWins++;
      held[player] = [];
    }
    const list = c.db.rounds.toReversed().slice(0,200).map(r => r.result);
    marks.remembered = row('REMEMBER',[result,...results],results = list);
    coverage.rounds++;
    if (mine.length) own(number,result,mine);
  }
  // The browser keeps the newest fifty bets and what each of them paid.
  function own(number,result,mine) {
    rounds.set(round.id,[number,result]);
    const {sessionBets,sessionProfit} = view();
    const shown = sessionBets.map(b => [...rounds.get(b.roundId),place(b.betType,b.betValue),b.amount]);
    const at = row('ARCHIVE',[number,result,mine.length,...mine.flat(),...past.flat()],shown.flat());
    if (mine.length > 1) marks.archived = at;
    const [returned,staked] = ['payout','amount'].map(k => sum(sessionBets.map(b => b[k])));
    assert.equal(returned-staked,sessionProfit);
    marks.totals = row('TOTALS',shown.flat(),[returned,staked]);
    past = shown;
    coverage.ownBets += mine.length;
  }
  async function bet(id,spot,amount) {
    const {type,value} = places[spot] ?? {type:'other',value:'?'};
    const old = {...round}, elapsed = now-old.started, before = c.player(id).gold;
    const begun = c.db.rounds.length, stored = c.db.bets.length;
    c.calls.length = 0;
    // The route adds the counters, but its schema refuses some bets earlier.
    const answer = await send(() => amount > 0 && places[spot] ?
      c.request(id,'POST /roulette/bet',{betType:type,betValue:value,amount}) : c.bet(id,type,value,amount));
    const {gold} = c.player(id), count = held[id].length, paid = round.result !== old.result;
    let reason = 0, fresh = 0;
    if (answer.code === 'OK') {
      assert.deepEqual([answer.body.goldRemaining,gold],[before-amount,before-amount]);
      assert.deepEqual(c.calls,[['progress',id,'casino_bets',1],['progress',id,'casino_wagers',amount],
        ['count',id,{totalBetsPlaced:1,totalGoldWagered:amount}],
        ['achievements',id,{statKeys:['totalBetsPlaced','totalGoldWagered']}]]);
      fresh = c.db.rounds.length-begun;
      if (fresh) round = {number:old.number+1,started:now,id:answer.body.roundId,word:next()};
      assert.equal(answer.body.roundId,round.id);
      held[id].push([spot,amount]);
      if (id === 'me') view().trackBet(type,value,amount,round.id);
      coverage.accepted++;
    } else {
      const invalid = answer.code === 'INVALID_BET';
      if (invalid) assert.equal(answer.message,engine.validateBet(type,value,amount).error);
      reason = invalid ? decide(type,value,amount,0)[0] :
        {BETTING_CLOSED:11,INSUFFICIENT_GOLD:12,BET_LIMIT:13}[answer.code];
      assert.ok(reason,answer.code);
      assert.equal(c.db.bets.length,stored);
      if (paid) coverage.lateBets++;
      else assert.deepEqual([gold,c.calls],[before,[]]);
      coverage.refused[reason] = (coverage.refused[reason] ?? 0)+1;
    }
    // A native player is paid first, so a late bet sees the new balance.
    marks[reason] = row('ADMIT',[old.number,elapsed,count ? old.number : 0,count,paid ? gold : before,spot,amount],
      [reason,gold,round.number,fresh]);
    return answer.code;
  }
  async function read(id) {
    const {body} = await send(() => c.request(id,'GET /roulette/round')), elapsed = now-round.started;
    assert.deepEqual([body.roundId,body.result ?? undefined,body.timeRemainingMs,body.bets.length],
      [round.id,round.result,Math.max(0,60_000-elapsed),c.db.bets.filter(b => b.roundId === round.id).length]);
    row('PHASE',[round.started,now],[elapsed,phases.indexOf(body.phase)]);
    coverage.roundReads++;
  }
  // The table's list, its last twenty numbers, and both orders of the counts.
  async function history(id) {
    const {body:{history:recent}} = await c.request(id,'GET /roulette/history');
    const {body:{stats}} = await c.request(id,'GET /roulette/stats');
    assert.deepEqual(recent.map(h => h.result),results.slice(0,20));
    assert.deepEqual(stats.map(s => s.number),range(0,36));
    const [hot,cold] = [c.hot,c.cold].map(order => order(stats).map(s => s.number));
    const rank = (list,n) => n ? list.indexOf(n) : 37;
    marks.heat = row('HEAT',results,stats.flatMap(s =>
      [s.count,rank(hot,s.number),rank(cold,s.number),Math.round(c.width(s)*100)]));
    coverage.historyReads++;
  }
  async function exchange(id,turns,amount) {
    const player = c.player(id), {gold,peak} = player, bank = () => c.db.banks.find(b => b.id === id);
    // Turns earned over time are compared elsewhere.
    Object.assign(bank(),{currentTurns:turns,regenProgress:0,lastRegenAt:new Date(now)});
    c.calls.length = 0;
    const {code,body} = await c.request(id,'POST /exchange',{turns:amount}), after = c.player(id);
    const reason = ['OK','VALIDATION_ERROR','INSUFFICIENT_TURNS','22003'].indexOf(code);
    if (reason) {
      assert.ok(reason > 0,code);
      assert.deepEqual([after.gold,after.peak,bank().currentTurns,c.calls],[gold,peak,turns,[]]);
      coverage.exchangeRefused[reason] = (coverage.exchangeRefused[reason] ?? 0)+1;
    } else {
      assert.deepEqual(body,{turnsSpent:amount,goldGained:amount,goldBalance:after.gold,turnsRemaining:turns-amount});
      assert.deepEqual(c.calls,[['count',id,{totalTurnsExchanged:amount}],
        ['achievements',id,{statKeys:['totalTurnsExchanged']}],['achievements',id,{statKeys:['peakGoldHeld']}]]);
      coverage.exchanges++;
    }
    const at = row('EXCHANGE',[turns,gold,peak,amount],[reason,after.gold,after.peak]);
    if (!reason) marks.exchange = at;
  }

  // Four players share a table for 230 rounds. Each round begins with a bet.
  const names = ['me','p2','p3','p4'];
  open(names.map((id,i) => ({id,gold:[9_000,6_000,3_000,40][i]})));
  for (const n of range(1,ROUNDS)) {
    if (c.player('me').gold < 5_000) await exchange('me',50_000,50_000);
    await bet('me',pick(129),1+pick(1000));
    await read('p2');
    if (n % 11 === 0) for (const _ of range(1,12)) await bet('me',pick(129),1);
    const times = [...range(1,pick(16)).map(() => pick(60_000)),...(n % 7 ? [] : [49_999,50_000,59_999])];
    for (const t of times.sort((a,b) => a-b)) {
      wait(round.started+t);
      const id = names[pick(4)];
      if (pick(8)) await bet(id,pick(20) ? pick(129) : 129,[0,1,10,100,1000,1001][pick(6)]);
      else await read(id);
    }
    wait(round.started+60_000+[0,1,pick(4_000)][n % 3]);
    if (n % 5) await read('p3');
    else await bet(names[n % 4],17,1);
    await bet('me',0,5);
    await read('me');
    if ([1,2,19,20,21,60,199,200,201,ROUNDS].includes(n)) await history('p4');
    wait(round.started+70_000+pick(100_000));
  }

  // Every gate next to its limit, in a round that somebody else opened.
  open([{id:'me'},{id:'p2',gold:10}]);
  await bet('p2',0,1);
  for (const elapsed of [0,49_999,50_000,59_999]) {
    wait(round.started+elapsed);
    for (const spot of [0,38,47,128,129]) for (const amount of [0,1,1000,1001])
    for (const spare of [-1,0,1]) for (const count of [0,1,11,12]) {
      c.player('me').gold = Math.max(0,amount+spare);
      held.me = Array(count).fill([0,1]);
      c.db.bets.splice(1,Infinity,...range(1,count).map(i => ({id:'old-'+i,roundId:round.id,playerId:'me'})));
      await bet('me',spot,amount);
    }
  }

  // Exchanges, and players who are not in a town.
  for (const turns of [0,1,500,64_799,64_800]) for (const gold of [0,1,INTEGER-500,INTEGER-1,INTEGER])
  for (const peak of [gold,INTEGER]) for (const amount of [0,1,499,500,501,64_800,64_801,1_000_000]) {
    open([{id:'me',gold,peak}]);
    await exchange('me',turns,amount);
  }
  for (const [currentZoneId,code] of [['wild','NOT_IN_TOWN'],[null,'NO_ZONE']]) {
    open([{id:'me',gold:500,turns:500,currentZoneId}]);
    for (const [path,body] of [['POST /exchange',{turns:5}],
      ['POST /roulette/bet',{betType:'red',betValue:'red',amount:5}]]) {
      assert.equal((await c.request('me',path,body)).code,code);
      assert.deepEqual([c.player('me').gold,c.db.banks[0].currentTurns,c.db.rounds,c.calls],[500,500,[],[]]);
      coverage.outsideTown++;
    }
  }

  // A win on 17 and one on black. The original loses all stakes if nobody asks
  // for seventy seconds, and if one payment does not fit. The native rows here
  // are the same payments, worked out from the pinned multipliers.
  const word = Math.ceil(17*SPAN/37);
  async function pair(gold) {
    open([{id:'me',gold},{id:'p2',gold:500}]);
    await bet('me',17,10);
    await bet('p2',38,20);
    await read('p2'); // The browser learns the round from the event that this sends.
    round.word = word;
  }
  async function unpaid(gold) {
    const {body} = await c.request('p2','GET /roulette/round');
    assert.deepEqual([body.phase,body.bets],['betting',[]]);
    assert.deepEqual(c.db.rounds.map(r => r.result),[null,null]);
    assert.deepEqual(c.db.bets.map(b => b.payout),[null,null]);
    assert.deepEqual(c.db.players.map(p => p.gold),[gold-10,480]);
    coverage.lostStakes += 2;
  }
  await pair(500);
  wait(round.started+69_999);
  await send(() => c.request('p2','GET /roulette/round'));
  assert.deepEqual(c.db.players.map(p => p.gold),[850,520]);
  await pair(500);
  wait(round.started+70_000);
  await unpaid(500);
  row('SETTLE',[70_000,word,490,0,17,10],[1,17,360,850,850]);
  row('SETTLE',[70_000,word,480,0,38,20],[1,17,40,520,520]);
  await pair(INTEGER-100);
  wait(round.started+60_000);
  draws.push(word);
  for (const code of ['22003','LOCK_CONTENTION']) {
    assert.equal((await c.request('p2','GET /roulette/round')).code,code);
  }
  wait(round.started+70_000);
  await unpaid(INTEGER-100);
  marks.full = row('SETTLE',[60_000,word,INTEGER-110,0,17,10],[2,17,360,INTEGER-110,0]);
  row('SETTLE',[60_000,word,480,0,38,20],[1,17,40,520,520]);
  // The original keeps a result on display for five seconds after it was first
  // asked for. The native display ends with the clock of the round.
  row('PHASE',[0,64_999],[64_999,3]);
  row('PHASE',[0,65_000],[65_000,0]);

  // Lists that a few hundred spins do not give.
  open([{id:'me'}]);
  for (const list of [[],Array(200).fill(17),Array(230).fill(0),range(0,199).map(i => 36-i%37),
    range(1,11).flatMap(n => Array(n).fill(n))]) {
    c.db.rounds.splice(0,Infinity,...list.map((result,i) =>
      ({id:i,spinNumber:list.length-i,result,resolvedAt:new Date(now-i)})));
    results = list;
    await history('me');
  }
  coverage.guesses = [1,2,3].map(n => guesses(Math.imul(n,0x9e3779b1)>>>0));
  assert.deepEqual(coverage.guesses,[1,1,1]);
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

// Alter one reply at a time. The comparison has to stop at exactly that line.
export function tamper(inputs,outputs,expected) {
  const labels = [];
  const check = bytes => compare(inputs,expected,bytes);
  check(encode(outputs));
  function reject(name,index,bytes) {
    assert.throws(() => check(bytes),new RegExp('Probe mismatch at line '+(index+1)+' '));
    labels.push(name);
  }
  // Field 0 is the word OK.
  function change(name,index,field,value) {
    const fields = outputs[index].split('\t'), old = fields[field];
    fields[field] = typeof value === 'function' ? value(Number(old)) : value;
    assert.notEqual(String(fields[field]),old,name);
    reject(name,index,encode(outputs.with(index,fields.join('\t'))));
  }
  const replace = (name,index,reply) => reject(name,index,encode(outputs.with(index,reply)));
  function endings() {
    replace('extraField',0,outputs[0]+'\t');
    replace('crlf',0,outputs[0]+'\r');
    reject('omittedFinalLine',outputs.length-1,encode(outputs.slice(0,-1)));
    reject('missingLF',outputs.length-1,expected.subarray(0,-1));
    reject('extraLine',outputs.length,encode([...outputs,'']));
    return labels;
  }
  return {change,replace,endings};
}

function controls({change,replace,endings},marks) {
  change('squareNotPaid',marks.square,1,0);
  replace('earlyResult',marks.silent,'OK\t17');
  change('freeBet',marks[0],2,gold => gold+1);
  change('closedBetAccepted',marks[11],1,0);
  change('thirteenthBet',marks[13],1,0);
  change('wrongRound',marks[0],3,n => n+1);
  change('payment',marks.settled,3,n => n+1);
  change('balance',marks.settled,4,n => n-1);
  change('forgottenPeak',marks.settled,5,0);
  change('partialPayment',marks.full,1,1);
  change('freeExchange',marks.exchange,2,n => n+1);
  change('lostHistory',marks.remembered,200,37);
  change('ownBetOrder',marks.archived,3,n => n+1);
  change('ownTotals',marks.totals,1,n => n+1);
  change('hotOrder',marks.heat,6,n => n+1);
  change('bar',marks.heat,8,n => n+1);
  return endings();
}

export async function replay({corpus,controls,source_sha256,input_sha256,output_sha256,observed,supplied}) {
  const [probe,...rest] = process.argv.slice(2);
  if (!probe || rest.length) throw Error('Expected a probe or --reference-only');
  const {inputs,outputs,marks,coverage} = await corpus(), compared = probe !== '--reference-only';
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(tamper(inputs,outputs,expected),marks);
  const hashes = {source_sha256,input_sha256:hash(requests),output_sha256:hash(expected)};
  // Freeze both streams before the native probe runs.
  assert.deepEqual(hashes,{source_sha256,input_sha256,output_sha256});
  if (compared) {
    const result = spawnSync(probe,[],{env:{},input:requests,timeout:90_000,maxBuffer:expected.length+65_536});
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared,rows:inputs.length,...coverage,negativeControls,...hashes,observed,supplied}));
}

if (import.meta.main) {
  await replay({corpus,controls,source_sha256,
    input_sha256:'772b4747f329449a906f82f653a8ab0c0565cc375dff9cb441b2e0e182eff01b',
    output_sha256:'c6d9d7d92f4c4ee3b81cf8a47fe707299c082c35d1abb2082d8cc73305eb7695',
    observed:'Pinned casino routes, round service, turn bank, bet validation and payment, the browser list of own '+
      'bets, and the screen expressions for hot and cold numbers.',
    supplied:'In-memory tables with a 32-bit gold column, expiring Redis keys, one browser, the clock and the '+
      'draws. Payments that the original never makes come from its multipliers.'});
}
