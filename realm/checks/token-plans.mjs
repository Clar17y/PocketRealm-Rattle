// Offline only. Freeze all service outcomes before the first HTTP request.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture as quests} from './quest-reference.mjs';
import {fixture as shop, local} from './token-reference.mjs';
import {fixture as forge} from './forge-reference.mjs';

const {values:{game}} = parseArgs({options:{game:{type:'string'}}});
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {catalogue, step, controls, check} = await shop(game);
const {apply, roll} = await forge(game);
const {step:quest, definitions} = await quests(game);
await controls();
// Lifetime limits belong to the two titles. Their local route is always 404.
for (const id of [16,17]) {
  const {cost} = catalogue[id];
  assert.deepEqual(await check(id, cost-1, 0, 1, 0), ['ERR','INSUFFICIENT_TOKENS']);
  assert.deepEqual(await check(id, cost, 0, 1, 0), ['ERR','LIFETIME_LIMIT_REACHED']);
}
const signals = definitions.map(d => definitions.findIndex(x => x.progressType === d.progressType));
const start = 1700000000000, day = 86400000;
const monday = Date.UTC(2023, 10, 27);
const plans = {};

function seed(name) {
  let word = 0x51554553;
  for (const byte of Buffer.from(name, 'ascii')) {
    word = (Math.imul(word ^ byte, 1664525) + 1013904223) >>> 0;
  }
  return word;
}

// Supply objective progress, never a balance. All rewards, including compacted
// ones, come through claimQuestReward or claimDailyBonus. Restart the service
// with OPEN for each history. No two histories run concurrently.
async function campaign(key, days, level, name = '') {
  const access = [level, 2, 0, 0, 1];
  const events = [];
  const plan = plans[key] = {name, level, events};
  let at = start, board, actions = 0, supplied = 0;
  async function send(verb, ...args) {
    const result = await quest(verb, ...args);
    assert.match(result.reply, /^OK\t/);
    board = result.board;
    if (verb === 'PROGRESS') supplied++;
    else if (verb !== 'REFRESH') actions++;
  }
  for (let i = 0; i <= days; i++) {
    at = start + i * day;
    if (i) await send('REFRESH', at, ...access);
    else await send('OPEN', seed(name), at, ...access);
    for (let slot = 0; slot < 4; slot++) {
      const row = board.rows[slot];
      if (row.completed) continue;
      const amount = row.target - row.progress;
      if (row.kind === 14) await send('PROGRESS', at, 6, amount, 0);
      await send('PROGRESS', at, signals[row.kind], amount, 0);
    }
    assert.ok(board.rows.every(r => r.completed));
    if (key === 'exact') {
      if (!i) await send('CLAIM', at, board.rows[3].id);
      continue;
    }
    for (const [slot, row] of board.rows.entries()) {
      if (!row.claimed && !(key === 'Rowan_219' && i === days && slot > 0)) {
        await send('CLAIM', at, row.id);
      }
    }
    if (i !== days || (key !== 'reset' && key !== 'Rowan_219')) await send('BONUS', at, level);
  }
  plan.supplied = supplied;
  let prior = at, counts = Array(8).fill(0), allocations = key === 'reset' ? {fire_bolt:1} : {};
  function service(verb, id) {
    return step([verb,id,board.tokens,start,prior,at,...counts], {allocations});
  }
  async function snapshot(result) {
    const [status,balance,spent,week,...stock] = result;
    assert.equal(status, 'OK', balance);
    prior = at;
    counts = stock;
    // Try each product on an independent copy, including rejected purchases.
    const offers = {};
    for (const id of local) {
      const [reply, value] = await service('BUY', id);
      offers[id] = reply === 'OK' ? null : value;
    }
    return {board,actions,prefixed:0,balance,spent,week,counts,offers};
  }
  plan.initial = await snapshot(await service('USE', 0));

  async function play(op, id, time = at, order) {
    at = time;
    await send('REFRESH', at, ...access);
    const before = await snapshot(await service('USE', 0));
    let result;
    if (op === 'buy') {
      result = await service('BUY', id);
      if (id === 1) allocations = {};
    } else if (order) {
      result = await service('USE', order.consumed);
    } else {
      id = board.rows[id].id;
      if (op === 'claim') await send('CLAIM', at, id);
      else {
        assert.equal(op, 'bonus');
        await send('BONUS', at, level);
      }
      result = await service('USE', 0);
    }
    const after = await snapshot(result);
    events.push({at,op,id,before,after,order});
    return after;
  }

  async function attempt(piece, status, mask, cost) {
    const input = {...piece, buff:counts[6] ? catalogue[3].buffValue * 100 : 0,
      protection:!!counts[7], reroll:status === 4};
    const order = await apply(input, {turns:cost});
    assert.deepEqual([order.status,order.consumed,order.cost], [status,mask,cost]);
    const refusal = await apply(input, {same:true});
    assert.equal(refusal.error, 'FORGE_INVALID_SACRIFICE');
    await play('forge', null, at, order);
    return {...order,skill:piece.skill,seed:order.next};
  }
  return {plan, play, attempt, at};
}

