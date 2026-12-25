// Node 24. node realm/checks/casino_goals_replay.mjs PROBE|--reference-only
// Goals and rankings of casino play. The bets themselves are compared in casino_replay.mjs.
import assert from 'node:assert/strict';
import {TOTALS,parlor,source_sha256} from './casino-goals-reference.mjs';
import {range,replay,sum} from './casino_replay.mjs';
import {model} from './rank_replay.mjs';

const EXCHANGE = 'POST /exchange', BET = 'POST /roulette/bet', ROUND = 'GET /roulette/round';
const SPAN = 2**32, INTEGER = 2_147_483_647, EDGE = 1n << 63n;
const ME = 'P01', [RED,BLACK] = [1,2]; // Numbers of these colors.
const member = i => 'P'+String(i).padStart(2,'0');
// What an exchange, a bet and a payment that is not empty check.
const CHECKED = [['totalTurnsExchanged','peakGoldHeld'],['totalBetsPlaced','totalGoldWagered'],['peakGoldHeld']];

export async function corpus() {
  const p = await parlor(), {c,boards,goals} = p;
  const inputs = [], outputs = [], marks = {};
  const row = (verb,input,output) => {
    outputs.push(['OK',...output].join('\t'));
    return inputs.push([verb,...input].join('\t'))-1;
  };
  const coverage = {exchanges:0,bets:0,payments:0,emptyPayments:0,unlocked:Object.fromEntries(goals.map(g => [g.n,0])),
    mostAtOnce:0,refused:{},rounds:0,boards:0,losses:0,profits:0,evenScores:0,sharedScores:0,unranked:0,exactBoards:0};
  assert.deepEqual(goals.map(g => g.n),range(121,130));
  let seed = 20_261_225, now, started, names;
  const pick = n => Math.floor((seed = (Math.imul(seed,1_103_515_245)+12_345)>>>0)/SPAN*n);
  const wait = until => c.at(now = until);
  function open(players) {
    wait(1_800_000_000_000);
    names = players.map(player => player.id);
    p.open(players);
  }

  // Independent of the original's own search: the numbers in its definitions.
  const reached = (keys,totals,owned) => goals.filter(g => keys.includes(g.statKey) &&
    totals[TOTALS.indexOf(g.statKey)] >= g.threshold && !owned.includes(g.n)).map(g => g.n);

  // One request, and a reply for everything in it that can check a goal.
  async function ask(id,path,body,number = pick(37)) {
    const last = c.db.rounds.at(-1), rounds = c.db.rounds.length;
    const due = last?.result === null && now-started >= 60_000;
    const before = names.map(name => [p.totals(name),p.owned(name)]);
    if (due) c.draws.push(Math.ceil(number*SPAN/37));
    const {code,fresh} = await p.request(id,path,body), accepted = code === 'OK' ? [EXCHANGE,BET].indexOf(path) : -1;
    assert.equal(c.draws.length,0);
    if (c.db.rounds.length > rounds) started = now;
    const events = [];
    if (due) {
      assert.equal(c.db.rounds.at(-1).result,number);
      coverage.rounds++;
      for (const name of names) {
        const mine = c.db.bets.filter(b => b.roundId === last.id && b.playerId === name);
        if (mine.length) events.push([2,name,sum(mine.map(b => b.payout))]);
      }
    }
    if (accepted >= 0) events.push([accepted,id,0]);
    let found = 0;
    for (const [event,name,payout] of events) {
      const totals = p.totals(name), owned = before[names.indexOf(name)][1];
      const got = fresh.filter(([player]) => player === name).map(([,n]) => n), lost = event === 2 && !payout;
      const keys = lost ? [] : CHECKED[event], at = row('GOALS',[event,payout,...totals,...owned],got);
      assert.deepEqual(got,reached(keys,totals,owned));
      found += got.length;
      for (const n of got) coverage.unlocked[n]++;
      coverage.mostAtOnce = Math.max(coverage.mostAtOnce,got.length);
      coverage[lost ? 'emptyPayments' : ['exchanges','bets','payments'][event]]++;
      if (got.length === 5) marks.several = at;
      if (lost && !owned.includes(129) && totals[0] >= 100_000) marks.lost = at;
      const near = goals.find(g => keys.includes(g.statKey) && !owned.includes(g.n) &&
        totals[TOTALS.indexOf(g.statKey)] === g.threshold-1);
      if (near && !got.length) [marks.below,marks.near] = [at,near.n];
      if (!got.length && reached(keys,totals,[]).length) marks.owned = at;
    }
    // Nothing else changes a count or unlocks a goal, whether it was refused or only read.
    assert.equal(fresh.length,found);
    const touched = events.map(([,name]) => name);
    names.forEach((name,i) => touched.includes(name) || assert.deepEqual([p.totals(name),p.owned(name)],before[i]));
    // Only an accepted bet moves the two quests. The original asks for this without waiting for it.
    assert.deepEqual(c.calls,accepted === 1 ?
      [['progress',id,'casino_bets',1],['progress',id,'casino_wagers',body.amount]] : []);
    if (code !== 'OK') coverage.refused[code] = (coverage.refused[code] ?? 0)+1;
    return code;
  }
  const bet = (id,amount,value = 'red',type = value) => ask(id,BET,{betType:type,betValue:value,amount});
  async function spin(number,id = ME) {
    wait(started+60_000);
    await ask(id,ROUND,undefined,number);
  }
  const later = () => wait(now+70_000);

  // Every goal one below, at and one above its number, by each way to get there,
  // and with nothing, all smaller ones or this one unlocked before.
  const alone = (gold,peak,counts,owned) => open([{id:ME,gold,peak,turns:500,counts,owned}]);
  const ways = {
    totalTurnsExchanged:[async (total,owned) => {
      alone(0,0,[0,0,total-500],owned);
      await ask(ME,EXCHANGE,{turns:500});
    }],
    totalBetsPlaced:[async (total,owned) => {
      alone(9,0,[total-1,0,0],owned);
      if (total) await bet(ME,1);
    }],
    totalGoldWagered:[1,1000].map(amount => async (total,owned) => {
      alone(amount,0,[20_000,total-amount,0],owned);
      await bet(ME,amount);
    }),
    peakGoldHeld:[
      async (total,owned) => { alone(total-500,0,[0,0,0],owned); await ask(ME,EXCHANGE,{turns:500}); },
      async (total,owned) => { alone(total-10,0,[0,0,0],owned); await bet(ME,10); await spin(RED); },
      // The balance is low now. What counts is the highest one from before.
      async (total,owned) => { alone(0,total,[0,0,0],owned); await ask(ME,EXCHANGE,{turns:1}); },
      async (total,owned) => { alone(10,total,[0,0,0],owned); await bet(ME,10); await spin(RED); },
      // A lost round checks nothing, however much gold there is.
      async (total,owned) => { alone(total+10,total,[0,0,0],owned); await bet(ME,10); await spin(BLACK); },
    ],
  };
  for (const {n,statKey,threshold} of goals) for (const total of [threshold-1,threshold,threshold+1]) {
    const smaller = goals.filter(g => g.statKey === statKey && g.threshold < threshold).map(g => g.n);
    for (const owned of [[],smaller,[...smaller,n]]) for (const way of ways[statKey]) await way(total,owned);
  }

  // Everything has been reached and nothing was unlocked. Each step finds only its own goals.
  const full = [20_000,10_000_000,1_000_000], rich = 10_000_000;
  for (const owned of [[],[122,126,129],range(121,130)]) {
    alone(rich,rich,full,owned);
    await bet(ME,10);
    await spin(BLACK);
    later();
    await bet(ME,10);
    await spin(RED);
    await ask(ME,EXCHANGE,{turns:500});
    assert.deepEqual(p.owned(ME),range(121,130));
    alone(rich,rich,full,owned);
    await ask(ME,EXCHANGE,{turns:500});
  }

  // Refused with the same totals, so that any count or check would show.
  for (const [currentZoneId,code] of [['wild','NOT_IN_TOWN'],[null,'NO_ZONE']]) {
    open([{id:ME,gold:rich,peak:rich,turns:500,counts:full,currentZoneId}]);
    assert.deepEqual([await ask(ME,EXCHANGE,{turns:5}),await bet(ME,5)],[code,code]);
  }
  alone(INTEGER,rich,full);
  assert.deepEqual([await ask(ME,EXCHANGE,{turns:0}),await ask(ME,EXCHANGE,{turns:501}),await ask(ME,EXCHANGE,{turns:1})],
    ['VALIDATION_ERROR','INSUFFICIENT_TURNS','22003']);
  assert.deepEqual([await bet(ME,0),await bet(ME,1001),await bet(ME,5,'37','straight'),await bet(ME,5,'x','other')],
    ['VALIDATION_ERROR','INVALID_BET','INVALID_BET','VALIDATION_ERROR']);
  for (const path of [ROUND,'GET /roulette/history','GET /roulette/stats']) assert.equal(await ask(ME,path),'OK');
  wait(started+50_000);
  assert.equal(await bet(ME,5),'BETTING_CLOSED');
  open([{id:ME,gold:20,peak:rich,counts:full,owned:range(121,125)}]);
  for (const _ of range(1,12)) await bet(ME,1);
  assert.deepEqual([await bet(ME,9),await bet(ME,1)],['INSUFFICIENT_GOLD','BET_LIMIT']);

  // One payment for a whole table. Somebody without a bet asks for it.
  open([{id:ME,gold:99_990},{id:'P02',gold:500},{id:'P03',gold:200_000,peak:200_000},{id:'P04',gold:10,peak:1_000_000},
    {id:'P05',gold:300_000,peak:300_000}]);
  await bet(ME,10);
  await bet('P02',10);
  await bet('P03',10,'black');
  await bet('P04',10,'1','straight');
  await spin(RED,'P05');
  assert.deepEqual(names.map(name => p.owned(name).filter(n => n > 121)),[[129],[],[],[129,130],[]]);

  // Four players who come near all numbers in the course of their play.
  open([[950_000,960_000,[5_000,9_980_000,985_000]],[99_000,99_500,[90,95_000,99_800]],[0,0,[0,0,0]],[40,9_000,[3,9_900,9_000]]]
    .map(([gold,peak,counts],i) => ({id:member(i+1),gold,peak,counts,turns:500})));
  for (const _ of range(1,80)) {
    for (const name of names) {
      const bank = c.db.banks.find(b => b.id === name);
      Object.assign(bank,{currentTurns:500,regenProgress:0,lastRegenAt:new Date(now)});
      if (!pick(3)) await ask(name,EXCHANGE,{turns:1+pick(600)});
      for (const _ of range(1,pick(4))) {
        const [value,type] = [['red'],['even'],['17','straight'],['1st12','dozen']][pick(4)];
        await bet(name,[1,50,900,1001][pick(4)],value,type);
      }
    }
    if (c.db.rounds.at(-1)?.result === null) await spin(pick(37),names[pick(4)]);
    later();
  }
  assert.ok(Object.values(coverage.unlocked).every(n => n > 2));

  // The rankings of the first n members, from the bets that the casino has stored.
  const signed = score => score < 0n ? [1,-score] : [0,score];
  function show(metric,actor,around,players,{count,mine,rows}) {
    const place = mine ? [mine[0],...signed(mine[2])] : [0,0,0];
    return row('BOARD',[metric,actor,+around,...players.flat()],
      [count,...place,...rows.flatMap(([rank,id,score]) => [rank,id,...signed(score)])]);
  }
  const roster = (metric,players) => players.map(([placed,playing,wagered,staked,paid],i) => {
    const finished = BigInt(wagered)-BigInt(staked);
    return {id:i+1,score:metric ? finished : BigInt(paid)-finished,friend:false,blocked:false,recorded:placed > playing};
  });
  async function rank(actors) {
    await boards.refresh();
    const players = names.map(name => {
      const mine = c.db.bets.filter(b => b.playerId === name), playing = mine.filter(b => b.payout === null);
      const [all,staked] = [mine,playing].map(list => sum(list.map(b => b.amount)));
      return [mine.length,playing.length,all,staked,sum(mine.map(b => b.payout))];
    });
    for (const [metric,slug] of ['casino_profit','casino_wagered'].entries()) {
      const scores = roster(metric,players);
      for (const actor of actors) for (const around of [false,true]) {
        const seen = await boards.read(slug,actor,around), at = show(metric,actor,around,players,seen);
        assert.deepEqual(seen,model(scores,actor,false,around));
        coverage.boards++;
        if (!seen.mine) coverage.unranked++;
        if (!metric && seen.mine) coverage[seen.mine[2] < 0n ? 'losses' : seen.mine[2] ? 'profits' : 'evenScores']++;
        if (!metric && seen.mine?.[2] < 0n) marks.loss = at;
        if (seen.rows.length > 1 && seen.rows[0][2] === seen.rows[1][2]) { marks.shared = at; coverage.sharedScores++; }
        if (seen.count && seen.count < names.length) marks.open = at;
      }
    }
    return players;
  }
  for (const n of [2,24,25,26,64]) {
    open(range(1,n).map(i => ({id:member(i),gold:50_000})));
    const actors = n < 64 ? range(1,n) : [1,2,12,13,14,25,26,32,33,51,52,53,63,64];
    await rank(actors); // Nobody has bet.
    // The first half bets, and the first of them on both colors, which returns the stake.
    const half = range(1,Math.ceil(n/2));
    for (const i of half) await bet(member(i),10,['red','black','odd'][i%3]);
    if (n > 2) await bet(ME,10,'red');
    await rank(actors); // Nobody has a result.
    await spin(RED);
    later();
    await rank(actors);
    // Everybody but the last member. The last one only has an open bet after this.
    for (const i of range(1,n-1)) await bet(member(i),1+pick(9),['1','2','3'][i%3],'straight');
    await spin(BLACK);
    later();
    for (const i of [1,2,n]) await bet(member(i),700);
    await rank(actors);
  }

  // Without any paid bet the original keeps the old table, too.
  const stale = await boards.read('casino_wagered',1,false);
  c.db.bets.length = 0;
  await boards.refresh();
  assert.ok(stale.count === 63 && stale.rows.length === 25);
  assert.deepEqual(await boards.read('casino_wagered',1,false),stale);

  // The largest sums that fit into the original's 32 bits, and one more. It keeps the old table then.
  open(range(1,6).map(i => ({id:member(i),gold:0})));
  c.db.bets.push(...[[INTEGER,0],[INTEGER,INTEGER],[1,INTEGER],[INTEGER-1,0],[1,0],[2,3]].map(([amount,payout],i) =>
    ({id:'old-'+i,roundId:'old',playerId:member(i+1),amount,payout})));
  await rank(range(1,6));
  const kept = await boards.read('casino_profit',1,false);
  c.db.bets.push({id:'old-6',roundId:'old',playerId:ME,amount:1,payout:0});
  await assert.rejects(boards.refresh(),{code:'22003'});
  assert.deepEqual(await boards.read('casino_profit',1,false),kept);
  // Beyond that only the sums themselves say what is right.
  const large = [[1,0,EDGE,0,0],[1,0,1,0,EDGE-1n],[2,1,EDGE,1,0],[5,0,(1n<<53n)+1n,0,1n<<53n],[5,0,1n<<53n,0,(1n<<53n)+1n],
    [5,0,1n<<53n,0,1n<<53n],[3,3,EDGE,EDGE,0],[INTEGER*2+1,12,INTEGER+13,12,0]];
  for (const metric of [0,1]) for (const actor of range(1,large.length)) for (const around of [false,true]) {
    show(metric,actor,around,large,model(roster(metric,large),actor,false,around));
    coverage.exactBoards++;
  }
  return {inputs,outputs,marks,coverage};
}

