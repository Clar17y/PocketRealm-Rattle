// Node 24. Only pinned service bodies, seed templates and in-memory rows.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {errors, revision} from '../../inventory/pinned.mjs';
import {fixture as badges, source_sha256 as badge_sha256} from './badge-reference.mjs';
import {fixture as outfit} from './outfit-reference.mjs';

const files = {
  schema:['packages/database/prisma/schema.prisma',
    'aec080f26a3761471e8ba7dd9cc4d651c109236c935410bf7e59c33bda5345f5'],
  claim:['apps/api/src/services/achievementService.ts',
    '1ace5c86c7d2cdd30690a384843ace211a13c03337d5d0afb8c11c8895965efe'],
  durability:['apps/api/src/services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
  equipment:['apps/api/src/services/equipmentService.ts',
    'a6ed7666b9df257ddbe706a4d0d17daedc38a23f3d62eb4311e147f10e62312c'],
  sale:['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const source_sha256 = hash(JSON.stringify({badge_sha256,files}));
const {AppError} = await import(errors);
const playerId = 'collector';

function services(game, catalogue) {
  function read([path,digest]) {
    const bytes = execFileSync('git',['-C',game,'show',revision + ':' + path]);
    assert.equal(hash(bytes),digest,path);
    return bytes.toString();
  }
  function block(file,start,end) {
    const source = read(file), i = source.indexOf(start), j = source.indexOf(end,i);
    assert.ok(i >= 0 && j > i,start);
    return source.slice(i,j);
  }
  const schema = block(files.schema,'model Item {','\n}');
  assert.match(schema,/currentDurability\s+Float\?\s+@map\("current_durability"\)\s*$/m);
  assert.match(schema,/maxDurability\s+Int\?\s+@map\("max_durability"\)\s*$/m);
  assert.match(schema,/bonusStats\s+Json\?\s+@map\("bonus_stats"\)\s*$/m);
  assert.match(schema,/inStash\s+Boolean\s+@default\(false\)/);
  assert.match(schema,/isSoulbound\s+Boolean\s+@default\(false\)/);
  assert.match(schema,/equipment\s+PlayerEquipment\[\]/);
  const durability = block(files.durability,'const maxDurability = item.maxDurability','// Normalize persisted');
  const effective = compileFunction(durability + 'return [maxDurability,currentDurability];',['item','template']);
  const code = [
    block(files.claim,'export async function claimReward','export async function setActiveTitle'),
    block(files.sale,'export async function sellItem','export async function sellBulk'),
    block(files.equipment,'async function computeEquipmentStats','export async function equipItem'),
  ].join('\n').replace(/^export /gm,'');
  const bind = compileFunction(stripTypeScriptTypes(code) +
    '\nreturn {claimReward,sellItem,computeEquipmentStats};',['prisma','ACHIEVEMENTS_BY_ID','AppError','Math']);
  const definitions = new Map(catalogue.map(d => [d.id,d]));
  const api = prisma => bind(prisma,definitions,AppError,{random:() => assert.fail('unexpected draw')});
  const totals = items => {
    const rows = items.map(item => ({slot:item.template.slot,item}));
    assert.equal(new Set(rows.map(r => r.slot)).size,rows.length);
    return api({playerEquipment:{findMany:() => rows}}).computeEquipmentStats(playerId);
  };
  return {api,effective,totals};
}

// Carry the original checkAchievements results into the claim row. Expose
// only the expected transaction operations, in particular no capacity read.
async function collect(service, def, template, bag, before, after) {
  const key = {playerId,achievementId:def.id};
  let unlocked = before, claimed = false, stale = false, transactions = 0;
  const {claimReward} = service.api({
    playerAchievement:{findUnique(args) {
      assert.deepEqual(args,{where:{playerId_achievementId:key}});
      return unlocked ? {...key,rewardClaimed:claimed && !stale} : null;
    }},
    async $transaction(run) {
      transactions++;
      const inserts = [];
      let marked = false;
      await run({
        playerAchievement:{updateMany(args) {
          assert.deepEqual(args,{where:{...key,rewardClaimed:false},data:{rewardClaimed:true}});
          if (claimed || marked) return {count:0};
          marked = true;
          return {count:1};
        }},
        itemTemplate:{findUnique(args) {
          assert.deepEqual(args,{where:{id:template.id}});
          return template;
        }},
        item:{create(args) {
          assert.ok(marked);
          assert.deepEqual(args,{data:{ownerId:playerId,templateId:template.id,rarity:'legendary',quantity:1}});
          inserts.push(args.data);
        }},
      });
      assert.equal(inserts.length,1);
      claimed = marked;
      bag.push(...inserts);
    },
  });
  const size = bag.length;
  const claim = () => claimReward(playerId,def.id);
  await assert.rejects(claim(),{code:'NOT_UNLOCKED'});
  assert.deepEqual([transactions,bag.length,claimed],[0,size,false]);
  unlocked = after;
  assert.deepEqual(await claim(),{success:true,rewards:def.rewards});
  assert.deepEqual([transactions,bag.length,claimed],[1,size+1,true]);
  await assert.rejects(claim(),{code:'ALREADY_CLAIMED'});
  assert.equal(transactions,1);
  // A competing reader saw an unclaimed row before this transaction committed.
  stale = true;
  await assert.rejects(claim(),{code:'ALREADY_CLAIMED'});
  assert.deepEqual([transactions,bag.length,claimed],[2,size+1,true]);
  return bag.at(-1);
}

async function inspect(f, service, kind, template, insert) {
  const item = {...insert,template,currentDurability:null,maxDurability:null,bonusStats:null,
    inStash:false,isSoulbound:false,equipment:[]};
  assert.deepEqual(service.effective(item,template),[200,200]);
  const blade = template.id === 'achievement_bandits_weapon';
  assert.deepEqual([template.requiredSkill,template.requiredLevel,template.tier,template.sellPrice],
    [blade ? 'melee' : null,blade ? 30 : 1,5,0]);
  const {sellItem} = service.api({$transaction:run => run({item:{findUnique:() => item}})});
  await assert.rejects(sellItem(playerId,'gift'),{code:'NOT_SELLABLE'});
  for (const [i,slot] of f.slots.entries()) {
    const code = await f.equip(kind,i+1,1,blade ? 30 : 1,1,1,1,1);
    assert.equal(code,slot === template.slot ? 'OK' : 'INVALID_SLOT');
  }
  if (blade) assert.equal(await f.equip(kind,1,100,29,100,100,1,1),'INSUFFICIENT_LEVEL');
  const zeros = Object.fromEntries(f.statNames.map(k => [k,0]));
  assert.deepEqual(await service.totals([item]),{...zeros,...template.baseStats});
  assert.deepEqual(await service.totals([{...item,currentDurability:0}]),zeros);
}

export async function fixture(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  const f = await outfit(game);
  const {catalogue,metrics,keys,reward,check} = await badges(game);
  const service = services(game,catalogue);
  const {capacity} = await f.stats(0,0,[]);
  const bag = Array.from({length:capacity},(_,i) => ({id:i}));
  assert.equal((await f.stats(0,bag.length,[])).availableSlots,0);
  const gifts = new Map(), definitions = [];
  for (const [id,d] of catalogue.entries()) {
    const [,,kind] = reward(d);
    if (!kind) continue;
    const i = gifts.size, metric = metrics[id], template = f.templates[kind-1];
    assert.deepEqual([id,kind,d.category,d.threshold,d.familyKey,template.id],
      [54+3*i,144+i,'family',5000,keys[metric],d.rewards[0].itemTemplateId]);
    assert.ok(template.id.startsWith('achievement_' + d.familyKey + '_'));
    const low = await check(metric,4999,false), high = await check(metric,5000,false);
    assert.deepEqual(low,[id-2,id-1]);
    assert.deepEqual(high,[...low,id]);
    const insert = await collect(service,d,template,bag,low.includes(id),high.includes(id));
    await inspect(f,service,kind,template,insert);
    definitions.push({id,kind,award:d.id,insert,template});
    gifts.set(id,kind);
  }
  const slots = new Set(definitions.map(d => d.template.slot));
  assert.deepEqual([gifts.size,slots.size,f.statNames.length,bag.length],[19,11,12,capacity+19]);
  assert.equal((await f.stats(0,bag.length,[])).availableSlots,0);
  const points = catalogue.reduce((sum,d) => sum + reward(d)[0],0);
  return {game,gifts,points,templates:f.templates,slots:f.slots,statNames:f.statNames,totals:service.totals,
    claims:{families:gifts.size,slots:slots.size,capacity,after:bag.length,definitions_sha256:hash(JSON.stringify(definitions))}};
}
