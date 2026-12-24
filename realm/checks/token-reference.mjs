// Node 24. Execute the archived shop seed and service bodies with a lexical
// clock and a one-player, copy-on-commit substitute for Prisma.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {errors, revision} from '../../inventory/pinned.mjs';

assert.equal(revision, '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31');
const files = {
  seed:['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
  shop:['apps/api/src/services/questShopService.ts',
    'dd2fc370bc65d8ab59e6eaea1adf6307bbba9f1d0c4c97bddbf3caaf10746363'],
  buffs:['apps/api/src/services/buffService.ts',
    '8d66a9e5ce24e4fee942f06a1a4a96cc770eebc857380529902ab42c4194018e'],
  dates:['apps/api/src/utils/dateHelpers.ts',
    'be81e1270f709b028340d34770df3ce2b0bbe8711e9a40e6a85c7327ea88bdfb'],
};
const hash = data => createHash('sha256').update(data).digest('hex');
export const source_sha256 = hash(JSON.stringify(files));
const {AppError} = await import(errors);
const playerId = 'fixture';
const weekMs = 7 * 86400000;
export const local = [1,3,4];

function load(game) {
  function body([path, digest], start, single = false) {
    const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path], {
      env:{...process.env, GIT_NO_LAZY_FETCH:'1', GIT_ALLOW_PROTOCOL:'none'},
      timeout:10000, maxBuffer:1024 * 1024,
    });
    assert.equal(hash(bytes), digest, path);
    const source = bytes.toString(), i = source.indexOf(start);
    const end = single ? source.indexOf('\n}', i) + 2 : source.length;
    assert.ok(i >= 0 && end > i, start);
    return source.slice(i, end).replace(/^export /gm, '');
  }
  // Never run seed.main, load the database client or register API routes.
  const code = [
    body(files.seed, 'async function seedShopItems()', true),
    body(files.dates, 'export function getWeekStart', true),
    body(files.shop, 'export async function getShopItems'),
    body(files.buffs, 'export async function getActiveBuffs'),
  ].join('\n');
  return compileFunction(stripTypeScriptTypes(code) + `
    return {seedShopItems, getWeekStart, getShopItems, purchaseItem, getActiveBuffs,
      getBuffValue, hasActiveBuff, consumeBuffStandalone};`, ['prisma','Date','AppError','console']);
}

const admitted = Symbol('before effect');
const failed = new Error('injected commit failure');
function database(state, items, now, options) {
  function models(s) {
    return {
      playerQuestState:{
        findUnique:() => ({questTokens:s.balance}),
        update({data}) {
          s.balance -= data.questTokens.decrement;
          return {questTokens:s.balance};
        },
      },
      playerShopPurchase:{
        findMany:() => s.purchases,
        count({where}) {
          return s.purchases.filter(row => row.shopItemId === where.shopItemId &&
            (!where.purchasedAt || row.purchasedAt >= where.purchasedAt.gte)).length;
        },
        create({data}) {
          s.purchases.push({...data, purchasedAt:new Date(now)});
          // CHECK stops after all admission gates and the original debit.
          if (options.check) throw {stop:admitted, balance:s.balance};
        },
      },
      skillPointAllocation:{
        upsert({create, update}) {
          s.allocations = (s.allocations === null ? create : update).allocations;
        },
      },
      playerBuff:{
        findMany:() => s.buffs.map(b => ({...b, shopItem:items[b.shopItemId]})),
        findUnique:({where}) => s.buffs.find(b => b.buffType === where.playerId_buffType.buffType) ?? null,
        create({data}) {
          assert.ok(!s.buffs.some(b => b.buffType === data.buffType));
          s.buffs.push({...data, id:data.buffType, createdAt:new Date(now)});
        },
        update({where, data}) {
          const b = s.buffs.find(row => row.id === where.id);
          b.remainingUses -= data.remainingUses.decrement;
          return {...b};
        },
        delete({where}) {
          s.buffs = s.buffs.filter(b => b.id !== where.id);
        },
      },
    };
  }
  return {
    ...models(state),
    shopItem:{
      findMany:() => items.filter(i => i.enabled).sort((a,b) => a.sortOrder - b.sortOrder),
      findUnique({where}) {
        const item = items[where.id];
        return item && options.disabled ? {...item, enabled:false} : item ?? null;
      },
    },
    async $transaction(fn) {
      const draft = structuredClone(state);
      const result = await fn(models(draft));
      if (options.failCommit) {
        assert.notDeepEqual(draft, state);
        throw failed;
      }
      Object.assign(state, draft);
      return result;
    },
  };
}

