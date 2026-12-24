// Node 24. The original services run serially against synthetic accounts.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, errors, pinned, shared} from '../../inventory/pinned.mjs';

export const SEND = 1, ACCEPT = 2, DECLINE = 3, REMOVE = 4, BLOCK = 5, UNBLOCK = 6;

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const source = pinned(game, {
    shared,
    friends: ['apps/api/src/services/friendService.ts',
      '928251a9198f2b096623d81fd97e99fcda075378de5461ac69f23bcdf8035ec0'],
    blocks: ['apps/api/src/services/blockService.ts',
      '265a3f08d6d319ee46faf09a1d68e985a899e75c23747894a79c4872fea3da4e'],
  }, {
    '@pocketrealm/database': database, '@pocketrealm/shared': 'shared',
    '../middleware/errorHandler': errors, './blockService': 'blocks',
  });
  try {
    const friends = await import(source.urls.friends);
    const blocks = await import(source.urls.blocks);
    const {prisma} = await import(database);
    const {AppError} = await import(errors);
    const {FRIEND_CONSTANTS: limits} = await import(source.urls.shared);
    const actions = [null, friends.sendFriendRequest, friends.acceptFriendRequest,
      friends.declineFriendRequest, friends.unfriend, blocks.blockPlayer, blocks.unblockPlayer];
    return {limits, reset: players => world(players, prisma, AppError, actions, friends)};
  } finally {
    source.close();
  }
}

// Interpret the pinned queries, including AND with a nested OR. Return projections
// so an accidental read of an unselected field cannot authorize a mutation.
function matches(row, where) {
  return Object.entries(where).every(([key, value]) => {
    if (key === 'OR') return value.some(part => matches(row, part));
    if (key === 'blockerId_blockedId') return matches(row, value);
    assert.ok(Object.hasOwn(row, key), key);
    return row[key] === value;
  });
}

function select(row, fields) {
  if (!row) return null;
  return Object.fromEntries(Object.keys(fields).map(key => {
    assert.ok(fields[key] === true && Object.hasOwn(row, key), key);
    return [key, row[key]];
  }));
}

const playerId = (n, alias = false) => (alias ? 'alias-' : 'player-') + n;
const username = (n, alias = false) => (alias ? 'Twin' : 'Pilot') + String(n).padStart(2, '0');

function world(players, prisma, AppError, actions, friends) {
  const accounts = new Map();
  const roster = [];
  for (let n = 1; n <= players; n++) {
    const accountId = 'account-' + n;
    accounts.set(accountId, n);
    for (const alias of [false, true]) {
      roster.push({accountId, id:playerId(n, alias), username:username(n, alias), characterLevel:n});
    }
  }
  const friendships = [], blocks = [];
  // Keep deleted IDs in the translation table for stale lookups. Service keys
  // count inserts only. Public IDs count all successful commands.
  const publicId = new Map(), serviceId = new Map();
  let revision = 0, clock, affected;
  function insert(rows, data) {
    const id = 'record-' + (publicId.size + 1);
    assert.ok(!serviceId.has(revision + 1));
    publicId.set(id, revision + 1);
    serviceId.set(revision + 1, id);
    const row = {id, createdAt:new Date(clock), ...data};
    rows.push(row);
    return row;
  }
  function table(rows) {
    const find = ({where, select:fields}) => select(rows.find(r => matches(r, where)), fields);
    return {
      findFirst:find, findUnique:find,
      findMany({where, select:fields}) {
        return rows.filter(r => matches(r, where)).map(r => select(r, fields));
      },
      delete({where}) {
        const index = rows.findIndex(r => matches(r, where));
        assert.ok(index >= 0);
        [affected] = rows.splice(index, 1);
        return affected;
      },
    };
  }
  prisma.player = {
    findUnique:table(roster).findUnique,
    findFirst({where:{username, accountId}, select:fields}) {
      assert.equal(username.mode, 'insensitive');
      return select(roster.find(r => !accountId.notIn.includes(r.accountId) &&
        r.username.toLowerCase().includes(username.contains.toLowerCase())), fields);
    },
  };
  prisma.friendship = {
    ...table(friendships),
    count: ({where}) => friendships.filter(r => matches(r, where)).length,
    create({data, select:fields}) {
      affected = insert(friendships, {...data, acceptedAt:null});
      return select(affected, fields);
    },
    update({where, data}) {
      affected = friendships.find(r => matches(r, where));
      assert.equal(data.acceptedAt.getTime(), clock);
      return Object.assign(affected, data);
    },
    deleteMany({where}) {
      let count = 0;
      for (let i = friendships.length - 1; i >= 0; i--) {
        if (matches(friendships[i], where)) {
          friendships.splice(i, 1);
          count++;
        }
      }
      return {count};
    },
  };
  prisma.playerBlock = {
    ...table(blocks),
    upsert({where, create, update}) {
      assert.deepEqual(update, {});
      affected = blocks.find(r => matches(r, where)) ?? insert(blocks, create);
      return affected;
    },
  };
  // Exercise both operations in the original callback. No DB isolation or
  // rollback is inferred from this single-writer fixture.
  prisma.$transaction = callback => callback(prisma);

  function edges() {
    const rows = friendships.map(r => {
      assert.ok(r.status === 'pending' || r.status === 'accepted');
      return [publicId.get(r.id), accounts.get(r.senderId), accounts.get(r.receiverId),
        r.status === 'pending' ? 1 : 2, +r.createdAt, r.acceptedAt?.getTime() ?? 0];
    });
    for (const r of blocks) {
      rows.push([publicId.get(r.id), accounts.get(r.blockerId), accounts.get(r.blockedId),
        3, +r.createdAt, 0]);
    }
    assert.ok(rows.every(row => row.every(Number.isSafeInteger)));
    return rows.sort((a, b) => a[0] - b[0]);
  }

  async function act(actor, op, arg, now, alias) {
    const before = edges();
    const target = op === SEND || op === BLOCK ? playerId(arg, alias === 'target')
      : serviceId.get(arg) ?? 'missing-' + arg;
    clock = now;
    affected = null;
    // The pinned accept operation uses new Date() directly. Scope the clock
    // to this call and restore it even on an unexpected service exception.
    const RealDate = Date;
    if (op === ACCEPT) globalThis.Date = class extends RealDate {
      constructor(...args) { super(...(args.length ? args : [now])); }
    };
    try {
      const result = await actions[op](playerId(actor, alias === 'actor'), target);
      if (op === SEND) assert.equal(result.friendshipId, affected.id);
    } catch (error) {
      if (!(error instanceof AppError)) throw error;
      assert.equal(affected, null);
      assert.deepEqual(edges(), before);
      return {error:error.code};
    } finally {
      globalThis.Date = RealDate;
    }
    const id = publicId.get(affected.id);
    assert.ok(id);
    return {revision:++revision, id, edges:edges()};
  }

  async function search(actor, fragment) {
    const result = await friends.findPlayerByUsername(fragment, playerId(actor));
    return result?.id ?? null;
  }
  async function visible(actor, target, alias = false) {
    const id = await search(actor, username(target, alias).toLowerCase());
    if (id === null) return false;
    assert.equal(id, playerId(target, alias));
    return true;
  }
  return {act, visible, search};
}
