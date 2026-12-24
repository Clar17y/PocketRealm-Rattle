// Node 24. node realm/checks/mail_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, source_sha256} from './mail-reference.mjs';

const first = 946684800000, last = 4102444799999, max = 0xffffffff;
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n') + '\n');
const number = id => {
  assert.match(id,/^player-[1-9]\d*$/);
  return Number(id.slice(7));
};
const subjectMax = '📬'.repeat(50), bodyMax = '界🌍a'.repeat(250);

// Service-only observations. These inputs or outcomes have no matching
// command in the clean, stable-player protocol.
async function observe(f) {
  const w = f.reset(2);
  const attempt = {actor:1,target:2,friend:1,gold:25,at:first,id:1,subject:'Note',body:'Text'};
  const send = fields => w.send({...attempt,...fields});
  await assert.rejects(send({target:'alias',friend:0}),{code:'SELF_MAIL'});
  await assert.rejects(send({actor:3,friend:0}),{code:'NOT_FOUND'});
  const {entry} = await send({subject:' \0A\x07\x1fB\x7f\x80\x9f ',body:'\t字\r\n📬\x0b\x0c'});
  assert.equal(entry.subject,' AB ');
  assert.equal(entry.body,'\t字\r\n📬');
  const blank = await send({id:2,subject:'\x01',body:'\x9f'});
  assert.deepEqual([blank.entry.subject,blank.entry.body],['','']);
  const long = await send({id:3,subject:'\0'+subjectMax+'x',body:bodyMax+'x'});
  assert.deepEqual([long.entry.subject,long.entry.body],[subjectMax,bodyMax]);
  const split = await send({id:4,subject:'a'.repeat(99)+'📬',body:'b'.repeat(999)+'📬'});
  assert.ok(!split.entry.subject.isWellFormed() && !split.entry.body.isWellFormed());
  w.deactivate(1);
  const unavailable = await w.read(2,1);
  assert.deepEqual([unavailable.entry.senderId,unavailable.entry.senderName],['account-1','Unknown']);
  assert.equal(unavailable.changed,true);
  assert.equal(await w.count(2),3);
  return {
    sameAccount:'SELF_MAIL', missingSender:'NOT_FOUND', inactiveSender:'account ID and Unknown',
    text:'Service strips controls except TAB/CR/LF, keeps outer spaces and permits empty results. ' +
      'UTF-16 slicing can split a pair. Local validation precedes the probe.',
    read:'Original recipient read marks once. Fixture rolls back that mark for read-only GET and keeps it for READ.',
    repeatedDelete:'Original succeeds on a hidden copy while the other remains. Local NOT_FOUND excluded.',
    pruning:'Original can retain a row hidden on both sides. Local storage removes it.',
  };
}

