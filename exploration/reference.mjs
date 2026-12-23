import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { grid, generator, bits, fromBits } from '../measure/grid.mjs';
import { engine, getScaledZoneExitChance, constants } from './game.mjs';

const make = name => grid('ordered/exploration/'+name);
const tours = make('tours'), travel = make('travel'), curves = make('curve');
const estimates = make('rates'), validations = make('validate');
const types = ['ambush','encounter_site','resource_node','hidden_cache','zone_exit','event_discovery'];
const next = generator(20261223);
const unit = () => ((next() >>> 5)*67108864 + (next() >>> 6)) / 2**53;
const top = fromBits(bits(1)-1n);
const before = x => fromBits(bits(x)-1n);
const after = x => fromBits(bits(x)+1n);
const random = n => Array.from({length:n},unit);
const summary = {turns:0,draws:0,checksum:0,sameTurn:0,exitFirst:0,eventFirst:0,
  outcomes:Array(6).fill(0),travelTurns:0,travelAmbushes:0,first:[],legacy:0,overOne:0};
let sessions = 0, projections = 0, road = 0;
const c = constants.EXPLORATION_CONSTANTS;
const rates = (spawn,site,res,cache) => ({spawnRateMultiplier:spawn, encounterSiteRateMultiplier:site,
  resourceNodeRateMultiplier:res, hiddenCacheChanceOverride:cache});

function drawFrom(tape,fn) {
  const original = Math.random;
  let used = 0;
  try {
    Math.random = () => {
      if (used >= tape.length) throw Error('Tape exhausted');
      return tape[used++];
    };
    const out = fn();
    return {out,used};
  } finally {
    Math.random = original;
  }
}

function curve(n,p) {
  const kind = n === 0 || p <= 0 ? 0 : p >= 1 ? 1 : 2;
  const power = kind === 2 ? Math.pow(1-p,n) : 0;
  const result = engine.cumulativeProbability(p,n);
  assert.equal(result,kind === 2 ? 1-power : kind);
  curves.write([n,bits(p),bits(power)], [kind,bits(1-p),bits(n),bits(result)]);
  return result;
}

function describe(n,options,base,percent) {
  const {spawnRateMultiplier:s,encounterSiteRateMultiplier:t,resourceNodeRateMultiplier:r,
    hiddenCacheChanceOverride:h} = options;
  const exit = getScaledZoneExitChance(base,percent);
  const values = [c.AMBUSH_CHANCE_PER_TURN*s,c.ENCOUNTER_SITE_CHANCE_PER_TURN*s*t,
    c.RESOURCE_NODE_CHANCE*r,h ?? c.HIDDEN_CACHE_CHANCE,exit];
  const estimate = engine.estimateExploration(n,exit,options,0.7);
  const chances = values.map(p => curve(n,p));
  assert.deepEqual(chances,[estimate.ambushChance,estimate.encounterSiteChance,
    estimate.resourceNodeChance,estimate.hiddenCacheChance,estimate.zoneExitChance]);
  assert.equal(estimate.turns,n);
  if (t === 1 && r === 1) {
    assert.deepEqual(estimate,engine.estimateExploration(n,exit,s,h));
    summary.legacy++;
  }
  const input = [n,bits(s),bits(t),bits(r),Number(h != null),bits(h ?? 0),bits(base),bits(percent)];
  const out = [...values,estimate.expectedAmbushes,estimate.expectedEncounterSites].map(bits);
  projections = estimates.write(input,[...out,Number(exit>0)]);
  summary.overOne += Number(exit > 1);
  return {input,exit,estimate};
}

function simulate(n,options,base,percent,tape,route) {
  assert.equal(tape.length,6*n);
  const {input,exit,estimate} = describe(n,options,base,percent);
  const {out,used} = drawFrom(tape,() => engine.simulateExploration(n,exit || null,options,0.7));
  if (route) {
    assert.equal(route.zoneExitInput ?? 0,exit);
    assert.equal(route.actualZoneExitChance,estimate.zoneExitChance);
    assert.equal(route.drawsConsumed,used);
    assert.deepEqual(route.outcomes,out);
  }
  const masks = Array(n).fill(0);
  let previous = -1, x = 0, e = 0;
  for (const {type,turnOccurred:turn} of out) {
    const k = types.indexOf(type);
    assert.ok(turn>=1 && turn<=n && k>=0 && (turn-1)*6+k > previous);
    previous = (turn-1)*6+k;
    masks[turn-1] |= 1<<k;
    summary.outcomes[k]++;
    if (k === 4) { assert.ok(!x); x = turn; }
    if (k === 5) { assert.ok(!e); e = turn; }
  }
  if (x && e) {
    if (x === e) summary.sameTurn++;
    else if (x < e) summary.exitFirst++;
    else summary.eventFirst++;
  }
  assert.equal(used,4*n + (exit>0 ? x || n : 0) + (e || n));
  const result = [used,Number(exit>0 && !x),Number(!e),...masks];
  summary.turns += n;
  summary.draws += used;
  summary.checksum += result.reduce((a,b)=>a+b,0);
  sessions = tours.write([...input,...tape.map(bits)],result);
  if (sessions <= 10) summary.first.push({id:sessions,used,types:out.slice(0,8)});
}

