// Node 24. Compare the pinned shop and complete fights with the two native probes.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {reference} from './tactics-reference.mjs';

const probe = process.argv[2];
if (!probe || process.argv.length !== 3) throw Error('Usage: node realm/checks/shop_replay.mjs PROBE|--reference-only');
const compared = probe !== '--reference-only';
// The fights run in the probe of the combat rules. Its path differs only in the name of the area.
const fighter = probe.replace(/shop(?!.*shop)/,'tactics');
if (compared) assert.notEqual(fighter,probe,'the path of the probe must name its area');

// The equipment fixture assigns stable seed IDs before the other fixtures
// import the cached item and recipe modules.
const {kit,hunt14,ambush,boosted,beset} = await reference();
const ts = await import('./shop-reference.mjs');
const {gather} = await import('./harvest-reference.mjs');

const now = 1700000000000, monday = ts.week(now) + 7 * 86400000;
const ids = [0,2,5,6,7,8,9,10,11,12,13,14];
const levels = Array(9).fill(100);
const coverage = {}, rows = [], fights = [];
const hash = s => createHash('sha256').update(s).digest('hex');
function add(op, input, answer) {
  coverage[op] = (coverage[op] ?? 0) + 1;
  const result = typeof answer === 'string' ? ['ERR',answer] : ['OK',...answer];
  rows.push([[op,...input].join('\t'),result.join('\t')]);
}

// Check exact and short balances, every use through exhaustion, re-purchase,
// competing refusals and both sides of the change of week.
for (const id of ids) {
  const {cost,weeklyLimit,buffUses} = ts.items[id];
  for (const earned of [cost-1,cost,1000]) {
    ts.start(earned);
    ts.place(0,11,0,3);
    if (id === 14) ts.education(0n,levels);
    const target = id === 11 ? ts.target.zone(1) : id === 13 ? ts.target.mob(0) : {};
    let before = now;
    async function purchase(at) {
      const input = [id,earned,now,before,at,...ts.stock(ids,before).flat()];
      const r = await ts.buy(id,at,target,...id === 14 ? [0] : []);
      if (typeof r === 'string') {
        add('BUY',input,r);
        return;
      }
      const [total,week,left] = ts.stock(ids,at);
      const prior = ids.reduce((sum,k,i) => sum+(total[i]-week[i])*ts.items[k].cost,0);
      add('BUY',input,[r.newBalance,earned-r.newBalance,ts.week(at),prior,...total,...week,...left]);
      before = at;
    }
    await purchase(now);
    if (earned >= cost) await purchase(now);
    if (earned !== 1000) continue;
    for (let n=1; n<=weeklyLimit; n++) {
      if (buffUses) {
        for (let j=buffUses;j>=0;j--) add('CHARGE',[j],await ts.use(id,now));
      }
      if (buffUses || n > 1) await purchase(monday-1);
    }
    await purchase(monday);
  }
}
ts.start(1000);
for (const [i,id] of [4,8,3,5,9,6,7,10].entries()) {
  await ts.buy(id,now+i);
  const order = await ts.active(now+i);
  assert.equal(order.at(-1),id);
  add('ORDER',[order.reduce((mask,n) => mask | (1<<n),0),...order],[1]);
}

for (const stats of [[0,0,0,0,0,0],[5,4,3,2,1,0],[0,0,0,0,0,155]]) {
  ts.start(40);
  Object.assign(ts.player(),{attributePoints:5,attributes:Object.fromEntries(stats.map((n,i) => [i,n]))});
  await ts.buy(0,now);
  add('RESET',[5,...stats],[ts.player().attributePoints,...Object.values(ts.player().attributes)]);
}
for (const n of [-1,0,1,9,10,11,2147483647]) {
  ts.start(35);
  const counts = [n,-1,0,1,2,8,9,10,11,12,n];
  ts.defeats(0,counts);
  await ts.buy(13,now,ts.target.mob(0));
  add('TOME',counts.map(x => Math.max(0,x)),ts.defeated());
}
for (const known of [0n,1n,0xaaaaaaaaan,0xfffffffffn]) {
  for (const ranks of [Array(9).fill(1),[2,3,5,8,13,21,34,55,89],levels]) {
    for (const word of [0,1,0x40000000,0x7fffffff,0x80000000,0xffffffff]) {
      ts.start(30);
      ts.education(known,ranks);
      const r = await ts.buy(14,now,{},word);
      add('RECIPE',[word,known,...ranks],typeof r === 'string' ? r : [155+ts.newest()]);
    }
  }
}
for (const from of [[1,0,0,3],[6,2,0,2047],[7,6,0,2047],[0,11,7,2047]]) {
  for (const id of [11,12]) for (const to of id === 11 ? [0,1,2,6,7,10,11] : [from[2]]) {
    for (const [recover,full] of [[0,0],[0,1],[1,0],[1,1]]) {
      ts.start(50);
      ts.place(...from);
      ts.condition(recover,full);
      const r = await ts.buy(id,now,id === 11 ? ts.target.zone(to) : {});
      const p = ts.position();
      if (to >= 11 || !ts.road(to,from[0]) || to === from[0]) p[1] = 11;
      add('MOVE',[to,recover,full,...from],typeof r === 'string' ? r : p);
      if (typeof r !== 'string' && p[1] !== 11) {
        ts.condition(0,0,500);
        add('WALK',[p[1],500,...p],await ts.walk(p[1],now));
      }
    }
  }
}

