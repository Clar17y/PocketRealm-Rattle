// Node 24. Run the original services serially, with no database or live accounts.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

const files = {
  shared,
  mail:['apps/api/src/services/friendMailService.ts',
    '088ec7c5b8fce1d1068bd6498b5f8b66d7291ff0b640188aebc5637732f21bdb'],
  blocks:['apps/api/src/services/blockService.ts',
    '265a3f08d6d319ee46faf09a1d68e985a899e75c23747894a79c4872fea3da4e'],
  sanitize:['apps/api/src/utils/sanitize.ts',
    'b74743e6e2bf265c9d813c57aec24a2b1f78e002bb30b209d4c3a97c45da193b'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');

export async function fixture(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const source = pinned(game,files,{
    '@pocketrealm/database':database, '@pocketrealm/shared':'shared',
    '../middleware/errorHandler':errors, './blockService':'blocks', '../utils/sanitize':'sanitize',
  });
  try {
    const mail = await import(source.urls.mail);
    const {MAIL_CONSTANTS:limits} = await import(source.urls.shared);
    const {prisma} = await import(database);
    const {AppError} = await import(errors);
    return {limits, AppError, reset:players => world(players,prisma,mail)};
  } finally {
    source.close();
  }
}

function matches(row,where) {
  return Object.entries(where).every(([key,value]) => {
    if (key === 'OR') return value.some(part => matches(row,part));
    if (key === 'blockerId_blockedId') return matches(row,value);
    assert.ok(Object.hasOwn(row,key),key);
    if (typeof value === 'object') {
      if ('in' in value) return value.in.includes(row[key]);
      assert.ok('gte' in value);
      return row[key] >= value.gte;
    }
    return row[key] === value;
  });
}

function select(row,fields) {
  if (!row) return null;
  return Object.fromEntries(Object.keys(fields).map(key => {
    assert.ok(fields[key] === true && Object.hasOwn(row,key),key);
    return [key,row[key]];
  }));
}

const player = n => 'player-' + n;
const account = n => 'account-' + n;
const find = rows => ({where,select:fields}) => select(rows.find(r => matches(r,where)),fields);

function world(players,prisma,mail) {
  const roster = Array.from({length:players},(_,i) => ({
    id:player(i+1), accountId:account(i+1), username:'Pilot' + (i+1), gold:0,
  }));
  const active = new Map(roster.map(r => [r.accountId,select(r,{id:true,username:true})]));
  roster.push({...roster[0],id:player('alias'),username:'Twin'});
  const letters = [], friendships = [], blocks = [];
  const snapshot = () => letters.map(r => ({...r}));
  let nextId, clock, abort, marked;
  prisma.player = {findUnique:find(roster)};
  prisma.friendship = {findFirst:find(friendships)};
  prisma.playerBlock = {findUnique:find(blocks)};

  function project(row,{select:fields,include}) {
    if (!row || fields) return select(row,fields);
    function relation(side) {
      const fields = include[side].select.activePlayer.select;
      return {activePlayer:select(active.get(row[side+'Id']),fields)};
    }
    return {...row,sender:relation('sender'),recipient:relation('recipient')};
  }
  function table(rows) {
    return {
      findFirst:args => project(rows.find(r => matches(r,args.where)),args),
      count:({where}) => rows.filter(r => matches(r,where)).length,
      findMany(args) {
        const {where,orderBy,skip=0,take} = args;
        const direction = {asc:1,desc:-1}[orderBy.createdAt];
        assert.ok(direction && skip >= 0 && take > 0);
        // The service orders by time alone. Break ties by numeric issue ID here.
        return rows.filter(r => matches(r,where))
          .sort((a,b) => direction * (a.createdAt - b.createdAt || a.id - b.id))
          .slice(skip,skip+take).map(r => project(r,args));
      },
      create({data,include}) {
        const row = {id:String(nextId),createdAt:new Date(clock),isRead:false,
          isDeletedBySender:false,isDeletedByRecipient:false,...data};
        assert.ok(!rows.some(r => r.id === row.id));
        rows.push(row);
        return project(row,{include});
      },
      updateMany({where,data}) {
        const selected = rows.filter(r => matches(r,where));
        for (const row of selected) Object.assign(row,data);
        return {count:selected.length};
      },
      update({where,data}) {
        const row = rows.find(r => matches(r,where));
        if (data.isRead) {
          assert.equal(row.isRead,false);
          marked = row;
        }
        return Object.assign(row,data);
      },
      delete({where}) {
        const index = rows.findIndex(r => matches(r,where));
        assert.ok(index >= 0);
        return rows.splice(index,1)[0];
      },
    };
  }
  prisma.friendMail = table(letters);
  // Stage both sides of the transaction, including soft pruning. Throwing
  // from the callback (or just before publication) leaves both arrays intact.
  prisma.$transaction = async callback => {
    const draft = snapshot();
    const balances = roster.map(r => ({...r}));
    const result = await callback({
      friendMail:table(draft),
      player:{updateMany({where,data}) {
        const selected = balances.filter(r => matches(r,where));
        for (const row of selected) row.gold -= data.gold.decrement;
        return {count:selected.length};
      }},
    });
    if (abort) throw Error('injected transaction abort');
    letters.splice(0,letters.length,...draft);
    roster.splice(0,roster.length,...balances);
    return result;
  };

  // Social state is supplied per attempt. Signed directions are relative
  // to the sender. A pending edge must not authorize either direction.
  async function send({actor,target,friend,pending,block,gold,at,id,subject,body,fail=false}) {
    friendships.length = blocks.length = 0;
    const pair = direction => direction > 0 ? [account(actor),account(target)] : [account(target),account(actor)];
    if (friend || pending) {
      const [senderId,receiverId] = pair(friend || pending);
      friendships.push({id:'edge',senderId,receiverId,status:friend ? 'accepted' : 'pending'});
    }
    if (block) {
      const [blockerId,blockedId] = pair(block);
      blocks.push({id:'block',blockerId,blockedId});
    }
    nextId = id;
    clock = at;
    abort = fail;
    const sender = roster.find(r => r.id === player(actor));
    if (sender) sender.gold = gold;
    const before = roster.map(r => r.gold);
    const previous = snapshot();
    let entry;
    try {
      entry = await mail.sendMail(player(actor),player(target),subject,body);
    } catch (error) {
      assert.deepEqual(roster.map(r => r.gold),before);
      assert.deepEqual(letters,previous);
      throw error;
    }
    assert.equal(entry.id,String(id));
    assert.equal(entry.createdAt,new Date(at).toISOString());
    assert.equal(entry.goldCost,25);
    assert.equal(entry.isSystem,false);
    assert.equal(entry.isRead,false);
    before[actor-1] -= entry.goldCost;
    assert.deepEqual(roster.map(r => r.gold),before);
    return {entry,remaining:roster[actor-1].gold};
  }

  async function read(actor,id,peek=false) {
    marked = null;
    try {
      const entry = await mail.readMail(player(actor),String(id));
      // The original read both authorizes and marks. GET exposes the
      // pre-read value and rolls back that write. READ keeps it.
      if (marked) {
        assert.equal(marked.id,entry.id);
        assert.equal(entry.isRead,true);
        if (peek) entry.isRead = false;
      }
      return {entry,changed:!!marked && !peek};
    } finally {
      if (peek && marked) marked.isRead = false;
    }
  }
  return {
    send, read,
    remove:(actor,id) => mail.deleteMail(player(actor),String(id)),
    list:(actor,sent,page) => (sent ? mail.getSentMail : mail.getInbox)(player(actor),page),
    count:actor => mail.getUnreadCount(player(actor)),
    deactivate:n => active.delete(account(n)),
    snapshot,
  };
}

// As a command, compare the website's two account letters. Imports still serve friend mail.
if (import.meta.main) await compareLetters();

async function compareLetters() {
  const {spawnSync} = await import('node:child_process');
  const [probe, game = 'game'] = process.argv.slice(2);
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  delete process.env.EMAIL_FROM;
  delete process.env.APP_URL;
  process.env.RESEND_API_KEY = 're_local_fixture';
  const expected = [], lines = [];
  globalThis.fetch = async (_, request) => expected.push(JSON.parse(request.body));
  const resend = stub(`export class Resend {
    emails = {send: data => fetch('/emails', {body: JSON.stringify(data)})};
  }`);
  const source = pinned(game, {
    sanitize: files.sanitize,
    email: ['apps/api/src/services/emailService.ts', 'f230093dd5ea25332ec0f90292f015da0d1ed3e639564dd0a7d4e42fbab06cbf'],
  }, {resend, '../utils/sanitize': 'sanitize'});
  const mail = await import(source.urls.email).finally(source.close);
  const functions = [mail.sendVerificationEmail, mail.sendPasswordResetEmail];
  for (let i = 0; i < 512; i++) {
    const name = ['<&"\'>', 'plain', 'Ĝ雪🙂', '&amp;', 'A B', 'a\\b', 'ß', ''][i % 8] + i;
    const email = 'name+' + i + '@example.invalid';
    const token = i.toString(16).padStart(64, '0');
    for (const [kind, send] of functions.entries()) {
      await send(email, token, name);
      lines.push([kind, email, token, name].join('\t'));
    }
  }
  const run = spawnSync(probe, {input: lines.join('\n') + '\n', encoding: 'utf8', maxBuffer: 8 << 20});
  assert.equal(run.status, 0, run.error?.code ?? 'probe failed');
  const actual = run.stdout.trimEnd().split('\n');
  assert.equal(actual.length, expected.length);
  for (const [i, line] of actual.entries()) {
    const letter = JSON.parse(line);
    assert.deepEqual(Object.keys(letter).sort(), Object.keys(expected[i]).sort());
    for (const key of Object.keys(letter)) assert(letter[key] === expected[i][key], 'letter ' + i + ' field ' + key);
  }
  console.log(actual.length + ' letters equal to emailService.ts');
}
