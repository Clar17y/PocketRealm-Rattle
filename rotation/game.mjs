import { converter } from '../measure/combat.mjs';

export const kinds = ['buff','heal_self','damage_spell'];
export const fields = ['attack','accuracy','defence','magicDefence','evasion'];
export const key = name => 'mob_spell_'+name.toLowerCase().replace(/[^a-z0-9]/g,'_');

export function prepare(id,name,stats,base,extra) {
  const [hp,hasCurrent,current,hasCap,cap,accuracy,defence,magicDefence,evasion,damageMin,damageMax,magic]=stats;
  function spell([round,word,damage,present,heal,effect,stat,modifier,duration]) {
    return {round,name:word,damage,heal:present?heal:undefined,
      effects:effect===0?undefined:effect===1?[]:[{stat:fields[stat],modifier,duration},
        {stat:'accuracy',modifier:7,duration:1}]};
  }
  const mob={id:'M'+id,name:'N'+name,hp,currentHp:hasCurrent?current:undefined,maxHp:hasCap?cap:undefined,
    accuracy,defence,magicDefence,evasion,damageMin,damageMax,damageType:magic?'magic':'physical',
    spellPattern:base.map(spell)};
  return {mob,extra:extra.map(spell)};
}

export function project(prepared, capacity, output, start=0) {
  const {mob,extra}=prepared;
  const value=converter.mobToTemplateCombatant(mob,extra);
  const all=mob.spellPattern.concat(extra);
  const first=new Map(), last=new Map(), rounds=new Map();
  const labels=all.map(s=>key(s.name));
  for (let i=0;i<all.length;i++) {
    const s=all[i], id=labels[i];
    if (!first.has(id)) first.set(id,i+1);
    last.set(id,i+1);
    if (!rounds.has(s.round)) rounds.set(s.round,i+1);
  }
  const s=value.stats, slots=value.template;
  const ready=slots.length<=capacity;
  output[start++]=Number(value.id.slice(1));
  output[start++]=Number(value.name.slice(1));
  for (const n of [s.hp,s.maxHp,s.attack,s.accuracy,s.defence,s.magicDefence,s.dodge,s.evasion,
    s.damageMin,s.damageMax,s.speed,Number(s.damageType==='magic'),value.stamina,value.maxStamina,
    value.staminaRegenPerRound,value.mana,value.maxMana,value.manaRegenPerRound,slots.length,Number(ready)]) {
    output[start++]=n;
  }
  for (const id of labels) {
    const x=value.actionDefinitions[id],fx=x.effect;
    for (const v of [first.get(id),last.get(id),kinds.indexOf(x.actionType),Number(x.category==='offensive'),
      Number(x.damageMultiplier!==undefined),x.damageMultiplier??0,Number(x.healFlat!==undefined),
      x.healFlat??0,Number(x.isChanneling),Number(fx!==undefined),fx?fields.indexOf(fx.stat):0,fx?.modifier??0,
      fx?.duration??0,Number(fx?.isDebuff??false),Number(x.damageType==='magic'),x.cost.stamina,x.cost.mana]) {
      output[start++]=v;
    }
  }
  if (ready) for (const slot of slots) {
    const id=slot.actionId;
    output[start++]=slot.sortOrder;
    output[start++]=id==='normal_attack'?0:rounds.get(slot.sortOrder+1);
    output[start++]=first.get(id)??0;
    output[start++]=last.get(id)??0;
  }
  return value;
}
