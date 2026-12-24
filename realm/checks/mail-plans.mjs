// Private stdin from mail_restart.py. Only an aggregate count leaves this process.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fixture} from './mail-reference.mjs';

async function check(game, {at, states}) {
  const f = await fixture(game);
  const w = f.reset(3);
  const gold = [50,25,0];
  let revision = 0;

  async function compare() {
    const rows = w.snapshot().map(m => [
      Number(m.id), Number(m.senderId.split('-')[1]), Number(m.recipientId.split('-')[1]),
      Number(m.isRead) + 2*!m.isDeletedBySender + 4*!m.isDeletedByRecipient,
      m.subject, m.body,
    ]);
    assert.deepEqual(rows,states[revision]);
    for (const actor of [1,2,3]) {
      const inbox = rows.filter(r => r[2] === actor && (r[3] & 4));
      assert.equal(await w.count(actor),inbox.filter(r => !(r[3] & 1)).length);
      for (const sent of [false,true]) {
        const visible = sent ? rows.filter(r => r[1] === actor && (r[3] & 2)) : inbox;
        const page = await w.list(actor,sent,1);
        assert.equal(page.total,visible.length);
        assert.deepEqual(page.mails.map(m => Number(m.id)),visible.map(r => r[0]).reverse());
      }
    }
  }

  async function deliver(friend) {
    const [id,actor,target,,subject,body] = states[++revision].at(-1);
    assert.equal(id,revision);
    const {remaining,entry} = await w.send({id,actor,target,subject,body,at,friend,gold:gold[actor-1]});
    gold[actor-1] -= 25;
    assert.equal(remaining,gold[actor-1]);
    assert.equal(Date.parse(entry.createdAt),at);
    await compare();
  }

  const attempt = {actor:1,target:2,id:1,friend:1,gold:25,at,subject:'Note',body:'Text'};
  for (const [change,code] of [
    [{gold:24},'INSUFFICIENT_GOLD'], [{target:1},'SELF_MAIL'], [{target:4},'NOT_FOUND'],
    [{friend:0,pending:1},'NOT_FRIENDS'], [{friend:0,block:-1},'NOT_FRIENDS'],
    [{block:1},'BLOCKED'], [{block:-1},'BLOCKED'],
  ]) await assert.rejects(w.send({...attempt,...change}),{code});
  await compare();
  await deliver(1);
  await assert.rejects(w.read(3,1),{code:'NOT_FOUND'});
  await assert.rejects(w.remove(3,1),{code:'NOT_FOUND'});
  assert.equal((await w.read(1,1)).changed,false);
  // The service would mark on read. The local GET refuses unread bodies.
  assert.equal((await w.read(2,1,true)).entry.isRead,false);
  await compare();
  assert.equal((await w.read(2,1)).changed,true);
  assert.equal((await w.read(2,1)).changed,false);
  revision++;
  await compare();
  await deliver(-1);
  assert.equal((await w.read(1,3)).changed,true);
  revision++;
  await compare();
  for (const [actor,id] of [[1,1],[2,1],[1,3],[2,3]]) {
    await w.remove(actor,id);
    revision++;
    await assert.rejects(w.read(actor,id),{code:'NOT_FOUND'});
    // Unlike the local POST, the service permits another soft delete.
    if (actor === 1) await w.remove(actor,id);
    await compare();
  }
  await deliver(1);
  assert.deepEqual(gold,[0,0,0]);
  assert.equal(revision+1,states.length);
  return states.length;
}

try {
  console.log(await check(process.argv[2],JSON.parse(readFileSync(0,'utf8'))));
} catch {
  console.error('mail reference mismatch');
  process.exitCode = 1;
}
