// Offline service observations only. Python supplies the local save layout,
// fixed clocks, encounter tapes and transport rules.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './reward-reference.mjs';

const {values:{game}} = parseArgs({options:{game:{type:'string'}}});
assert.ok(game, 'supply --game PATH');
const f = await fixture(game);
const api = f.claims;
const rewards = api.catalogue.map(api.reward);
const views = {};
const starter = [5,0,0,0,0,0];

function profile(stats, balance, bonus = 0) {
  const status = Array(rewards.length).fill(0);
  let earned = 0;
  return async function observe(key, {checks = {}, level = 0, claim, spend, fresh = []} = {}) {
    const unlocked = [];
    for (const [metric,total] of Object.entries(checks)) {
      for (const id of await api.check(+metric,total,false)) {
        if (status[id]) continue;
        status[id] = 1;
        unlocked.push(id);
      }
    }
    assert.deepEqual(unlocked.sort((a,b) => a-b), fresh);
    balance += level;
    if (claim !== undefined) {
      assert.equal(status[claim],1);
      const result = await api.permission('CLAIM',claim,status[claim]);
      assert.deepEqual(result,['OK',...rewards[claim]]);
      const [,points,turns,item] = result;
      assert.ok(!item && (points || turns));
      status[claim] = 2;
      earned += points;
      balance += points;
      assert.deepEqual(await api.permission('CLAIM',claim,2),['ERR','ALREADY_CLAIMED']);
    }
    if (spend) {
      const [attr,qty] = spend;
      const result = await f.allocate(stats,balance,attr,qty,earned);
      assert.equal(result[0],'OK');
      stats = result.slice(1,7);
      balance = result[7];
    }
    assert.deepEqual(await f.allocate(stats,balance,0,balance+1,earned),
      ['ERR','INSUFFICIENT_ATTRIBUTE_POINTS']);
    const [ok,unclaimed,count,...chains] = await api.chains(status.join(''));
    assert.deepEqual([ok,count,chains.length],['OK',59,236]);
    const owned = status.flatMap((s,i) => s ? [i] : []);
    const payable = owned.filter(i => status[i] === 1 && (rewards[i][0] || rewards[i][1]));
    const buttons = payable.filter(i => chains.some((id,j) => j%4 === 0 && i === id));
    views[key] = {stats,balance,earned,owned,fresh,claim,spend,unclaimed,payable,buttons,
      maxHp:f.maximum(stats[0],bonus)};
  };
}

// Old PR4. An ordinary mouse triggers both the kill and family checks.
// Pay the higher tier first so the record order differs from catalogue order.
const hunt = profile(starter,99);
await hunt('tracking');
assert.ok(!(await api.check(0,4999,false)).includes(3));
await hunt('victory',{checks:{0:5000,10:2,11:0,12:50,36:5000},fresh:[0,1,2,3,52,53,54]});
await hunt('rested');
await hunt('two',{claim:3});
await hunt('three',{claim:2});
await hunt('vitality',{spend:[0,102]});
await hunt('later',{checks:{0:5001,10:2,11:0,12:100,36:5001}});
const high = views.vitality.stats;
const [,cap,departure] = f.life(high[0],0,125,1000,false);
assert.deepEqual([high[0],cap],[107,635]);
// Changing only Vitality leaves the mouse attack rolls and damage intact.
assert.deepEqual(f.combat(high,departure,1,0).slice(4),f.combat(starter,125,1,0).slice(4));

// One real character level on top of a supplied level 99, with the
// Wayfinder Buckler still equipped. No skill or turn milestone fires.
const named = profile(Array(6).fill(0),103,4);
await named('optin');
await named('level',{checks:{7:100,8:1,9:6},level:1,fresh:[31,32,33]});
await named('veteran',{claim:32});
await named('legend',{claim:33});
await named('strength',{spend:[1,108]});

// A supplied PR24 turn counter followed by a quiet 100-turn expedition.
const trip = profile(starter,1);
await trip('forest',{checks:{12:999900},fresh:[44,45]});
await trip('exits',{checks:{1:4,2:1,12:1000000},fresh:[13,16,46]});
await trip('refund',{claim:13});
await trip('mixed',{claim:46});

for (const [id,code] of [[3,'NOT_UNLOCKED'],[32,'NOT_UNLOCKED'],[155,'NOT_FOUND']]) {
  assert.deepEqual(await api.permission('CLAIM',id,0),['ERR',code]);
}
// These two successful original service calls are local delivery exclusions.
assert.deepEqual(await api.permission('CLAIM',0,1),['OK',0,0,0]);
assert.deepEqual(await api.permission('CLAIM',54,1),['OK',0,0,144]);
console.log(JSON.stringify({revision,rewards,views,departure}));
