import assert from 'node:assert/strict';
import { converter, runTemplateCombat } from './game.mjs';

const stats = {accuracy:70,evasion:0,damageMin:7,damageMax:7,defence:0,magicDefence:0,damageType:'physical'};
const mob = (id,hp,spellPattern) => converter.mobToTemplateCombatant({id,name:id,hp,...stats,spellPattern});
const tape = Array(128).fill(0.25);
function duel(spells) {
  const left = mob('A',15,spells), right = mob('B',14,[]);
  let draws = 0;
  const original = Math.random;
  try {
    Math.random = () => {
      if (draws === tape.length) throw Error('Tape exhausted');
      return tape[draws++];
    };
    const result = runTemplateCombat(left,right);
    const record = {slots:left.template.map(s=>s.actionId),draws,outcome:result.outcome,rounds:result.totalRounds,
      hp:[result.combatantAHpRemaining,result.combatantBHpRemaining],
      entries:result.log.map(e=>[e.actor,e.action,e.message])};
    return {record,result};
  } finally {
    Math.random = original;
  }
}

const pair = name => duel([{round:1,name:'Ash-Ice',damage:5},{round:2,name,heal:7}]);
const distinct = pair('Ash Icy');
const collision = pair('Ash Ice');
assert.deepEqual(distinct.record.slots,['mob_spell_ash_ice','mob_spell_ash_icy']);
assert.deepEqual(collision.record.slots,['mob_spell_ash_ice','mob_spell_ash_ice']);
assert.deepEqual([distinct.record.outcome,collision.record.outcome],['victory','defeat']);
assert.deepEqual([distinct.record.draws,collision.record.draws],[18,14]);
assert.equal(distinct.result.log[0].damage,7);
assert.equal(collision.result.log[0].action,'spell');

const flare = damage => duel([{round:1,name:'Flare',damage}]);
const low = flare(1), high = flare(1000);
assert.deepEqual(low,high);
assert.equal(low.result.log[0].damage,7);
console.log(JSON.stringify({roll:0.25,distinct:distinct.record,collision:collision.record,
  flare:{damageInputs:[1,1000],identicalResults:true,record:low.record}},null,2));
