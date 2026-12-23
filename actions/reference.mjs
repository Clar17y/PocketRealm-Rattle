import assert from 'node:assert/strict';
import { bits, generator, grid } from '../measure/grid.mjs';
import { actions, conditions, effects, helpers, BASE_ACTION_DEFINITIONS as definitions } from '../measure/combat.mjs';
import { choice, condition, descriptor, effect, request } from './game.mjs';

const next = generator(20261222);
const make = key => grid('ordered/actions/' + key);
const tests = make('condition'), choices = make('choose'), pairs = make('pair'), costs = make('cost');
const reasons = [0,0,0,0,0], counts = Array(9).fill(0), examples = {};
let rows = 0, checksum = 0, forced = 0, alternate = 0, pinnedInvalid = 0, suppressed = 0;
let positiveNamed = 0, percentageDifferences = 0, bothMiss = 0, bonusMiss = 0, negative = 0;

assert.equal(actions.DEFEND_FALLBACK, definitions.defend);
assert.deepEqual(definitions.defend.cost, {stamina:0,mana:0});
assert.equal(definitions.defend.damageReductionPercent, 0.35);
const codes = [];
for (let i = 0; i < 512; i++) {
  if ((i&12) === 12 || (i&48) === 48 || ((i&256) && !(i&128))) continue;
  codes.push(i);
}

function testEffect(kind, current, cap, threshold, masks) {
  const list = masks.map(effect);
  const actor = 'combatantA';
  const test = code => conditions.evaluateCondition(condition(code,0,threshold),current,cap,0,0,0,0,list,actor);
  const met = test(kind);
  const named = test(4), buff = test(3);
  const debuff = list.some(e => effects.isStatDebuff(e,actor));
  const dot = list.some(e => effects.isMagicDot(e,actor));
  const input = [{actionId:'normal_attack',thenActionId:'defend',condition:condition(kind,0,threshold)}];
  const selected = actions.resolveAction(input,1,current,cap,100,100,100,100,list,actor);
  assert.equal(selected.intendedActionId,met ? 'defend' : 'normal_attack');
  const pin = selected.forcedActionReason === 'pinned';
  for (const resource of [1,2]) {
    const [s,sc,m,mc] = resource === 1 ? [current,cap,0,0] : [0,0,current,cap];
    assert.equal(conditions.evaluateCondition(condition(kind,resource,threshold),0,0,s,sc,m,mc,list,actor),met);
  }
  const i = tests.write([kind,current,cap,threshold,masks.length,...masks], [named,buff,debuff,dot,pin,met].map(Number));
  counts[kind] += Number(met);
  if (kind === 4 && buff && !test(7)) {
    positiveNamed++;
    examples.named ??= {row:i,masks, named, buff, anyDebuff:test(7)};
  }
  if ((kind === 1 || kind === 2) && cap) {
    const exact = kind === 1 ? current*100 < cap*threshold : current*100 > cap*threshold;
    if (met !== exact) {
      percentageDifferences++;
      examples.percentage ??= {row:i,kind,current,cap,threshold,met,exact};
    }
  }
}

for (let kind = 0; kind <= 8; kind++) {
  testEffect(kind,0,0,10,[]);
  for (const x of codes) testEffect(kind,50,100,50,[x]);
}
for (const kind of [1,2]) for (let threshold = 0; threshold <= 100; threshold++) {
  for (const scale of [1,2,3,7,10,100,999,10000]) {
    for (const d of [-1,0,1]) {
      const current = threshold*scale+d;
      if (current >= 0 && current <= 1000000) testEffect(kind,current,scale*100,threshold,[]);
    }
  }
}
for (let i = 0; i < 30000; i++) {
  const list = Array.from({length:next()%9}, () => codes[next()%codes.length]);
  testEffect(next()%9,next()%1001,next()%1001,next()%101,list);
}
testEffect(8,1,1,1,[...Array(4095).fill(0),1+128+256]);

function decide(row, participants) {
  const {result,index,slots,defs,hp,effects:list} = request(...row);
  const [round,,, ,pin,,s,m,ak,,,bk] = row;
  const output = choice(result,index);
  assert.ok(output.every(n => Number.isInteger(n) && n >= 0));
  if (participants) {
    const p = {playerId:'P', maxHp:100,maxStamina:100,maxMana:100, template:slots,
      actionDefinitions:defs,activeEffects:list.map(e => ({...e,roundsRemaining:e.remainingRounds}))};
    const state = {playerId:'P',templateRound:round,hp,stamina:s,mana:m};
    helpers.resolveParticipantActions([p],[state]);
    assert.equal(state.actionId,result.action.id);
    assert.equal(state.intendedActionId,result.intendedActionId);
    assert.equal(state.wasExhausted,result.wasExhausted);
    assert.equal(state.exhaustedReason,result.exhaustedReason ?? null);
    assert.equal(state.alternateActionDef,result.alternateAction ?? null);
  }
  rows = choices.write(row, output);
  for (const x of output) checksum += x;
  reasons[output[5]]++;
  forced += output[3];
  alternate += Number(output[6] !== 0);
  pinnedInvalid += Number(pin && !(output[1] ? bk : ak));
  if (output[4] && row[2] && row[5]) {
    const k = output[1] ? 8 : 11;
    if (row[k] && (row[k] === 2 || s >= row[k+1]) && m >= row[k+2]) {
      suppressed++;
      examples.suppressed ??= {id:rows,row,output};
    }
  }
}
for (const conditional of [0,1]) for (const met of conditional ? [0,1] : [0])
for (const pin of [0,1]) for (const present of [0,1])
for (const ak of [0,1,2]) for (const bk of [0,1,2])
for (const s of [0,4,5,6]) for (const m of [0,2,3,4])
for (const round of [1,2,3,4,4294967295]) {
  decide([round,3,conditional,met,pin,present,s,m,ak,5,3,bk,3,2], true);
}
const participantRows = rows;
while (rows < 160000) {
  const has = next()%2;
  decide([1+next()%4294967295,1+next()%64,has,has ? next()%2 : 0,Number(next()%8===0),next()%2,
    next()%101,next()%101,next()%3,next()%81,next()%81,next()%3,next()%81,next()%81],false);
}
assert.equal(choices.close(),160000);

