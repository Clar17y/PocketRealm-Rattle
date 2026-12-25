// Node 24. Produce the complete quest transcript before observing the local game.
// The original service controls assignments, progress, rewards and service errors.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './quest-reference.mjs';

const {values} = parseArgs({options:{game:{type:'string'}}});
const start = 1700000000000; // Tuesday
const midnight = Date.UTC(2023,10,15), monday = Date.UTC(2023,10,20);
const plans = {};

function seed(name) {
  let word = 0x51554553;
  for (const byte of Buffer.from(name, 'ascii')) {
    word = (Math.imul(word ^ byte, 1664525) + 1013904223) >>> 0;
  }
  return word;
}

async function campaign(key, name = '', level = 1, zones = 2) {
  const {step} = await fixture(values.game);
  const events = [];
  plans[key] = {name, level, events};
  let board = null, prefixed = 0, actions = 0;
  const access = () => [level,zones,prefixed,0,1];

  async function send(verb, args, denial) {
    const result = await step(verb, ...args);
    if (denial) {
      assert.equal(result.reply, 'ERR\t' + denial);
      assert.deepEqual(result.board, board);
      return;
    }
    assert.ok(result.reply.startsWith('OK\t'), result.reply);
    board = result.board;
    assert.ok(board.rows.every(r => r.kind < 7 || r.kind >= 9));
  }

  // Group rejected proposals with the next successful action at the same
  // instant. REFRESH here projects the GET and is never itself an HTTP write.
  async function play(op, id, signals = [], at = start, refused = []) {
    const previous = board;
    if (board) await send('REFRESH', [at,...access()]);
    // A standalone read must never advance the fixture's draw schedule.
    if (op === 'read') assert.equal(board.day, previous.day);
    const before = board;
    const args = (verb, target) => {
      if (verb === 'reroll') return [at,...access(),target];
      if (verb === 'claim') return [at,target];
      if (verb === 'bonus') return [at,level];
      assert.equal(verb, 'open');
      return [seed(name),at,...access()];
    };
    for (const [verb,target,code] of refused) {
      // Board presence, identity, stale bonus forms and gameplay failures
      // are local checks. Compare every applicable denial to the service.
      if (before && (verb === 'claim' || verb === 'reroll' ||
          (verb === 'bonus' && target === before.rows[0].id))) {
        await send(verb.toUpperCase(), args(verb,target), code);
      }
    }
    if (['open','reroll','claim','bonus'].includes(op)) {
      if (op === 'bonus') assert.equal(id, before.rows[0].id);
      await send(op.toUpperCase(), args(op,id));
      actions++;
    } else if (board) {
      for (const [signal,amount,prefix = 0] of signals) {
        await send('PROGRESS', [at,signal,amount,prefix]);
        if (signal === 1) prefixed = 1;
      }
    }
    const award = (board?.tokens ?? 0) - (before?.tokens ?? 0);
    const expected = op === 'claim' ? before.rows.find(r => r.id === id).reward :
      op === 'bonus' ? 5 + Math.floor(level/2) : 0;
    assert.equal(award, expected);
    events.push({op,id,at,before,board,prefixed,actions,award,refused,signals});
    return board;
  }
  return play;
}

const inactive = 'QUEST_NOT_ACTIVE', unpaid = 'QUEST_NOT_CLAIMABLE';
const early = 'INCOMPLETE_DAILIES', spent = 'NO_REROLLS';
const missing = ['claim','reroll','bonus'].map(op => [op,1,'QUEST_NOT_STARTED']);
const expired = id => [['claim',id,unpaid],['reroll',id,inactive],['bonus',id,inactive]];

// Identical starter resources, distinct names and streams. Only the second
// miner opens before gathering. Both travel twice to earn a real claim.
for (const name of ['Rowan_0378370','rowan_0378370']) {
  const play = await campaign(name, name);
  const first = name === 'Rowan_0378370';
  if (first) await play('gather', null, [[5,6]], start, missing);
  const opened = await play('open', null, [], start, missing);
  assert.deepEqual(opened.rows.map(r => r.kind), first ? [4,6,0,12] : [4,5,3,12]);
  if (!first) {
    const gathered = await play('gather', null, [[5,6]], start, [['short',null,'INVALID_TURNS']]);
    assert.deepEqual(gathered.rows.map(r => r.progress), [0,6,0,6]);
  }
  await play('travel', 0, [[4,1]], start, [
    ['open',null,'QUEST_ALREADY_OPEN'],['claim',1,unpaid],['bonus',1,early],
    ['travel',1,'ALREADY_IN_ZONE'],
  ]);
  if (first) {
    const made = await play('craft', 3, [[6,3]], start, [
      ['craft',0,'INVALID_QUANTITY'],['craft',4,'INSUFFICIENT_ITEMS'],
    ]);
    assert.deepEqual(made.rows.map(r => r.progress), [1,3,0,0]);
  }
  await play('travel', 1, [[4,1]]);
  const paid = await play('claim', 1, [], start, [['reroll',1,inactive]]);
  if (first) {
    await play('reroll', 3, [], start, [['claim',1,unpaid],['reroll',1,inactive]]);
    await play('read', null, [], start, [...expired(3),['reroll',4,spent]]);
  } else {
    // Settle the daily reset by playing. A rejected journey at the same
    // revision must leave the old day and all of its bytes in place.
    const fresh = await play('travel', 0, [[4,1]], midnight, [
      ...expired(1),['reroll',3,inactive],['travel',1,'ALREADY_IN_ZONE'],
    ]);
    assert.equal(fresh.rows.find(r => r.kind === 4).progress, 1);
    assert.deepEqual(fresh.rows[3], paid.rows[3]);
    assert.equal(fresh.past, paid.tokens);
    await play('reroll', 4, [], midnight+1);
    await play('read', null, [], midnight+1, [['reroll',fresh.rows[0].id,spent]]);
  }
}

