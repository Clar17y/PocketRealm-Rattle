import { converter } from '../measure/combat.mjs';
export {converter,runTemplateCombat,BASE_ACTION_DEFINITIONS,actions} from '../measure/combat.mjs';

export const kinds = ['buff','heal_self','damage_spell'];
export const stats = ['attack','accuracy','defence','magicDefence','evasion'];
export function makeSpell(damage,hasHeal,heal,effects,stat,modifier,duration) {
  const first = {stat:stats[stat],modifier,duration};
  const list = effects === 0 ? undefined : effects === 1 ? [] : [first,{stat:'attack',modifier:3,duration:1}];
  return {name:'Frost wave',round:1,damage,heal:hasHeal ? heal : undefined,effects:list};
}

export function definition(spell) {
  return converter.buildMobActionDefinitions({spellPattern:[spell]}).mob_spell_frost_wave;
}