function side(x, reduction) {
  return {action:{category:x&1 ? 'offensive' : 'supportive', damageType:x&2 ? 'magic' : 'physical',
    avoidsPhysical:Boolean(x&4), resistsMagic:Boolean(x&8), isChanneling:Boolean(x&16),
    damageReductionPercent:reduction || undefined}};
}
for (let a = 0; a < 32; a++) for (let b = 0; b < 32; b++) {
  for (const da of [0,0.35,1]) for (const db of [0,0.2,0.35,1]) {
    const left=side(a,da), right=side(b,db);
    const r=actions.resolveInteraction(left,right);
    assert.equal(r.attackerAction,left);
    assert.equal(r.defenderAction,right);
    const x=Number(r.attackerHitOverride === 'guaranteed_miss');
    const y=Number(r.defenderHitOverride === 'guaranteed_miss');
    bothMiss += x*y;
    bonusMiss += Number((x && r.attackerDamageMultiplier>1) || (y && r.defenderDamageMultiplier>1));
    pairs.write([a,b,bits(da),bits(db)], [x,bits(r.attackerDamageMultiplier),bits(r.defenderDamageReduction),
      y,bits(r.defenderDamageMultiplier),bits(r.attackerDamageReduction)]);
  }
}

for (const defined of [0,1]) for (const exhausted of [0,1]) for (const paid of [0,1])
for (const current of [0,1,4,5,7,10,50,100,1000000])
for (const cap of [0,1,25,100,1000000]) for (const cost of [0,1,5,20,1000000])
for (const regen of [0,0.1,1.5,5,10,1000000]) for (const round of [1,4294967295]) {
  const p = {maxMana:cap,maxStamina:cap,manaRegenPerRound:regen,staminaRegenPerRound:regen};
  // The helper assigns the final regenerated value once. A deduction is a
  // separate earlier assignment, observable even for a zero-cost action.
  const writes = {stamina:[], mana:[]};
  const s = new Proxy({templateRound:round, stamina:current, mana:current, wasExhausted:Boolean(exhausted),
    costPaid:Boolean(paid), actionDef:defined ? descriptor('test',1,cost,cost) : null}, {
    set(target, key, value) {
      if (key === 'stamina' || key === 'mana') writes[key].push(value);
      return Reflect.set(target, key, value);
    },
  });
  helpers.applyResourceCosts([p],[s]);
  assert.equal(s.mana,s.stamina);
  assert.deepEqual(writes.stamina,writes.mana);
  assert.ok(writes.stamina.length === 1 || writes.stamina.length === 2);
  negative += Number(s.stamina<0);
  const debit = writes.stamina.length-1;
  assert.equal(debit, Number(defined && !paid && !exhausted));
  if (debit) assert.equal(writes.stamina[0],current-cost);
  costs.write([current,cap,cost,bits(regen),defined,exhausted,paid,round], [debit,bits(s.stamina),s.templateRound]);
}
// A real action that waives admission on stamina still has a nonzero cost.
const potion = actions.resolveAction([{actionId:'use_stamina_potion'}],1,50,100,0,100,0,100,[],'combatantA');
const state = {actionDef:potion.action,wasExhausted:potion.wasExhausted,stamina:0,mana:0,templateRound:1};
helpers.applyResourceCosts([{maxStamina:100,maxMana:100,staminaRegenPerRound:10,manaRegenPerRound:0}],[state]);
examples.potion = {id:potion.action.id, exhausted:potion.wasExhausted, cost:potion.action.cost.stamina,
  starting:0,regen:10,after:state.stamina};
assert.deepEqual(examples.potion,{id:'use_stamina_potion',exhausted:false,cost:5,starting:0,regen:10,after:5});
console.log(JSON.stringify({choose:rows,condition:tests.close(),pair:pairs.close(),cost:costs.close(),
  counts,participantRows,reasons,forced,alternate,pinnedInvalid,suppressed,positiveNamed,percentageDifferences,
  bothMiss,bonusMiss,negative,checksum,examples},null,2));