const upgrade = await campaign('upgrade');
await upgrade('open', null, [], start, missing);
await upgrade('reroll', 1);
await upgrade('read', null, [], start, [...expired(1),['reroll',4,spent]]);

// The opening and replacement are projected by the original service. Supply
// only the resulting completed, unpaid board to the synthetic root campaign.
for (const level of [10,11,26]) {
  const play = await campaign('awards' + level, '', level);
  await play('open');
  const changed = await play('reroll', 1, [], start+1);
  assert.deepEqual(changed.rows.map(r => r.id), [5,2,3,4]);
  assert.deepEqual(changed.rows.map(r => r.kind), [0,5,10,14]);
  const signals = changed.rows.map(r => [r.kind === 13 ? 2 : r.kind,r.target+1]);
  const ready = await play('supply', null, signals, start+2);
  assert.ok(ready.rows.every(r => r.completed && !r.claimed));
  if (level === 10) {
    // The actual claim form from just before reset must fail even though
    // the revision has not changed. Leave the weekly unpaid as well.
    await play('read', null, [], midnight-1);
    const wed = await play('reroll', ready.next, [], midnight, expired(5));
    assert.deepEqual(wed.rows[3], ready.rows[3]);
    const sun = await play('reroll', wed.next, [], monday-1);
    const mon = await play('reroll', sun.next, [], monday, [['claim',4,unpaid]]);
    assert.equal(mon.tokens, 0);
    continue;
  }
  await play('claim', 3, [], start+3, [...expired(1),['reroll',5,inactive],['bonus',5,early]]);
  await play('claim', 5, [], start+4, [['claim',3,unpaid]]);
  await play('claim', 2, [], start+5, [['bonus',5,early]]);
  const paid = await play('bonus', 5, [], midnight-1, [['bonus',1,inactive]]);
  await play('read', null, [], midnight-1, [['bonus',5,'ALREADY_CLAIMED'],['claim',5,unpaid]]);
  const wed = await play('claim', 4, [], midnight, expired(5));
  assert.equal(wed.past, paid.tokens);
  assert.equal(wed.bonus, 0);
  assert.equal(wed.rows[3].assigned, start);
  const changedAgain = await play('reroll', wed.rows[0].id, [], midnight+1, [['claim',4,unpaid]]);
  const sun = await play('reroll', changedAgain.next, [], monday-1);
  assert.equal(sun.rows[3].claimed, midnight);
  assert.equal(sun.past, paid.tokens);
  const mon = await play('reroll', sun.next+3, [], monday, [...expired(sun.rows[0].id),['reroll',4,inactive]]);
  assert.equal(mon.past, sun.tokens);
  assert.equal(mon.rows[3].assigned, monday);
  await play('read', null, [], monday+1, [['reroll',mon.rows[1].id,spent]]);
  const later = await play('reroll', mon.next, [], monday+18*86400000, expired(mon.rows[0].id));
  assert.equal(later.next, mon.next + 5);
}

// Match the frozen patrol-plans journeys. Python independently verifies the
// original fights and net charges against the inputs below before using them.
for (const key of ['crafted','road','legacy']) {
  const play = await campaign(key, '', 2, 4);
  await play('open');
  await play('reroll', 1);
  const trips = key === 'crafted' ? [[[0,1],[2,34]]] :
    key === 'road' ? [[[0,1]]] : [
      [[0,1],[0,1],[2,100]], [[0,1],[1,1,2],[0,1],[4,1]],
      [[0,1],[0,1],[1,1,4],[0,1],[2,100]],
    ];
  for (const signals of trips) await play('trip', null, signals);
}

console.log(JSON.stringify({revision,start,plans}));