// Rebuild small trusted histories as dated purchases. The archived count
// predicates and getShopItems decide which rows survive a weekly reset.
function history(s, item, total, current, uses, prior, monday, started) {
  assert.ok(current <= total && total <= 32);
  for (let n = 0; n < total; n++) {
    const time = n < current ? prior :
      monday - 1 - weekMs * Math.floor((n - current) / (item.weeklyLimit ?? 1));
    assert.ok(time >= started);
    s.purchases.push({playerId, shopItemId:item.id, purchasedAt:new Date(time)});
  }
  if (uses) {
    assert.ok(item.buffType && uses <= item.buffUses);
    s.buffs.push({id:item.buffType, playerId, buffType:item.buffType, shopItemId:item.id,
      remainingUses:uses, bonusValue:item.buffValue, createdAt:new Date(prior)});
  }
}

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const services = load(game);
  const items = [];
  const seed = services({shopItem:{upsert({create}) {
    items.push({...create, id:String(items.length), enabled:true});
  }}}, Date, AppError, {log() {}});
  await seed.seedShopItems();
  assert.equal(items.length, 18);
  assert.equal(new Set(items.map(i => i.key)).size, 18);
  assert.deepEqual(local.map(id => items[id].key),
    ['talent_reset_scroll','forge_luck_scroll','forge_protection_scroll']);
  const week = t => +seed.getWeekStart(new Date(t));
  const fixed = Date.UTC(2024,0,7);
  const empty = () => ({balance:0, purchases:[], buffs:[], allocations:{smithing:4}});
  function bind(state, now, options = {}) {
    const db = database(state, items, now, options);
    class Clock extends Date {
      static now() { return now; }
      constructor(...args) { super(...(args.length ? args : [now])); }
    }
    return services(db, Clock, AppError);
  }
  const {items:catalogue} = await bind(empty(), fixed).getShopItems(playerId);
  assert.deepEqual(catalogue.map(i => i.id), items.map(i => i.id));
  for (const item of catalogue) {
    for (const [k,v] of Object.entries(items[item.id])) assert.equal(item[k], v);
  }

  async function check(id, balance, weekly, lifetime, active, disabled = false) {
    const s = empty(), item = items[id];
    s.balance = balance;
    if (item) history(s, item, lifetime, weekly, active && item.buffType ? 1 : 0, fixed, week(fixed), 0);
    const before = structuredClone(s);
    const api = bind(s, fixed, {check:true, disabled});
    try {
      await api.purchaseItem(playerId, String(id));
      assert.fail('CHECK reached effect');
    } catch (e) {
      if (e.stop === admitted) return ['OK', e.balance];
      if (e instanceof AppError) return ['ERR', e.code];
      throw e;
    } finally {
      assert.deepEqual(s, before);
    }
  }

  // The mask is supplied by the probe contract. Validate it against live
  // charges before any standalone transaction, then follow Forge call order.
  async function use(api, mask) {
    const luck = await api.getBuffValue(playerId, 'forge_luck');
    const protection = await api.hasActiveBuff(playerId, 'forge_protection');
    if (mask > 3 || ((mask & 1) && !luck) || ((mask & 2) && !protection)) {
      throw new AppError(400, 'invalid mask', 'INVALID_STATE');
    }
    if (mask & 1) await api.consumeBuffStandalone(playerId, 'forge_luck');
    if (mask & 2) await api.consumeBuffStandalone(playerId, 'forge_protection');
  }

  async function step([verb, value, earned, started, prior, now, ...counts], options = {}) {
    assert.ok(verb === 'BUY' ? local.includes(value) : verb === 'USE');
    assert.equal(counts.length, 8);
    const s = empty();
    if ('allocations' in options) s.allocations = options.allocations;
    let spent = 0;
    for (const [i,id] of local.entries()) {
      const item = items[id], total = counts[2*i], current = counts[2*i+1], uses = i ? counts[5+i] : 0;
      assert.ok(current <= item.weeklyLimit && (!uses || total));
      history(s, item, total, current, uses, prior, week(prior), started);
      spent += total * item.cost;
    }
    assert.ok(946684800000 <= started && started <= prior && prior < 4102444800000);
    assert.ok(spent <= earned && earned <= 0xffffffff && now < 4102444800000);
    if (now < prior) return ['ERR','CLOCK_RANGE'];
    s.balance = earned - spent;
    const before = structuredClone(s), api = bind(s, now, options);
    try {
      if (verb === 'BUY') {
        const result = await api.purchaseItem(playerId, String(value));
        const item = items[value];
        assert.equal(result.itemKey, item.key);
        assert.equal(result.newBalance, s.balance);
        assert.equal(s.balance, before.balance - item.cost);
        assert.equal(s.purchases.length, before.purchases.length + 1);
        if (value === 1) {
          assert.deepEqual(result.effect, {type:'talent_reset'});
          assert.deepEqual(s.allocations, {});
        } else {
          assert.deepEqual(result.effect, {type:'buff', buffType:item.buffType,
            uses:item.buffUses, value:item.buffValue});
        }
      } else {
        await use(api, value);
        assert.deepEqual(s.purchases, before.purchases);
      }
      if (verb !== 'BUY' || value !== 1) assert.deepEqual(s.allocations, before.allocations);
    } catch (e) {
      assert.deepEqual(s, before);
      if (e instanceof AppError) return ['ERR',e.code];
      throw e;
    }
    const shop = await api.getShopItems(playerId);
    const buffs = await api.getActiveBuffs(playerId);
    const purchases = local.flatMap(id => {
      const item = shop.items[id];
      return [item.purchasesLifetime, item.purchasesThisWeek];
    });
    const uses = local.slice(1).map(id => {
      const buff = buffs.find(b => b.buffType === items[id].buffType);
      if (!buff) return 0;
      assert.equal(buff.bonusValue, items[id].buffValue);
      assert.ok(buff.remainingUses > 0);
      return buff.remainingUses;
    });
    const debit = s.purchases.reduce((n,p) => n + items[p.shopItemId].cost, 0);
    assert.ok(shop.questTokens >= 0);
    assert.equal(shop.questTokens + debit, earned);
    return ['OK', shop.questTokens, debit, s.purchases.length ? week(now) : 0, ...purchases, ...uses];
  }

  async function controls() {
    assert.deepEqual(await check(1,0,1,1,0,true), ['ERR','SHOP_ITEM_NOT_FOUND']);
    const buy = id => ['BUY',id,100,fixed,fixed,fixed,0,0,0,0,0,0,0,0];
    for (const allocations of [null, {}]) {
      assert.equal((await step(buy(1), {allocations}))[1], 100 - items[1].cost);
    }
    const consume = ['USE',1,100,fixed,fixed,fixed,0,0,1,1,0,0,1,0];
    assert.deepEqual(await step(consume.with(1,4)), ['ERR','INVALID_STATE']);
    for (const cmd of [...local.map(buy), consume]) {
      await assert.rejects(step(cmd, {failCommit:true}), e => e === failed);
    }
  }
  return {catalogue, check, step, controls};
}
