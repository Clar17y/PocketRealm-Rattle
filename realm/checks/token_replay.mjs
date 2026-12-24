// Node 24. Freeze every request and service reply before launching the probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {compare} from './produce_replay.mjs';
import {fixture, local, source_sha256} from './token-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const stream = (rows, field) => Buffer.from(rows.map(row => row[field]).join('\n') + '\n');
const week = 7 * 86400000, monday = Date.UTC(2024,0,8), sunday = monday - 1;
const start = monday - 8 * week;
const empty = [0,0,0,0,0,0,0,0];

export async function corpus(game) {
  const {catalogue, check, step, controls} = await fixture(game);
  await controls();
  const rows = [], verbs = {}, errors = {};
  function record(command, reply) {
    const [verb, ...args] = command;
    assert.ok(args.every(n => Number.isSafeInteger(n) && n >= 0));
    assert.ok(reply.every(field => field != null && !/[\t\r\n]/.test(field)));
    verbs[verb] = (verbs[verb] ?? 0) + 1;
    if (reply[0] === 'ERR') errors[reply[1]] = (errors[reply[1]] ?? 0) + 1;
    rows.push({input:command.join('\t'), expected:reply.join('\t')});
  }

  for (const [id,item] of catalogue.entries()) {
    const amount = (item.buffValue ?? 0) * 100;
    assert.ok(Number.isInteger(amount));
    record(['LIST',id], ['OK',item.key,item.name,item.description,item.category,item.cost,
      item.weeklyLimit ?? 0,item.lifetimeLimit ?? 0,item.buffType ?? '',amount,item.buffUses ?? 0,
      item.sortOrder,Number(local.includes(id))]);

    // Include simultaneous failures and prior purchases outside the week.
    // CHECK inputs are independent service predicates, even for nonlocal items.
    const counts = [[0,0]];
    if (item.weeklyLimit) {
      const n = item.weeklyLimit;
      counts.push([n-1,n+1], [n,n], [n+1,n+1]);
    } else {
      assert.equal(item.lifetimeLimit, 1);
      counts.push([0,1], [1,1], [0,2]);
    }
    for (const [current,total] of counts) {
      for (const balance of [0,item.cost-1,item.cost,item.cost+1]) {
        for (const active of [0,1]) {
          const args = [id,balance,current,total,active];
          const reply = await check(...args);
          if (balance < item.cost) assert.deepEqual(reply, ['ERR','INSUFFICIENT_TOKENS']);
          else if (item.weeklyLimit && current >= item.weeklyLimit)
            assert.deepEqual(reply, ['ERR','WEEKLY_LIMIT_REACHED']);
          else if (item.lifetimeLimit && total >= item.lifetimeLimit)
            assert.deepEqual(reply, ['ERR','LIFETIME_LIMIT_REACHED']);
          else if (active && item.buffType) assert.deepEqual(reply, ['ERR','BUFF_ALREADY_ACTIVE']);
          else assert.deepEqual(reply, ['OK',balance-item.cost]);
          record(['CHECK',...args], reply);
        }
      }
    }
  }
  for (const id of [catalogue.length, 0xffffffff]) {
    const args = [id,0,1,1,1];
    const missing = await check(...args);
    assert.deepEqual(missing, ['ERR','SHOP_ITEM_NOT_FOUND']);
    record(['LIST',id], missing);
    record(['CHECK',...args], missing);
  }

  async function send(command, refusal) {
    const reply = await step(command);
    if (refusal) assert.deepEqual(reply, ['ERR',refusal], command.join(' '));
    else {
      assert.equal(reply[0], 'OK', command.join(' '));
      assert.equal(reply.length, 12);
      assert.equal(reply[1] + reply[2], command[2]);
    }
    record(command, reply);
    return reply;
  }
  const [talent,luck,protection] = local;
  for (const id of local) {
    const {cost} = catalogue[id];
    for (const earned of [0,cost-1,cost,cost+1]) {
      await send(['BUY',id,earned,start,sunday,sunday,...empty],
        earned < cost ? 'INSUFFICIENT_TOKENS' : undefined);
    }
    await send(['BUY',id,cost,start,monday,sunday,...empty], 'CLOCK_RANGE');
    for (const time of [946684800000,4102444799999]) {
      await send(['BUY',id,cost,time,time,time,...empty]);
    }
  }
  await send(['USE',0,0,start,sunday,monday,...empty]);
  await send(['USE',0,0,start,monday,sunday,...empty], 'CLOCK_RANGE');
  for (const mask of [1,2,3]) await send(['USE',mask,0,start,sunday,sunday,...empty], 'INVALID_STATE');

  // Exercise every charge pair and mask over supplied valid histories. Some
  // masks are synthetic protocol inputs, independent of actual Forge rolls.
  for (const luckUses of [0,1,2,3]) {
    for (const protectionUses of [0,1]) {
      const counts = [3,1,5,2,4,2,luckUses,protectionUses];
      for (const now of [sunday,monday,monday+1,monday+3*week]) {
        for (const mask of [0,1,2,3]) {
          const missing = ((mask & 1) && !luckUses) || ((mask & 2) && !protectionUses);
          const reply = await send(['USE',mask,900,start,sunday,now,...counts],
            missing ? 'INVALID_STATE' : undefined);
          if (!missing) {
            assert.deepEqual(reply.slice(-2), [luckUses-(mask & 1),protectionUses-(mask >> 1)]);
            assert.deepEqual(reply.slice(4,10), now === sunday ? counts.slice(0,6) : [3,0,5,0,4,0]);
          }
        }
        for (const id of local) {
          const active = (id === luck && luckUses) || (id === protection && protectionUses);
          await send(['BUY',id,900,start,sunday,now,...counts], now === sunday ?
            'WEEKLY_LIMIT_REACHED' : active ? 'BUFF_ALREADY_ACTIVE' : undefined);
        }
      }
    }
  }

  // Feed each successful poststate into the next independent row. An award
  // changes supplied earnings only. Refusals leave the last paid state intact.
  let prior = sunday - 100, counts = empty, earned = 150;
  async function action(now, verb, value, refusal) {
    const reply = await send([verb,value,earned,start,prior,now,...counts], refusal);
    if (!refusal) {
      prior = now;
      counts = reply.slice(4);
    }
  }
  for (const id of local) await action(sunday-2,'BUY',id);
  await action(sunday-1,'BUY',luck,'INSUFFICIENT_TOKENS');
  earned += 110;
  await action(sunday-1,'BUY',luck,'BUFF_ALREADY_ACTIVE');
  await action(sunday-1,'BUY',talent,'WEEKLY_LIMIT_REACHED');
  await action(sunday-1,'USE',1);
  await action(sunday-1,'USE',3);
  await action(sunday,'USE',1);
  await action(sunday,'BUY',luck);
  await action(sunday,'BUY',protection);
  earned += 150;
  await action(sunday,'BUY',protection,'WEEKLY_LIMIT_REACHED');
  await action(monday,'BUY',luck,'BUFF_ALREADY_ACTIVE');
  await action(monday,'BUY',talent);
  await action(monday,'BUY',talent,'WEEKLY_LIMIT_REACHED');
  await action(monday,'USE',3);
  await action(monday,'BUY',protection);
  await action(monday+1,'USE',1);
  await action(monday+1,'USE',1);
  await action(monday+1,'BUY',luck);
  assert.deepEqual(counts, [2,1,3,1,3,1,3,1]);
  assert.equal(new Set(rows.map(r => r.input)).size, rows.length);
  return {rows, verbs, errors};
}

