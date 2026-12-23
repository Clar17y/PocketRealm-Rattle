import assert from 'node:assert/strict';
import { applyMobPrefix } from '../prefixes/game.mjs';
import { converter, runTemplateCombat } from '../measure/combat.mjs';

const base = {name:'Probe',accuracy:70,evasion:0,damageMin:7,damageMax:7,defence:0,level:3,xpReward:1,
  magicDefence:0,damageType:'physical'};
const damage = round => ({round,name:'Spark',damage:5});
const heal = round => ({round,name:'Spark',heal:7});

function play(spells) {
  const a = converter.mobToTemplateCombatant({...base,id:'A',hp:15,spellPattern:spells});
  const b = converter.mobToTemplateCombatant({...base,id:'B',hp:14,spellPattern:[]});
  let draws = 0;
  const original = Math.random;
  try {
    Math.random = () => {
      if (++draws>512) throw Error('Tape exhausted');
      return 0.25;
    };
    const result = runTemplateCombat(a,b);
    return {slots:a.template.map(s=>s.actionId),kind:a.actionDefinitions.mob_spell_spark.actionType,
      draws,outcome:result.outcome,rounds:result.totalRounds,
      hp:[result.combatantAHpRemaining,result.combatantBHpRemaining]};
  } finally {
    Math.random=original;
  }
}

// Hold all stats and the random tape fixed. Only the resulting spell list is passed on.
export function probe() {
  const examples = {};
  for (const [name,spells] of [['dedupe',[damage(1),heal(1)]],['sort',[damage(2),heal(1)]]]) {
    const mob={...base,hp:15,spellPattern:spells};
    const pair = [null,'weak'].map(key=>{
      const result=applyMobPrefix(mob,key);
      return {sourceRounds:result.spellPattern.map(s=>s.round),...play(result.spellPattern)};
    });
    assert.deepEqual(pair[0].slots,pair[1].slots);
    assert.deepEqual(pair.map(x=>x.kind),['heal_self','damage_spell']);
    assert.deepEqual(pair.map(x=>x.outcome),['defeat','victory']);
    assert.deepEqual(pair.map(x=>x.draws),[14,14]);
    examples[name]=pair;
  }
  return examples;
}