export async function corpus(game) {
  const f = await fixture(game);
  assert.deepEqual(f.limits,{GOLD_COST:25,MAX_SUBJECT_LENGTH:100,MAX_BODY_LENGTH:1000,
    MAX_INBOX_SIZE:100,MAX_SENT_SIZE:50});
  const observations = await observe(f);
  const inputs = [], outputs = [], histories = [], verbs = {}, errors = {};
  let w, players, now, step, rev, updated, history;
  let repeatedDeletes = 0, aborted = 0, hiddenBoth = 0, peakUnread = 0;
  function record(command,response) {
    const verb = command[0];
    verbs[verb] = (verbs[verb] ?? 0)+1;
    inputs.push(command.join('\t'));
    outputs.push(response.join('\t'));
    history.rows++;
  }
  function state() {
    record(['REV'],['OK',rev,updated]);
  }
  function start(name,size,born=first,increment=1) {
    assert.ok(Number.isInteger(size) && size >= 2 && size <= 64);
    assert.ok(Number.isSafeInteger(born) && born >= first && born <= last);
    players = size;
    w = f.reset(players);
    now = updated = born;
    step = increment;
    rev = 0;
    history = {name,players,rows:0,sent:0,read:0,deleted:0,refused:0};
    histories.push(history);
    record(['START',players,born],['OK']);
    state();
  }
  function member(n) {
    return Number.isInteger(n) && n >= 1 && n <= players;
  }
  function commit(kind) {
    history[kind]++;
    rev++;
    updated = now;
  }
  // IDs and revision times are local projections. All decisions, balances,
  // read transitions and visible entries come from the pinned service.
  async function run(command,failure,action) {
    const [verb,actor] = command;
    assert.ok(member(actor));
    assert.ok(Number.isSafeInteger(now) && now >= updated && now <= last);
    let result;
    try {
      result = await action();
      assert.equal(failure,undefined,verb+' unexpectedly succeeded');
      record(command,['OK',...result]);
    } catch (error) {
      if (!(error instanceof f.AppError)) throw error;
      assert.equal(error.code,failure,verb+' at row '+(inputs.length+1));
      errors[error.code] = (errors[error.code] ?? 0)+1;
      history.refused++;
      record(command,['ERR',error.code]);
    }
    if (['SEND','READ','DEL'].includes(verb)) {
      state();
      now += step;
    }
    return result;
  }
  async function send(actor,target,{friend=1,pending=0,block=0,gold=125,
    subject='Letter '+(rev+1),body='Message '+(rev+1),failure}={}) {
    assert.ok(Number.isInteger(target) && target > 0 && target <= max);
    assert.ok(Number.isInteger(gold) && gold >= 0 && gold <= max);
    assert.ok(!(friend && pending));
    assert.ok([friend,pending,block].every(d => [-1,0,1].includes(d)));
    if (friend || pending || block) assert.ok(member(target) && actor !== target);
    for (const [text,limit] of [[subject,100],[body,1000]]) {
      assert.ok(text.length && text.length <= limit && text.trim() === text &&
        text.isWellFormed() && !/[\x00-\x1f\x7f-\x9f]/u.test(text));
    }
    const result = await run(['SEND',actor,target,+!!friend,+!!block,gold,now,subject,body],failure,async () => {
      const {entry,remaining} = await w.send({actor,target,friend,pending,block,gold,at:now,id:rev+1,subject,body});
      assert.deepEqual([number(entry.senderId),number(entry.recipientId),entry.subject,entry.body,remaining],
        [actor,target,subject,body,gold-25]);
      commit('sent');
      return [remaining,entry.id];
    });
    return result && Number(result[1]);
  }
  async function get(actor,id,read) {
    return run(['GET',actor,id],read === undefined ? 'NOT_FOUND' : undefined,async () => {
      const {entry:e} = await w.read(actor,id,true);
      assert.equal(e.id,String(id));
      assert.equal(e.isRead,read);
      return [number(e.senderId),number(e.recipientId),Date.parse(e.createdAt),+e.isRead,e.subject,e.body];
    });
  }
  async function open(actor,id,change) {
    await run(['READ',actor,id,now],change === undefined ? 'NOT_FOUND' : undefined,async () => {
      const {changed,entry} = await w.read(actor,id);
      assert.equal(changed,change);
      if (changed) {
        assert.equal(number(entry.recipientId),actor);
        commit('read');
      }
      return [];
    });
  }
  async function remove(actor,id,failure) {
    await run(['DEL',actor,id,now],failure,async () => {
      await w.remove(actor,id);
      commit('deleted');
      return [];
    });
  }
  async function count(actor,expected) {
    assert.ok(member(actor));
    const unread = await w.count(actor);
    assert.equal(unread,expected);
    peakUnread = Math.max(peakUnread,unread);
    record(['COUNT',actor],['OK',unread]);
  }
  async function pages(actor,sent,newest) {
    assert.ok(member(actor));
    const end = Math.ceil(newest.length/20)+1;
    for (const page of [...Array.from({length:end},(_,i) => i+1),max]) {
      const {total,mails} = await w.list(actor,sent,page);
      const ids = mails.map(e => Number(e.id));
      assert.equal(total,newest.length);
      assert.deepEqual(ids,newest.slice(20*(page-1),20*page));
      assert.ok(mails.every(e => number(sent ? e.senderId : e.recipientId) === actor));
      record(['LIST',actor,+sent,page],['OK',total,...ids]);
    }
  }

  start('authorization',64);
  await pages(1,true,[]);
  await pages(64,false,[]);
  await send(1,1,{friend:0,gold:0,failure:'SELF_MAIL'});
  for (const target of [65,max]) await send(1,target,{friend:0,gold:0,failure:'NOT_FOUND'});
  for (const pending of [0,1,-1]) {
    for (const block of [0,1,-1]) {
      await send(1,64,{friend:0,pending,block,gold:block ? 0 : 25,failure:'NOT_FRIENDS'});
    }
  }
  for (const friend of [1,-1]) {
    for (const block of [1,-1]) {
      for (const gold of [24,25]) await send(1,64,{friend,block,gold,failure:'BLOCKED'});
    }
    await send(1,64,{friend,gold:24,failure:'INSUFFICIENT_GOLD'});
  }
  await count(64,0);
  await get(64,1);
  const letter = await send(1,64,{friend:-1,gold:25,subject:'Notes & <tags>',body:'Olá 世界 📬 "yes"'});
  await count(64,1);
  await count(1,0);
  await get(63,letter);
  await open(63,letter);
  await remove(63,letter,'NOT_FOUND');
  await pages(63,false,[]);
  await open(1,letter,false);
  await get(1,letter,false);
  // No recipient session is needed for delivery. Remove the friendship
  // and block before opening the already delivered message.
  await send(64,1,{friend:0,block:-1,failure:'NOT_FRIENDS'});
  const [sender,,,,subject] = await get(64,letter,false);
  await count(64,1);
  await open(64,letter,true);
  await open(64,letter,false);
  await get(1,letter,true);
  await count(64,0);
  await send(64,sender,{friend:0,failure:'NOT_FRIENDS'});
  const reply = await send(64,sender,{friend:-1,subject:'Re: '+subject,gold:50});
  assert.equal(reply,3);
  await get(1,reply,false);
  await pages(1,false,[reply]);
  await pages(1,true,[letter]);
  await open(1,reply,true);
  await send(1,64,{subject:subjectMax,body:bodyMax});
  await get(64,5,false);
  await get(1,5,false);
  await open(1,max);
  await remove(1,max,'NOT_FOUND');

  for (const side of [1,2]) {
    start(side === 1 ? 'sender first' : 'recipient first',2);
    const other = 3-side;
    const id = await send(1,2,{subject:'A',body:'B'});
    await remove(side,id);
    const before = w.snapshot();
    await w.remove(side,id); // Service-only idempotent success.
    assert.deepEqual(w.snapshot(),before);
    repeatedDeletes++;
    await get(side,id);
    await open(side,id);
    await get(other,id,false);
    await pages(side,side === 1,[]);
    await pages(other,other === 1,[id]);
    await count(2,+(side === 1));
    await open(other,id,other === 2);
    await count(2,0);
    await remove(other,id);
    assert.deepEqual(w.snapshot(),[]);
    await remove(other,id,'NOT_FOUND');
    await remove(side,id,'NOT_FOUND');
    await get(other,id);
    assert.ok(await send(2,1) > id);
    await get(1,id);
  }

  for (const actor of [1,2]) {
    start('crossing from '+actor,2,last,0);
    const other = 3-actor;
    const a = await send(actor,other), b = await send(other,actor);
    await count(actor,1);
    await count(other,1);
    await open(actor,b,true);
    await get(other,b,true);
    await get(other,a,false);
    await remove(other,b);
    await get(actor,b,true);
    await count(other,1);
  }

  // Two full Sent folders feed one inbox. The next debit crosses both
  // limits, pruning either one shared oldest row or two distinct rows.
  for (const actor of [1,3]) {
    start(actor === 1 ? 'shared oldest' : 'different oldest',4,1700000000000,actor === 1 ? 0 : 7);
    const inbox = [], sent = {1:[],3:[]};
    for (let i=1; i<=100; i++) {
      const from = i <= 50 ? 1 : 3;
      const id = await send(from,2,{friend:from === 1 ? 1 : -1,gold:25*(51-sent[from].length)});
      inbox.unshift(id);
      sent[from].unshift(id);
      if ([19,20,21,49,50,51,99,100].includes(i)) {
        await pages(from,true,sent[from]);
        await pages(2,false,inbox);
        await count(2,i);
      }
    }
    const before = w.snapshot();
    await assert.rejects(w.send({actor,target:2,friend:1,gold:25,at:now,id:rev+1,
      subject:'Abort',body:'Rollback',fail:true}),/injected transaction abort/);
    assert.deepEqual(w.snapshot(),before);
    aborted++;
    await send(actor,2,{gold:24,failure:'INSUFFICIENT_GOLD'});
    await count(2,100);
    await get(2,1,false);
    const next = await send(actor,2,{gold:25});
    inbox.unshift(next);
    inbox.pop();
    sent[actor].unshift(next);
    const oldest = sent[actor].pop();
    await get(2,1);
    await get(actor,oldest);
    if (actor === 1) {
      const row = w.snapshot().find(r => r.id === '1');
      assert.ok(row.isDeletedBySender && row.isDeletedByRecipient);
      hiddenBoth++;
    } else {
      await get(1,1,false);
      await get(2,oldest,false);
      await open(2,oldest,true);
    }
    await get(4,next);
    await count(2,actor === 1 ? 100 : 99);
    await pages(2,false,inbox);
    await pages(1,true,sent[1]);
    await pages(3,true,sent[3]);
    // A manual deletion frees only one folder. Send to a different
    // recipient, then refill the inbox without pruning that recipient.
    await remove(2,inbox.splice(19,1)[0]);
    const extra = await send(actor,4);
    sent[actor].unshift(extra);
    const pruned = sent[actor].pop();
    await get(actor,pruned);
    await get(2,pruned,false);
    await remove(actor,sent[actor].splice(20,1)[0]);
    const refill = await send(actor,2);
    sent[actor].unshift(refill);
    inbox.unshift(refill);
    await count(2,actor === 1 ? 100 : 99);
    await count(4,1);
    await pages(4,false,[extra]);
    await pages(2,false,inbox);
    await pages(actor,true,sent[actor]);
    // Only the inbox overflows. Evict a read letter while preserving its
    // sender's copy (when still visible) and the new sender's short folder.
    const evicted = inbox.pop();
    await open(2,evicted,true);
    const fresh = await send(4,2);
    inbox.unshift(fresh);
    await get(2,evicted);
    await get(1,evicted,sent[1].includes(evicted) ? true : undefined);
    await count(2,actor === 1 ? 100 : 99);
    await pages(2,false,inbox);
    await pages(4,true,[fresh]);
    state();
  }
  return {inputs,outputs,coverage:{histories,verbs,errors,peakUnread,repeatedDeletes,aborted,hiddenBoth,observations}};
}