function negativeControls(rows, expected) {
  compare(rows, expected);
  const wrong = [expected.subarray(0,-1), Buffer.concat([expected,Buffer.from('\n')])];
  // Mutate individual fields as well as framing, including empty seed data,
  // gate precedence, balance, week, lifetime, weekly counts and both charges.
  for (const [prefix,column,bad] of [
    ['LIST\t0',8,'forge_luck'], ['LIST\t0',9,'100'], ['LIST\t3',12,'0'],
    ['CHECK\t3\t34\t2\t2\t1',1,'WEEKLY_LIMIT_REACHED'], ['CHECK\t3\t35\t0',1,'1'],
    ['BUY\t3\t35\t',2,'34'], ['BUY\t1\t40\t',3,'0'],
    ['BUY\t4\t75\t',8,'2'], ['BUY\t4\t75\t',9,'0'],
    ['USE\t3\t900\t',10,'3'], ['USE\t3\t900\t',11,'1'],
  ]) {
    const i = rows.findIndex(r => r.input.startsWith(prefix) &&
      (!prefix.startsWith('USE') || r.expected.startsWith('OK')));
    assert.ok(i >= 0, prefix);
    const fields = rows[i].expected.split('\t');
    assert.ok(column < fields.length);
    assert.notEqual(fields[column], bad);
    wrong.push(stream(rows.with(i, {expected:fields.with(column,bad).join('\t')}), 'expected'));
  }
  for (const bad of wrong) assert.throws(() => compare(rows, bad), /Probe mismatch/);
  return {negativeControls:wrong.length, wrong_sha256:hash(Buffer.concat(wrong))};
}

async function replay() {
  const {values, positionals} = parseArgs({allowPositionals:true,
    options:{game:{type:'string'}, 'reference-only':{type:'boolean'}}});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/token_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {rows, verbs, errors} = await corpus(values.game);
  const input = stream(rows, 'input'), expected = stream(rows, 'expected');
  const hashes = {source_sha256, input_sha256:hash(input), output_sha256:hash(expected),
    ...negativeControls(rows, expected)};
  assert.deepEqual(hashes, {
    source_sha256:'0e5c5d49ea6e03d830b97c0168509c04d81bc6c6a0ae8f0234b13ff08fd5b4d2',
    input_sha256:'42f07a582ce115513545ea52a759164d360fc12d961ffced49729c5c55e381e9',
    output_sha256:'eee929a08ec27abbf1000286972671efc8a209d6bcfdd975616a2f53c0c18d69',
    negativeControls:13,
    wrong_sha256:'3f91090b951a6a1a45cf045aa4646ef9937f94395f30631d34448584d782cb9a',
  });
  if (positionals.length) {
    compare(rows, execFileSync(positionals[0], [], {
      input, env:{}, timeout:30000, maxBuffer:expected.length+65536,
    }));
  }
  console.log(JSON.stringify({revision, compared:!!positionals.length, rows:rows.length, verbs, errors,
    ...hashes, modeled:'Synthetic player, earnings, histories, clock, consumption masks and transactions. No HTTP or Forge rolls.'}));
}

if (import.meta.main) await replay();
