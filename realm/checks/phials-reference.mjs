import assert from 'node:assert/strict';
import {reference} from './tactics-reference.mjs';
export {names} from './tactics-reference.mjs';

// Preserve the nine-stack comparison and the original P14 trace projection.
export async function phials(game) {
  const {hunt,hunt14,kit} = await reference(game);
  const gear = await kit([]);
  return async function run({mob=0,seed=44,level=20,hp,stamina=100,mana=0,rotation,stock}) {
    const args = {gear,profile:[5,0,0,0,0,0],levels:[level,level,level],
      mob,prefix:0,seed,hp,stamina,mana,rotation};
    const legacy = await hunt({...args,stock:stock.slice(0,9)});
    const {request,words,rounds,consumed,log,outcome} = await hunt14({...args,stock});
    const fields = legacy.request.split('\t');
    assert.equal(fields.length,44+6*rotation.length);
    fields.splice(34,9,...stock);
    assert.equal(request,['P14',...fields].join('\t'));
    const rows = rounds.map(({end:[hp,enemy,stamina,mana],action,executed,potion}) =>
      ({pools:[hp,stamina,mana,enemy],action,executed,potion}));
    const trace = [...words.slice(0,8),...words.slice(13,33),
      ...rows.flatMap(r => [...r.pools,r.action,r.executed,r.potion])];
    return {request,legacy,trace,rounds:rows,consumed,log,outcome:['','victory','defeat','draw'][outcome]};
  };
}
