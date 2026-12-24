// Offline, Node 24. No native catalogue or save reader. The caller supplies
// local bank limits, file formats, HTTP errors and fixed action timestamps.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture as badges} from './badge-reference.mjs';
import {fixture as quests} from './quest-reference.mjs';
import {fixture as tokens} from './token-reference.mjs';

const {values:{game}} = parseArgs({options:{game:{type:'string'}}});
assert.ok(game, 'supply --game PATH');
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const start = 1700000000000;
const api = await badges(game);
const prestige = await api.controls();
const shop = await tokens(game);

// Supply completed objectives, never a token balance. Stop on the first
// payment covering one Luck scroll and both titles with <35 tokens left.
async function earnings() {
  const {step, signals} = await quests(game);
  let board, actions = 0, supplied = 0;
  async function send(verb, ...args) {
    const result = await step(verb,...args);
    assert.match(result.reply, /^OK\t/);
    board = result.board;
    if (verb === 'PROGRESS') supplied++;
    else if (verb !== 'REFRESH') actions++;
  }
  const access = [1,2,0,0,0];
  await send('OPEN',0x51554553,start,...access);
  for (let day = 0; day < 100 && board.tokens < 1535; day++) {
    const at = start + day * 86400000;
    if (day) await send('REFRESH',at,...access);
    for (let i = 0; i < 4 && board.tokens < 1535; i++) {
      const row = board.rows[i];
      if (row.claimed) continue;
      const n = row.target - row.progress;
      if (!row.completed) {
        if (row.kind === 14) await send('PROGRESS',at,6,n,0);
        await send('PROGRESS',at,signals[row.kind],n,0);
      }
      await send('CLAIM',at,row.id);
    }
    if (board.tokens < 1535) await send('BONUS',at,1);
  }
  assert.ok(board.tokens >= 1535 && board.tokens < 1570);
  const at = board.updated;
  const [status,balance,spent,week,...counts] =
    await shop.step(['BUY',3,board.tokens,start,at,at,...Array(8).fill(0)]);
  assert.equal(status,'OK');
  assert.equal(spent,35);
  return {actions,supplied,prefixed:0,board,balance,spent,week,counts};
}

const ledger = await earnings();
const views = {};
const catalogue = api.catalogue.map((d,i) => ({
  title:d.title, description:d.description, flavor:d.flavorText, honor:d.titleReward,
  category:d.category, secret:!!d.secret, metric:api.metrics[i], rank:d.tier ?? d.threshold,
  reward:api.reward(d),
}));
// Each value is a post-event total. Checks are explicit subscriptions, so
// an old qualifying total or a turn increment does not itself issue awards.
function profile(initial = {}) {
  const values = {1:2,7:1,8:1,...initial};
  const status = Array(155).fill(0);
  let balance = ledger.balance;
  return async function snapshot(key, changes = {}, checks = [], product) {
    Object.assign(values, changes);
    const fresh = [];
    for (const k of checks) {
      for (const id of await api.check(k,values[k],false)) {
        if (!status[id]) fresh.push(id);
      }
    }
    if (product) {
      const {id} = prestige.find(p => p.product === product);
      const [reply,left] = await shop.check(product,balance,0,status[id],0);
      assert.equal(reply,'OK');
      balance = left;
      fresh.push(id);
    }
    for (const id of fresh) {
      assert.equal(status[id],0);
      status[id] = 1;
    }
    if (key === 'claimed') {
      assert.equal(status[13],1);
      status[13] = 2;
    }
    const [ok,unclaimed,count,...fields] = await api.chains(status.join(''));
    assert.deepEqual([ok,count,fields.length],['OK',59,236]);
    const cards = [];
    for (let i = 0; i < fields.length; i += 4) {
      const id = fields[i], metric = api.metrics[id];
      const {title,progress} = await api.progress(id,values[metric] ?? 0,status[id]);
      cards.push({id,title,progress,goal:api.catalogue[id].threshold});
    }
    const claimable = cards.filter(({id}) => status[id] === 1 &&
      (catalogue[id].reward[0] || catalogue[id].reward[1])).map(({id}) => id);
    views[key] = {fresh,unclaimed,claimable,cards,values:{...values},owned:status.flatMap((s,i) => s ? [i] : [])};
    if (product) views[key].balance = balance;
  };
}

const birth = profile();
await birth('empty');
await birth('mined',{9:6,12:180},[9,8]);
await birth('threshold',{9:10,12:300},[9,8]);
await birth('later',{9:12,12:360},[9,8]);
await birth('bars',{12:375},[8]);
const brew = profile({1:11,2:1,7:2,8:100});
await brew('stocked');
await brew('potion',{3:1,12:5},[3,8]);
const fight = profile({0:4999,10:2,36:4999});
await fight('hunter');
await fight('victory',{0:5000,11:0,12:50,36:5000},[0,10,11,12,36]);
const trip = profile({7:2,8:4});
await trip('forest');
await trip('discovered',{1:4,2:1,12:100},[1,2,12]);
await trip('claimed');
const titles = profile();
await titles('master',{},[],16);
assert.deepEqual(await shop.check(16,views.master.balance,0,1,0),['ERR','LIFETIME_LIMIT_REACHED']);
await titles('hoarder',{},[],17);
assert.deepEqual(await shop.check(17,views.hoarder.balance,0,1,0),['ERR','INSUFFICIENT_TOKENS']);
assert.deepEqual(await shop.check(1,views.hoarder.balance,0,0,0),['ERR','INSUFFICIENT_TOKENS']);

for (const [id,status,result] of [[155,0,155],[153,0,'NOT_UNLOCKED'],[156,0,'NO_TITLE_REWARD'],
  [13,1,'NO_TITLE_REWARD'],[30,1,30],[153,1,153],[154,1,154]]) {
  assert.deepEqual(await api.permission('TITLE',id,status),[typeof result === 'number' ? 'OK' : 'ERR',result]);
}
for (const [id,status,result] of [[13,0,'NOT_UNLOCKED'],[13,2,'ALREADY_CLAIMED'],[155,0,'NOT_FOUND']]) {
  assert.deepEqual(await api.permission('CLAIM',id,status),['ERR',result]);
}
// The original accepts all four. Only the turn payment can commit locally.
for (const id of [13,19,30,54]) {
  assert.deepEqual(await api.permission('CLAIM',id,1),['OK',...catalogue[id].reward]);
}
console.log(JSON.stringify({revision,start,catalogue,views,ledger}));