const routeData = JSON.parse(readFileSync('ordered/exploration/routes.json','utf8'));
for (const row of routeData.cases) {
  const {turns,progressPercent,undiscoveredNeighbors,zoneExitChance} = row.inputs;
  const tape = Array(routeData.tapeLength).fill(0.5);
  tape.splice(0,6,...routeData.turn1Tape);
  const preview = describe(turns,rates(row.estimate.rateOptions,1,1,row.estimate.hiddenCacheOverride),
    row.estimate.zoneExitInput,0);
  assert.equal(preview.estimate.zoneExitChance,row.estimate.zoneExitChance);
  simulate(turns,row.start.rateOptions,undiscoveredNeighbors ? zoneExitChance : 0,progressPercent,tape,row.start);
}

const ordinary = rates(1,1,1,null);
simulate(3,ordinary,0.01,50,Array(18).fill(0));
for (const order of ['exit','event']) {
  const tape = Array(18).fill(0.5);
  tape[order === 'exit' ? 4 : 5] = 0;
  tape[10] = 0;
  tape[11] = 0;
  simulate(3,ordinary,0.01,50,tape);
}
simulate(2500,ordinary,0.001,50,Array(15000).fill(top));
const thresholds = [0.005,0.0015,0.0005,0.0002,0.001,0.0001];
for (let encoded=0;encoded<729;encoded++) {
  const tape = thresholds.map((x,i)=>[before(x),x,after(x)][Math.floor(encoded/3**i)%3]);
  simulate(1,ordinary,0.001,0,tape);
}
while (sessions<4096) {
  const n = sessions===739 ? 0 : sessions%200===0 ? 2500 : next()%101;
  const options = rates([0,1,0.75,2,250][next()%5],[1,1/3,2][next()%3],
    [1,3,0][next()%3],[null,0,0.0002*1.1,0.2][next()%4]);
  const tape = random(6*n);
  if (n && sessions%7===0) tape[5] = 0;
  simulate(n,options,[0,0.001,0.05,0.1][next()%4],next()%111,tape);
}
for (const n of [0,1,99,100,2500]) for (const base of [-1,0,Number.MIN_VALUE,0.001,0.1,1,20])
for (const percent of [-100,0,before(50),50,after(50),75,before(100),100,after(100),200])
for (const cache of [null,-1,0,Number.MIN_VALUE,0.5,1,20]) {
  describe(n,rates(1,1,1,cache),base,percent);
}
while (projections<40000) {
  describe(next()%2501,rates(unit()*4,unit()*3,unit()*5,unit()*0.1),unit()/50,unit()*100);
}
for (const n of [0,1,2,3,10,100,2500]) for (const p of [-1,0,Number.MIN_VALUE,1e-17,1e-13,
  0.0001,0.005,0.04,0.5,before(1),1,after(1),20,400]) curve(n,p);
assert.equal(engine.cumulativeProbability(1,-1),0);

function trip(tape) {
  const {out,used} = drawFrom(tape,() => engine.simulateTravelAmbushes(tape.length));
  assert.equal(used,tape.length);
  const masks = Array(used).fill(0);
  for (const row of out) masks[row.turnOccurred-1] = 1;
  assert.deepEqual(out,masks.flatMap((v,i)=>v ? [{turnOccurred:i+1}] : []));
  summary.travelTurns += used;
  summary.travelAmbushes += out.length;
  road = travel.write([used,...tape.map(bits)],[used,...masks]);
}
trip([]);
trip([0,before(0.04),0.04,after(0.04),top]);
trip(random(2500));
while (road<1024) trip(random(next()%200));
for (const turns of [NaN,Infinity,-Infinity,1e20,99.5,100.1,2500.1,-0.1,
  ...Array.from({length:2504},(_,i)=>i-1)]) {
  const result = engine.validateExplorationTurns(turns);
  const expected = ['Turn amount must be an integer','Minimum exploration is 100 turns','Maximum exploration is 2500 turns'];
  const reason = result.valid ? 0 : expected.indexOf(result.error)+1;
  assert.equal(result.valid,reason === 0);
  const integer = Number.isInteger(turns);
  const encoded = !integer || turns < 0 ? 0 : turns > 0xffffffff ? 2501 : turns;
  validations.write([encoded,Number(integer)],[reason]);
}
console.log(JSON.stringify({tours:tours.close(),travel:travel.close(),rates:estimates.close(),
  curve:curves.close(),validate:validations.close(),...summary},null,2));