// Check bytes including delimiters and the last LF. Never print letter text
// (or arbitrary probe output) in diagnostics.
function compare(inputs,expected,actual) {
  if (expected.equals(actual)) return;
  let offset = 0, line = 0, start = 0;
  while (offset < expected.length && expected[offset] === actual[offset]) {
    if (expected[offset++] === 10) { line++; start = offset; }
  }
  const command = inputs[line]?.split('\t').slice(0,3).join(' ') ?? 'EOF';
  throw Error('Probe mismatch at line '+(line+1)+' ['+command+'], byte '+(offset-start+1));
}

function controls(inputs,outputs,expected) {
  const labels = [];
  const check = bytes => compare(inputs,expected,bytes);
  check(encode(outputs));
  function reject(label,bytes,line) {
    assert.throws(() => check(bytes),new RegExp('Probe mismatch at line '+(line+1)+' '));
    labels.push(label);
  }
  function change(label,i,replacement) {
    assert.ok(i >= 0 && outputs[i] !== replacement,label);
    reject(label,encode(outputs.with(i,replacement)),i);
  }
  const paid = outputs.indexOf('OK\t0\t1');
  change('freeLetter',paid,'OK\t25\t1');
  change('wrongId',paid,'OK\t0\t2');
  change('errorOrder',outputs.indexOf('ERR\tBLOCKED'),'ERR\tINSUFFICIENT_GOLD');
  change('mutationOnRefusal',outputs.indexOf('ERR\tSELF_MAIL')+1,'OK\t1\t'+first);
  const visible = inputs.indexOf('GET\t1\t1');
  assert.ok(visible >= 0);
  const entry = outputs[visible].split('\t');
  assert.deepEqual(entry.slice(0,3),['OK','1','64']);
  change('foreignLeak',inputs.indexOf('GET\t63\t1'),outputs[visible]);
  const hidden = inputs.findIndex((s,i) => s === 'GET\t1\t1' && outputs[i] === 'ERR\tNOT_FOUND');
  const survivor = inputs.indexOf('GET\t2\t1',hidden);
  assert.ok(hidden >= 0 && outputs[survivor].startsWith('OK\t1\t2\t'));
  change('hiddenLeak',hidden,outputs[survivor]);
  change('mixedRecipient',visible,entry.with(2,63).join('\t'));
  change('senderMarkedRead',visible,entry.with(4,1).join('\t'));
  change('wrongTime',visible,entry.with(3,last).join('\t'));
  change('unread',inputs.indexOf('COUNT\t64'),'OK\t1');
  const unicode = inputs.indexOf('GET\t64\t5');
  change('shortSubject',unicode,outputs[unicode].replace(subjectMax,subjectMax.slice(2)));
  change('shortBody',unicode,outputs[unicode].replace(bodyMax,bodyMax.slice(0,-1)));
  const page = outputs.findIndex(s => s.startsWith('OK\t100\t100\t99\t'));
  const ids = outputs[page].split('\t');
  change('tieOrder',page,ids.with(2,99).with(3,100).join('\t'));
  change('lostEntry',page,ids.slice(0,-1).join('\t'));
  change('extraTab',0,'OK\t');
  const swapped = outputs.with(paid,outputs[paid+1]).with(paid+1,outputs[paid]);
  reject('reorderedReplies',encode(swapped),paid);
  reject('missingLF',expected.subarray(0,-1),outputs.length-1);
  reject('extraLine',encode([...outputs,'']),outputs.length);
  return labels;
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/mail_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs,outputs,coverage} = await corpus(values.game);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs,outputs,expected);
  const hashes = {source_sha256,coverage_sha256:hash(JSON.stringify(coverage)),
    input_sha256:hash(requests),output_sha256:hash(expected)};
  // Freeze the independently generated TSV streams before starting a child.
  assert.equal(hashes.input_sha256,'9303960143439c3d6a796c7948b5c53f4127361f0c353315817eca1f89107c8e');
  assert.equal(hashes.output_sha256,'23fdcd4646bcdc6b48b9541c1fc1b8ac2320bfea5eaa42b148698cc01e88948c');
  if (positionals.length) {
    const result = spawnSync(positionals[0],[],{
      env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536,
    });
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:inputs.length,
    ...coverage,negativeControls,...hashes,
    supplied:'Private synthetic roster, social edges, balances, transactions and clock. ' +
      'Revision IDs and timestamp tie order are local projections.'}));
}

if (import.meta.main) await replay();
