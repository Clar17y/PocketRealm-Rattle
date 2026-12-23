import { actions } from '../measure/combat.mjs';

const reasons = [undefined, 'stamina', 'mana', 'stamina_and_mana', 'invalid_action'];
const branches = ['base', 'then', 'defend'];
const conditions = [undefined, 'resource_below', 'resource_above', 'has_buff', 'has_debuff',
  'no_buff', 'no_debuff', 'any_debuff', 'any_magic_dot'];

export function effect(x) {
  return {
    target: x&1 ? 'combatantA' : 'combatantB',
    name: x&2 ? 'focus' : 'other',
    modifier: x&4 ? 1 : x&8 ? -1 : 0,
    stat: x&16 ? 'potionSickness' : x&32 ? 'pinned' : 'attack',
    remainingRounds: x&64 ? 1 : 0,
    resolvedDamagePerRound: x&128 ? 1 : undefined,
    dotDamageType: x&256 ? 'magic' : 'physical',
  };
}

export function condition(code, resource, threshold) {
  if (!code) return undefined;
  return { type: conditions[code], resource: ['hp','stamina','mana'][resource], threshold, effectName:'focus' };
}

export function choice(result, index) {
  return [index, branches.indexOf(result.intendedActionId), branches.indexOf(result.action.id),
    Number(result.forcedActionReason === 'pinned'), Number(result.wasExhausted),
    reasons.indexOf(result.exhaustedReason), result.alternateAction ? 1+branches.indexOf(result.alternateAction.id) : 0];
}

export function descriptor(id, kind, stamina, mana) {
  return {id, potionType:kind === 2 ? 'stamina' : undefined, cost:{stamina,mana}};
}

// The choice grid isolates the branch result using a below-50% HP test.
// The effect grid exercises all eight condition types against real effects.
export function request(round, count, conditional, met, pin, present, s, m, ak, as, am, bk, bs, bm) {
  const index = (round-1)%count;
  const slots = new Array(count).fill({actionId:'unused'});
  slots[index] = {actionId:'base', thenActionId:present ? 'then' : undefined,
    condition:condition(conditional,0,50)};
  const defs = {};
  if (ak) defs.base = descriptor('base',ak,as,am);
  if (bk) defs.then = descriptor('then',bk,bs,bm);
  const effects = pin ? [effect(1+32+64)] : [];
  const hp = met ? 25 : 75;
  const result = actions.resolveAction(slots,round,hp,100,s,100,m,100,effects,'combatantA',defs);
  if (!['base','then'].includes(result.intendedActionId)) throw Error('Incorrect slot');
  return {result,index,slots,defs,hp,effects};
}

export function project(...args) {
  const {result,index} = request(...args);
  return choice(result,index);
}
