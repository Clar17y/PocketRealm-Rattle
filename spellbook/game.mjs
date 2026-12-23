import { applyMobPrefix, keys } from '../prefixes/game.mjs';

const fields = ['hp','accuracy','defence','magicDefence','evasion','damageMin','damageMax','xpReward'];
export { keys };

export function prepare(stats,rows) {
  const spellPattern = rows.map(([round,damage],i)=>({name:'Source '+(i+1),round,damage}));
  const mob = {id:'fixture',name:'Watcher',damageType:stats[8]?'magic':'physical',level:stats[9],spellPattern};
  for (let i=0;i<fields.length;i++) mob[fields[i]] = stats[i];
  return {mob,origins:new Map(spellPattern.map((spell,i)=>[spell,i+1]))};
}

export function apply(code,prepared,output,start=0) {
  const {mob,origins} = prepared;
  const result = applyMobPrefix(mob,keys[code]);
  for (const field of fields) output[start++] = result[field];
  output[start++] = Number(result.damageType==='magic');
  output[start++] = result.level;
  output[start++] = result.dropChanceMultiplier;
  output[start++] = result.spellPattern.length;
  output[start++] = 1;
  for (const spell of result.spellPattern) {
    output[start++] = Number.isFinite(spell.round) && spell.round>0 ? spell.round : 0;
    output[start++] = origins.get(spell)??0;
    output[start++] = spell.damage??0;
  }
  return result;
}