for (const age of [-1,0,1,43199999,43200000,43200001,86400000]) {
  ts.start(35);
  ts.train('melee',9999,now-age);
  const r = await ts.buy(2,now);
  add('WINDOW',[now-age,now],typeof r === 'string' ? r : [Number(r.effect.type === 'efficiency_reset')]);
}

for (const [category,skill] of ['melee','mining','refining','weaponsmithing'].entries()) {
  for (const age of [0,43199999,43200000]) for (const window of [0,6999,7000,9999,10000]) {
    for (const raw of [1,10,89,1000]) {
      ts.start(100);
      ts.train(skill,window,now-age);
      await ts.buy(5,now);
      const {paid,character,points,row} = await ts.grant(skill,raw,now);
      add('GRANT',[category,now,0,window,now-age,100,0,0,raw],
        [paid,character,ts.stock([5],now)[2][0],row.xp,row.dailyXpGained,points,
          ts.player().characterXp,ts.player().attributePoints,+row.lastXpResetAt]);
    }
  }
}

// Under the scroll alone the original gives exactly a tenth more, rounded down.
// The probe does the same for each of these grants and finds it again.
const most = 10000000;
for (let xp = 0; xp <= most; xp++) {
  if (ts.raised(xp,0,ts.items[5].buffValue) !== xp + Math.floor(xp/10)) throw Error('not a tenth more: '+xp);
}
add('SWEEP',[most],[most+1]);

const bits = n => new BigUint64Array(Float64Array.of(n).buffer)[0];
for (const offer of [1,30,90,300]) for (const level of [1,2,10,100]) {
  for (const champion of [0,1]) for (const event of [1,1.5]) {
    const seed = 123456;
    const args = [0,1,40,0,now,now,offer,level,champion,seed,0,bits(event),15];
    const expected = await gather(0,40,0,now,now,1,offer,level,champion,seed,0,event,0,0,ts.items[6].buffValue);
    add('NODE',args,expected);
    add('EDGE',args,expected);
  }
}
for (const own of [0,1,16,100]) add('LUCK',[],[(await ts.luck(own,7))-own]);
for (const defence of [0,1,9,10,19,20,99,100,253,1000000]) {
  const stats = {damageMin:1,damageMax:2,defence};
  ts.buffs(stats,false,true);
  add('SKIN',[defence],[stats.defence]);
}

function compare(probe,cases) {
  const input = cases.map(r => r[0]).join('\n')+'\n';
  const expected = cases.map(r => r[1]).join('\n')+'\n';
  const verify = text => {
    if (text === expected) return;
    const lines = text.split('\n');
    const i = cases.findIndex(([,answer],i) => lines[i] !== answer);
    throw Error('mismatch at row '+i+' '+cases[i]?.[0]+' wanted '+cases[i]?.[1]+' got '+lines[i]);
  };
  if (compared) {
    const out = execFileSync(probe,[],{input,encoding:'utf8',timeout:120000,maxBuffer:16*1024**2});
    verify(out);
    assert.throws(() => verify('changed'+out.slice(2)),/mismatch/);
  }
  return {cases:cases.length,inputs:hash(input),answers:hash(expected)};
}
const rules = compare(probe,rows);
let changed = 0, draws = 0;
// The P14 probe takes unmodified drops, not the encoded rolls of a craft.
const gear = await kit([33,14,28,34,8,16,17,18,5,26]);
for (const mode of [hunt14,ambush,boosted,beset]) {
  for (const mob of [0,3,14,78,82,101]) {
    const base = {gear,profile:[40,5,5,5,5,5],levels:[30,30,30],mob,prefix:0,seed:90+mob,
      rotation:[[0,0,0,0,50,'-']],
      explored:mode === beset,...([boosted,beset].includes(mode) && {guild:{combatDamage:0.1,defenseBoost:0.15}})};
    const plain = await mode(base);
    for (const iron of [false,true]) {
      const r = await mode({...base,modify:stats => ts.buffs(stats,true,iron)});
      if (!iron) assert.deepEqual(r.words,plain.words);
      else if (r.words.join() !== plain.words.join()) changed++;
      fights.push([(iron ? 'IRON\t' : '')+r.request,r.reply ?? ['OK14',...r.words].join('\t')]);
      draws += r.used;
    }
  }
}
assert.ok(changed > 0);
const combat = compare(fighter,fights);
console.log(JSON.stringify({revision,compared,negativeControls:compared ? ['rules','combat'] : [],source_sha256:ts.source_sha256,coverage,raised:most+1,rules,combat,changed,draws},null,2));
