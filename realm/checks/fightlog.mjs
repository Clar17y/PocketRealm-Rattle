// Wire adapter for the two native probes. No engine or reference imports.
// Look up names and declared interactions from the native catalogues.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const data = area => readFileSync(new URL('../'+area+'/src/data.rt',import.meta.url),'utf8');
const magic = new Set([...data('tactics').matchAll(/^ +(\d+) => \(\d+, \d+, true,/gm)].map(m => +m[1]));
const actions = [...data('rotations').matchAll(/^ +(\d+) => \((.*)\),$/gm)].map(([,index,row]) => {
  const [id,name,,category,,,,,channel] = JSON.parse('['+row+']');
  return {id,name,index:+index,attack:category === 'offensive',channel,magic:magic.has(+index)};
});
assert.equal(actions.length,50);
const bottles = [...data('tactics').matchAll(/^ +\d+ => \(\d+, \d+, \d+\), \/\/ (.+)$/gm)].map(m => m[1]);
assert.equal(bottles.length,14);

const bits = new DataView(new ArrayBuffer(8));
function number(word) {
  bits.setBigUint64(0,BigInt(word));
  return bits.getFloat64(0);
}
const side = ['combatantA','combatantB'];
function mob(name,attack,channel) {
  if (name === 'Defend') return actions[3];
  if (name === 'Normal Attack') return actions[1];
  return {id:'mob_spell_'+name.toLowerCase().replace(/[^a-z0-9]/g,'_'),name,magic:true,attack:!!+attack,channel:!!+channel};
}
function interaction(a,b) {
  const blocked = (x,y) => y.index === 4 && x.attack && !x.magic || y.index === 5 && x.magic;
  return [blocked(a,b) && 'A blocked',blocked(b,a) && 'B blocked',
    a.attack && b.channel && 'A channeling bonus',b.attack && a.channel && 'B channeling bonus',
    a.index === 3 && 'A defending',b.index === 3 && 'B defending'].filter(Boolean).join(', ') || 'normal';
}
function describe({stat,modifier,duration}) {
  return stat+' '+(modifier > 0 ? '+' : '')+modifier+' ('+duration+' rds)';
}

export function entry(line,names,arena) {
  const [kind,round,actor,left,right,attack,channel,exhausted,pinned,hp,stamina,mana,hp2,
    damage,gain,tick,potion,...extra] = line.split('\t');
  const me = +actor, x = names[me], y = names[1-me];
  const context = !['Recovery','Harm','Cure'].includes(kind);
  const a = actions[left], b = arena ? actions[right] : mob(right,attack,channel);
  const own = me ? b : a;
  const e = {round:+round,combatantAHpAfter:+hp,combatantBHpAfter:+hp2,
    combatantAStaminaAfter:number(stamina),combatantBStaminaAfter:arena ? number(extra.shift()) : null,
    combatantAManaAfter:number(mana),combatantBManaAfter:arena ? number(extra.shift()) : null,
    combatantAAction:context ? a.id : '',combatantBAction:context ? b.id : ''};
  if (context) {
    e.wasExhausted = !!+exhausted;
    e.interactionResult = interaction(a,b);
    if (+pinned) e.forcedActionReason = 'pinned';
  }
  e.actor = side[me];
  e.actorName = x;
  if (kind === 'Recovery') return {...e,action:'regen',message:'Resources regenerate.'};
  if (kind === 'Harm') return {...e,action:'spell',spellName:tick,damage:+damage,
    message:tick+' deals '+damage+(tick === 'Bleed' ? ' physical' : ' magic')+' damage to '+y,tickType:'dot_tick'};
  if (kind === 'Cure') return {...e,action:'spell',spellName:tick,healAmount:+gain,
    message:tick+' heals '+x+' for '+gain+' HP',tickType:'hot_tick'};
  const {name:n,index:id} = own;
  const uses = x+' uses '+n;
  if (kind === 'Stance') return {...e,action:'defend',message:+pinned ? x+' is pinned and forced to defend!' : uses+'!'};
  if (kind === 'Fall') return {...e,action:'attack',message:y+' falls defeated!'};
  if (kind === 'Avoided') return {...e,action:'attack',message:y+' avoids '+x+"'s "+n+'!'};
  let message;
  if (kind === 'Hit' || kind === 'Miss') {
    const [roll,aim,dodge,evasion,chance,sample,raw,crit,multiple,magic,defence,reduction] = extra.splice(0,12);
    Object.assign(e,{action:'attack',roll:+roll,hitChance:number(chance),hitRollValue:number(sample),
      attackerHitScore:Math.max(1,+aim),defenderAvoidScore:+dodge + +evasion});
    if (kind === 'Hit') {
      Object.assign(e,{damage:+damage,rawDamage:+raw,isCritical:!!+crit});
      if (+crit) e.critMultiplier = number(multiple);
      if (+gain) e.leechHeal = +gain;
      message = uses+' on '+y+' for '+damage+' damage!'+(+crit ? ' CRITICAL HIT!' : '')+
        (+gain ? ' Leeches '+gain+' HP!' : '');
    } else message = uses+' but misses '+y+'!';
    Object.assign(e,{accuracyModifier:+aim,targetDodge:+dodge,targetEvasion:+evasion});
    if (kind === 'Hit') {
      e[+magic ? 'targetMagicDefence' : 'targetDefence'] = +defence;
      e[+magic ? 'magicDefenceReduction' : 'armorReduction'] = +reduction;
    }
  } else if (kind === 'Spell') {
    e.action = 'spell';
    e.spellName = n;
    if (+gain) e.healAmount = +gain;
  } else {
    e.action = id === 9 ? 'cleanse' : 'potion';
    if (kind === 'Potion') {
      e.spellName = bottles[potion];
      if (id <= 8) {
        e.healAmount = +gain;
        e.healResourceType = ['hp','stamina','mana'][id-6];
        message = x+' drinks a '+e.spellName+'! +'+gain+' '+['HP','Stamina','Mana'][id-6];
      }
    } else if (kind === 'Sick') message = x+' tries to drink a potion but is still sick!';
    else if (kind === 'NoTarget') message = x+' tries to cleanse but has no debuffs to remove!';
    else {
      assert.equal(kind,'NoPotion');
      message = x+' tries to drink a '+(id === 9 ? 'cleanse ' : id >= 10 ? 'buff ' : '')+'potion but has none left!';
    }
  }
  const applied = [], removed = [];
  while (extra.length) {
    const mark = extra.shift();
    if (mark === '-') removed.push({name:extra.shift(),target:e.actor,stacksRemoved:1});
    else {
      assert.equal(mark,'+');
      const [stat,value,duration,target] = extra.splice(0,4);
      applied.push({stat,modifier:+value/(stat === 'attackPercent' ? 100 : 1),duration:+duration,target:side[target]});
    }
  }
  if (removed.length) e.effectsCleansed = removed;
  if (applied.length) e.effectsApplied = applied;
  if (kind === 'Spell') {
    const detail = [+gain && '+'+gain+' HP',...applied.map(describe)].filter(Boolean).join(', ');
    message = uses+'!'+(detail ? ' — '+detail : '');
  } else if (kind === 'Potion' && id >= 9) {
    message = x+' drinks '+e.spellName+'! '+(id === 9 ?
      'Cleanses '+removed.map(r => '1x '+r.name).join(', ')+'!' :
      applied.slice(0,-1).map(describe).join(', ') || 'buff cap reached');
  }
  return {...e,message};
}