{
  const {plan,play} = await campaign('exact', 5, 26);
  assert.equal(plan.initial.balance, 25);
  assert.equal((await play('claim', 1)).balance, 35);
  assert.equal((await play('buy', 3)).balance, 0);
}
for (const name of ['Rowan_219','rowan_219']) {
  const first = name === 'Rowan_219';
  const {plan,play} = await campaign(name, +first, 1, name);
  if (first) {
    assert.equal(plan.initial.balance, 34);
    assert.equal(plan.initial.offers[3], 'INSUFFICIENT_TOKENS');
    await play('claim', 1);
  }
  await play('buy', 3);
  if (first) await play('claim', 2);
}
{
  const {play,at} = await campaign('reset', 11, 2);
  const cleared = await play('buy', 1);
  const paid = await play('bonus', 0, at+1);
  assert.equal(paid.balance, cleared.balance + 6);
  const luck = await play('buy', 3, at+day);
  assert.deepEqual(luck.board.rows[3], paid.board.rows[3]);
  const sunday = await play('buy', 4, monday-1);
  assert.equal(sunday.offers[1], 'WEEKLY_LIMIT_REACHED');
  const renewed = await play('buy', 1, monday);
  assert.deepEqual(renewed.counts, [2,1,1,0,1,0,3,1]);
}
{
  const {play,attempt} = await campaign('pair', 5, 100);
  await play('buy', 3);
  await play('buy', 4);
  let piece = {kind:1, rarity:2, skill:1, seed:1};
  piece = await attempt(piece, 4, 0, 75);
  piece = await attempt(piece, 1, 1, 250);
  const held = await attempt(piece, 2, 3, 500);
  assert.equal(held.code, piece.code);
  await attempt(held, 3, 1, 500);
  await play('buy', 3);
  const second = await play('buy', 4);
  for (const id of [3,4]) assert.equal(second.offers[id], 'WEEKLY_LIMIT_REACHED');
}
{
  const {play,attempt} = await campaign('stock', 1, 100);
  await play('buy', 4);
  await attempt({kind:20, rarity:4, skill:1, seed:1800}, 2, 2, 1000);
}
for (const key of ['free','guard']) {
  const {play,attempt,plan} = await campaign(key, 1, 100);
  plan.pack = await roll(191, 10, 0, false, 1);
  const input = {...plan.pack, skill:10, seed:0};
  plan.plain = await apply(input, {turns:0});
  if (key === 'free') await play('buy', 3);
  await play('buy', 4);
  const free = await attempt(input, 1, +(key === 'free'), 0);
  if (key === 'free') assert.equal(free.chance, 1);
  else assert.equal(free.reported, 2);
}
console.log(JSON.stringify({revision,start,plans}));