function controls({change,replace,endings},marks) {
  replace('earlyGoal',marks.below,'OK\t'+marks.near);
  replace('goalAfterLoss',marks.lost,'OK\t129');
  replace('secondUnlock',marks.owned,'OK\t121');
  change('wrongGoal',marks.several,1,n => n-1);
  replace('missedGoal',marks.several,'OK\t126\t127\t128\t129');
  change('profitForLoss',marks.loss,3,0);
  change('wrongProfit',marks.loss,4,n => n+1);
  change('wrongPlace',marks.loss,2,n => n+1);
  change('openBetRanked',marks.open,1,n => n+1);
  change('sharedPlace',marks.shared,9,1);
  change('otherTieOrder',marks.shared,6,n => n-1);
  return endings();
}

if (import.meta.main) {
  await replay({corpus,controls,source_sha256,
    input_sha256:'2cd50cb5b1395348ba17951baad0cdf993214091ba1bdd72e317983688bd9855',
    output_sha256:'00779b44d810e1c41a65a20704e4d926a3c87bb84c41ca7028b4a7f28aff8705',
    observed:'Pinned casino routes, settlement, statistics, achievement checks and notices, and the refresh and reads '+
      'of both casino rankings.',
    supplied:'In-memory tables with 32-bit sums, Redis sets with reverse ASCII ties, the clock and the draws. Sums '+
      'beyond 32 bits use exact arithmetic.'});
}
