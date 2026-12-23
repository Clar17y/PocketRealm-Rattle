// The application service and the entitlement path are the original TypeScript.
// Only the storage boundary and AppError constructor are local test doubles.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, shared } from '../inventory/pinned.mjs';

export async function load(mode) {
  if (!['original','rattle'].includes(mode)) throw Error('Unknown backend');
  const native = mode==='rattle';
  const adapter = new URL('./turnCalculator.ts', import.meta.url).href;
  const files = {
    shared,
    service: ['apps/api/src/services/turnBankService.ts',
      'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
    entitlement: ['apps/api/src/services/premiumEntitlement.ts',
      'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  };
  if (!native) files.engine = ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'];
  const sources = pinned(fileURLToPath(new URL('../game/', import.meta.url)),files,{
    '@pocketrealm/shared':'shared', '@pocketrealm/database':database,
    '@pocketrealm/game-engine':native?adapter:'engine',
    '../middleware/errorHandler':errors, './premiumEntitlement':'entitlement',
  });
  const hooks = registerHooks({
    resolve(name, context, next) {
      if (context.parentURL===adapter && name==='@pocketrealm/shared') return next(sources.urls.shared,context);
      return next(name,context);
    }
  });
  try {
    const service = await import(sources.urls.service);
    const calculator = await import(native?adapter:sources.urls.engine);
    const {prisma} = await import(database);
    return {service, calculator, prisma, mode};
  } finally {
    hooks.deregister();
    sources.close();
  }
}

const id = 'synthetic';
const instant = new Date('2026-01-10T14:33:21.900Z');
const row = (currentTurns, regenProgress=0, elapsed=0) => ({
  currentTurns, regenProgress, lastRegenAt:new Date(+instant-elapsed),
});

// Compare-and-swap mirrors the service predicate, including time and fractional progress.
export function store(bank, premiumMs=0, changes=[]) {
  const calls = {reads:0, entitlements:0, writes:[]};
  const client = {
    player:{async findUnique({where}) {
      assert.deepEqual(where,{id});
      calls.entitlements++;
      return {account:{isPremium:true,premiumExpiresAt:new Date(+instant+premiumMs)}};
    }},
    turnBank:{
      async findUnique({where}) {
        assert.deepEqual(where,{playerId:id});
        calls.reads++;
        return bank && {...bank};
      },
      async updateMany({where,data}) {
        assert.deepEqual(Object.keys(where).sort(),['currentTurns','lastRegenAt','playerId','regenProgress']);
        assert.deepEqual(Object.keys(data).sort(),['currentTurns','lastRegenAt','regenProgress']);
        if (changes.length) bank=changes.shift();
        const count = Number(Boolean(bank && where.playerId===id && where.currentTurns===bank.currentTurns
          && where.regenProgress===bank.regenProgress && +where.lastRegenAt===+bank.lastRegenAt));
        calls.writes.push({where,data,count});
        if (count) bank={...data};
        return {count};
      },
    },
  };
  return {client,calls,stored:()=>bank};
}

async function capture(promise) {
  try { return {ok:await promise}; }
  catch (err) {
    if (!['NOT_FOUND','TURN_STATE_CHANGED','INSUFFICIENT_TURNS','INVALID_TURNS'].includes(err.code)) throw err;
    return {code:err.code,status:err.status,message:err.message};
  }
}

export async function scenarios({service,prisma}) {
  const observations = {};
  async function trial(label, state, actions, premiumMs=0, changes=[]) {
    const db = store(state,premiumMs,changes);
    Object.assign(prisma,db.client);
    const call = ([kind,amount]) => {
      switch (kind) {
        case 'get': return service.getTurnState(id,instant);
        case 'spend': return service.spendPlayerTurns(id,amount,instant);
        case 'refund': return service.refundPlayerTurns(id,amount,instant);
        case 'spendTx': return service.spendPlayerTurnsTx(db.client,id,amount,instant);
        case 'refundTx': return service.refundPlayerTurnsTx(db.client,id,amount,instant);
        default: throw Error('Unexpected operation');
      }
    };
    const responses = await Promise.all(actions.map(action=>capture(call(action))));
    const result = {responses,...db.calls,stored:db.stored()};
    observations[label]=result;
    return result;
  }
  await trial('free',row(100,45,1999),[['get']]);
  await trial('champion',row(100,45,1999),[['get']],1);
  await trial('alreadyOverCap',row(86400,0,0),[['get']]);
  await trial('exactExpiry',row(95040),[['get']],0);
  await trial('clockAhead',row(0,0,-1),[['get']],1);
  await trial('exact',row(5),[['spend',5]]);
  await trial('refused',row(5),[['spendTx',6]]);
  await trial('invalid',row(5),[['spend',0],['refund',1.5]]);
  await trial('missing',null,[['get'],['spendTx',1],['refundTx',1]]);
  await trial('refundLapse',row(95040),[['refund',1]]);
  await trial('spendLapse',row(95040),[['spend',1]]);
  await trial('carry',row(95039,0,9000),[['spend',2]],1);
  await trial('backwardRefund',row(0,0,-1),[['refundTx',1]],1);
  await trial('retry',row(10),[['spendTx',3]],1,[row(8),row(5,90)]);
  await trial('retryRefused',row(10),[['spendTx',7]],1,[row(6)]);
  await trial('retryMissing',row(10),[['refundTx',1]],0,[null]);
  await trial('conflict',row(10),[['refundTx',1]],0,[row(12),row(13),row(14)]);
  // Both callers get a copy before the first attempt commits.
  await trial('race',row(9),[['spendTx',7],['spendTx',7]]);
  await trial('bothFit',row(9),[['spendTx',7],['spendTx',2]]);
  await trial('mixed',row(64799),[['refundTx',8],['spendTx',4]]);
  const o=observations;
  assert.equal(o.exactExpiry.responses[0].ok.currentTurns,64800);
  assert.equal(o.clockAhead.responses[0].ok.currentTurns,-2);
  assert.equal(o.refundLapse.stored.currentTurns,64800);
  assert.equal(o.spendLapse.stored.currentTurns,64799);
  assert.equal(o.carry.stored.regenProgress,90);
  assert.equal(o.carry.responses[0].ok.timeToCapMs,1000);
  assert.equal(o.backwardRefund.stored.currentTurns,-1);
  assert.equal(o.exact.stored.currentTurns,0);
  assert.deepEqual(o.retry.writes.map(x=>x.count),[0,0,1]);
  assert.equal(o.retry.stored.currentTurns,2);
  assert.equal(o.retryRefused.responses[0].code,'INSUFFICIENT_TURNS');
  assert.equal(o.retryMissing.responses[0].code,'NOT_FOUND');
  assert.equal(o.conflict.responses[0].status,409);
  assert.equal(o.conflict.writes.length,3);
  assert.equal(o.invalid.reads,0);
  assert.equal(o.race.stored.currentTurns,2);
  assert.equal(o.race.responses[1].code,'INSUFFICIENT_TURNS');
  assert.deepEqual(o.bothFit.writes.map(x=>x.count),[1,0,1]);
  assert.equal(o.bothFit.stored.currentTurns,0);
  assert.equal(o.mixed.stored.currentTurns,64796);
  return observations;
}
