// Node 24. Build both streams from the pinned game before invoking the probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './choice-reference.mjs';

const {values,positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
assert.ok(positionals.length <= 1 && !(values['reference-only'] && positionals.length));
const probe = positionals[0] ?? 'bazel-bin/realm/rotations/probe/probe';
const {templates,skills,AppError,nodes,base,registry,state,resolveAction,evaluateCondition,
  isStatDebuff,isMagicDot} = await fixture(values.game ?? fileURLToPath(new URL('../../game/',import.meta.url)));
const player = 'player';
const ids = [...base,...nodes.map(n => n.unlocksAction).filter(Boolean)];
const potions = base.filter(id => registry[id].potionType);
assert.deepEqual([nodes.length,base.length,potions.length,ids.length],[68,12,6,50]);
assert.deepEqual(new Set(ids),new Set(Object.keys(registry)));
const conditions = [undefined,'resource_below','resource_above','has_buff','has_debuff',
  'no_buff','no_debuff','any_debuff','any_magic_dot'];
const pools = ['hp','stamina','mana'];
const reasons = [undefined,'stamina','mana','stamina_and_mana','invalid_action'];
const plain = actionId => ({actionId});
const branch = (actionId,thenActionId,condition) => ({actionId,thenActionId,condition});
const below = {type:'resource_below',resource:'hp',threshold:50};
const requests = [], answers = [];
const operations = {}, errors = {}, exhaustion = {}, branches = {};
const bump = (counts,key) => { counts[key] = (counts[key] ?? 0) + 1; };
let pinned = 0, alternates = 0, wrapped = 0;

// Encode the actual allocations separately from the service's action IDs.
async function snapshot() {
  const masks = [0,0,0,0];
  for (const [i,node] of nodes.entries()) {
    if (state.allocations[node.id]) masks[Math.floor(i/18)] |= 1 << (i%18);
  }
  const open = await skills.getUnlockedActions(player);
  return {masks,open,definitions:Object.fromEntries(open.map(id => [id,registry[id]]))};
}

function fields(slots) {
  return slots.flatMap(({actionId,condition:c,thenActionId}) => [
    actionId,conditions.indexOf(c?.type),pools.indexOf(c?.resource ?? 'hp'),
    c?.threshold ?? 0,c?.effectName ?? '-',thenActionId ?? '-',
  ]);
}

function record(request,answer) {
  bump(operations,request[0]);
  requests.push(request.join('\t'));
  answers.push(answer.join('\t'));
}

async function service(request,run,expected) {
  let result, code = 'OK';
  const before = structuredClone(state);
  try {
    result = await run();
  } catch (error) {
    if (!(error instanceof AppError)) throw error;
    code = error.code;
    bump(errors,code);
    assert.deepEqual(state,before);
  }
  assert.equal(code,expected,request.join(' '));
  record(request,code === 'OK' ? ['OK'] : ['ERR',code]);
  return result;
}

function validate(book,slots,code = 'OK') {
  return service(['validate',...book.masks,...fields(slots)],
    () => templates.validateTemplateSlots(slots,book.open),code);
}

function create(book,slots,code = 'OK') {
  return service(['create',...book.masks,state.rows.length,+state.champion,...fields(slots)],
    () => templates.createTemplate(player,'Rotation',slots,book.open),code);
}

function remove(id,code) {
  const row = state.rows.find(r => r.id === id);
  return service(['remove',Number(!!row),Number(row?.isActive ?? false)],() => templates.deleteTemplate(player,id),code);
}

const full = [100,100,100];
const implicit = await templates.getActiveTemplate(player);
assert.deepEqual(implicit.map(s => s.actionId),['light_attack']);
const actor = 'combatantA';
const effect = {target:actor,name:'Battle Cry',stat:'attack',modifier:10,remainingRounds:2};
const pin = {...effect,name:'Pinned',stat:'pinned',modifier:0,remainingRounds:1};

function choose(book,slots,{round=1,current=full,maximum=full,effects=[]} = {}) {
  const rotation = slots.length ? slots : implicit;
  const index = (round-1)%rotation.length;
  const slot = rotation[index];
  const args = [current[0],maximum[0],current[1],maximum[1],current[2],maximum[2],effects,actor];
  const met = evaluateCondition(slot.condition,...args);
  const result = resolveAction(rotation,round,...args,book.definitions);
  assert.equal(result.intendedActionId,met ? slot.thenActionId : slot.actionId);
  const reason = reasons.indexOf(result.exhaustedReason);
  assert.ok(reason >= 0);
  assert.equal(result.wasExhausted,reason !== 0);
  const forced = result.forcedActionReason === 'pinned';
  const intended = ids.indexOf(result.intendedActionId);
  const actual = ids.indexOf(result.action.id);
  const alternate = result.alternateAction ? ids.indexOf(result.alternateAction.id) : ids.length;
  assert.ok(Math.min(intended,actual,alternate) >= 0);
  if (forced || reason) assert.deepEqual([actual,alternate],[3,50]);
  else assert.equal(actual,intended);
  if (forced) { assert.equal(reason,0); pinned++; }
  if (reason) bump(exhaustion,result.exhaustedReason);
  if (result.alternateAction) alternates++;
  if (round > rotation.length) wrapped++;
  if (slot.condition) {
    const type = slot.condition.type;
    branches[type] ??= [0,0];
    branches[type][+met]++;
  }

  // The kernel receives predicates, never the JS branch or resolved action.
  const named = effects.filter(e => e.target === actor && e.name === slot.condition?.effectName);
  const flags = [named.length > 0,named.some(e => e.modifier > 0),
    effects.some(e => isStatDebuff(e,actor)),effects.some(e => isMagicDot(e,actor)),
    effects.some(e => e.target === actor && e.stat === 'pinned' && e.remainingRounds > 0)];
  record(['choose',...book.masks,round,...current,...maximum,...flags.map(Number),...fields(slots)],
    ['OK',index,intended,actual,reason,+forced,alternate]);
  return result;
}

const empty = await snapshot();
assert.deepEqual(empty.open,base);
for (const current of [full,[1,9,0],[0,0,0]]) choose(empty,[],{current});
choose(empty,[],{round:17,effects:[pin]});
const unknown = 'unknown_action', locked = ids[12], light = ids[0], potion = ids[7];
const unavailable = 'ACTION_UNAVAILABLE';
await validate(empty,[],'EMPTY_TEMPLATE');
await create(empty,[],'EMPTY_TEMPLATE');
await create(empty,[plain(unknown)],'UNKNOWN_ACTION');
await create(empty,[branch(light,locked,below)],unavailable);
for (const [first,second,code] of [[locked,unknown,unavailable],[unknown,locked,'UNKNOWN_ACTION']]) {
  await validate(empty,[branch(first,second,below)],code);
  await validate(empty,[branch(light,first,below),plain(second)],code);
}

// Advance in tree order, comparing both sides of every unlock, including
// nodes after passive prerequisites and transitions between trees.
let book = empty;
for (const node of nodes) {
  const before = book;
  await skills.allocatePoints(player,node.id);
  book = await snapshot();
  const id = node.unlocksAction;
  assert.deepEqual(book.open,id ? [...before.open,id] : before.open);
  if (!id) continue;
  for (const slots of [[plain(id)],[branch(light,id,below)]]) {
    await validate(before,slots,unavailable);
    await validate(book,slots);
  }
  choose(before,[plain(id)]);
  choose(book,[plain(id)]);
}
assert.deepEqual(book.open,ids);

// Every ID as primary, conditional and alternative. Repeat on an empty
// allocation so stored talent IDs remain known but unavailable at any cost.
for (const id of ids) {
  const {stamina:s,mana:m} = registry[id].cost;
  const budgets = [[100,100],[s,m]];
  if (s) budgets.push([s-1,m]);
  if (m) budgets.push([s,m-1]);
  if (s || m) budgets.push([0,0]);
  for (const owner of [empty,book]) {
    const code = owner.open.includes(id) ? 'OK' : unavailable;
    const pair = [branch(potion,id,below)];
    await validate(owner,[plain(id)],code);
    await validate(owner,pair,code);
    for (const [stamina,mana] of budgets) {
      choose(owner,[plain(id)],{current:[80,stamina,mana]});
      for (const hp of [49,50]) choose(owner,pair,{current:[hp,stamina,mana]});
    }
    choose(owner,pair,{current:[1,0,0],effects:[pin]});
    choose(owner,[branch(id,id,below)]);
  }
}
assert.equal(choose(empty,[plain(potion)],{current:[1,0,0]}).action.id,'use_stamina_potion');
const long = [...ids,...base,...potions].map(plain);
await validate(book,long);
for (let round=1; round<=2*long.length; round++) choose(book,long,{round});
choose(book,long,{round:0xffffffff});

// Distinguish binary64 percentage arithmetic from cross multiplication.
for (const type of conditions.slice(1,3)) {
  for (const [i,resource] of pools.entries()) {
    for (const threshold of [0,1,29,50,55,100]) {
      const slots = [branch(light,potion,{type,resource,threshold})];
      await validate(empty,slots);
      for (const [value,cap] of [[0,0],[1,0],[0,100],[Math.max(0,threshold-1),100],
        [threshold,100],[threshold+1,100],[1,2],[0xffffffff,0xffffffff]]) {
        const result = choose(empty,slots,{current:full.with(i,value),maximum:full.with(i,cap)});
        if (value === 29 && threshold === 29 && type === 'resource_below') {
          assert.equal(result.intendedActionId,potion);
        }
      }
    }
  }
}

const negative = {...effect,modifier:-1};
const dot = {...negative,resolvedDamagePerRound:4,dotDamageType:'magic'};
const samples = [[],[effect],[negative],[{...effect,modifier:0}],[negative,effect],
  [{...effect,name:'battle cry'}],[{...negative,stat:'potionSickness'}],[dot],
  [{...dot,dotDamageType:'physical'}],[{...dot,resolvedDamagePerRound:0}],
  [{...dot,target:'combatantB'},{...pin,target:'combatantB'}],[{...pin,remainingRounds:0}],
  [pin],[pin,dot,effect],[negative,{...dot,name:'Burn'}]];
for (const type of conditions.slice(3)) {
  const condition = type.startsWith('any_') ? {type} : {type,effectName:effect.name};
  const slots = [plain(light),branch('ward','heavy_attack',condition),plain(potion)];
  await validate(empty,slots);
  for (const effects of samples) {
    for (const current of [full,[1,35,0],[1,0,30],[1,0,0]]) choose(empty,slots,{round:5,effects,current});
  }
}

// A reset leaves a stored template intact. Activation and rename are original
// service assertions. Compare slot admission and subsequent previews natively.
const starter = await create(book,[plain(light)]);
const saved = [branch(locked,potion,below),branch(potion,locked,below)];
const other = await create(book,saved);
assert.deepEqual([starter.isActive,other.isActive],[true,false]);
assert.deepEqual(await templates.getActiveTemplate(player),starter.slots);
await skills.respecPoints(player,new Date(0));
const reset = await snapshot();
assert.deepEqual(reset,empty);
assert.equal(state.turns,0);
const renamed = await templates.updateTemplate(player,other.id,'Retained');
assert.equal(renamed.name,'Retained');
assert.deepEqual(renamed.slots,other.slots);
await service(['validate',...reset.masks,...fields(saved)],
  () => templates.updateTemplate(player,other.id,undefined,saved,reset.open),unavailable);
await templates.setActiveTemplate(player,other.id);
const active = await templates.getActiveTemplate(player);
assert.deepEqual(active,other.slots);
for (const round of [1,2,3,4]) {
  for (const hp of [49,50]) {
    const options = {round,current:[hp,100,100]};
    const before = choose(book,other.slots,options);
    const after = choose(reset,active,options);
    assert.equal(after.intendedActionId,before.intendedActionId);
    assert.equal(after.action.id,before.action.id === locked ? 'defend' : potion);
    assert.equal(after.alternateAction,undefined);
  }
}
await remove('absent','NOT_FOUND');
await remove(other.id,'ACTIVE_TEMPLATE');
await remove(starter.id,'OK');

for (const cap of [5,20]) {
  state.champion = cap === 20;
  for (let i=state.rows.length; i<cap; i++) {
    assert.equal((await create(reset,[plain(light)])).isActive,false);
  }
  assert.equal(state.rows.length,cap);
  for (const slots of [[],[plain(light)],[plain(unknown)],saved]) await create(reset,slots,'TEMPLATE_LIMIT');
}
state.champion = false;
await create(reset,[plain(light)],'TEMPLATE_LIMIT');
assert.deepEqual(await templates.getActiveTemplate(player),active);
assert.equal(state.rows.length,20);
for (const type of conditions.slice(1)) assert.ok(branches[type].every(n => n>0),type);
for (const code of reasons.slice(1)) assert.ok(exhaustion[code]>0,code);
assert.ok(pinned && alternates && wrapped);

const input = Buffer.from(requests.join('\n')+'\n');
const output = Buffer.from(answers.join('\n')+'\n');
function compare(actual) {
  if (actual.equals(output)) return;
  const rows = actual.toString().split('\n');
  const i = answers.findIndex((line,i) => line !== rows[i]);
  if (i !== -1) assert.equal(rows[i],answers[i],'Mismatch at row '+(i+1)+' ['+requests[i]+']');
  assert.fail('Unexpected bytes or missing final newline');
}
if (values['reference-only']) {
  compare(Buffer.from(output));
  const changed = Buffer.from(output);
  changed[0] ^= 1;
  for (const bad of [changed,output.subarray(0,-1),output.subarray(0,output.length/2),Buffer.concat([output,output])]) {
    assert.throws(() => compare(bad),assert.AssertionError);
  }
} else {
  compare(execFileSync(probe,[],{input,env:{},timeout:90000,maxBuffer:32*1024**2}));
}
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
console.log(JSON.stringify({revision,compared:!values['reference-only'],rows:requests.length,operations,errors,
  actions:ids.length,defaults:base.length,potions:potions.length,unlocks:ids.length-base.length,
  branches,exhaustion,pinned,alternates,wrapped,input_sha256:hash(input),output_sha256:hash(output)}));
