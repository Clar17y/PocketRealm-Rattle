import { fileURLToPath } from 'node:url';
import { shared, stub, pinned } from '../inventory/pinned.mjs';

export const typesSource = ['packages/shared/src/types/casino.types.ts',
  '6c57f6a7a03b4f7f5f5205f532d6b6ef299e9b516c4371bc099a168c11e1c8db'];
const source = pinned(fileURLToPath(new URL('../game/',import.meta.url)),{
  shared,types:typesSource,
  roulette:['packages/game-engine/src/casino/roulette.ts',
    '455d916857d1d07cebf245becfa83475e5776ea0dea6cf0a9bd29d48c448b7d4'],
},{'@pocketrealm/shared':stub([shared,typesSource].map(([path]) =>
  'export * from '+JSON.stringify(new URL('../game/'+path,import.meta.url).href)+';').join(''))});
export const engine = await import(source.urls.roulette);
export const constants = await import(source.urls.shared);
source.close();

export const kinds = ['straight','split','red','black','odd','even','dozen','column','corner','other'];
export const colors = ['green','red','black'];
export const dozen = ['?','1-12','13-24','25-36'];
export const column = ['?','col1','col2','col3'];
const messages = [
  'Minimum bet is 1','Maximum bet is 1000','Number must be 0-36','Split requires two numbers',
  'Numbers must be adjacent','Invalid dozen','Invalid column','Corner bet requires 4 numbers',
  'Invalid corner position','Invalid bet type',
];

// Used only on normalized benchmark rows. The separate caller probe sends
// the original strings through validateBet and isWinningBet unchanged.
export function input(kind,amount,integer,shape,a,b,c,d,result) {
  let value = '';
  if (kind===0) value = String(a);
  if (kind===1) value = shape ? [a,b].join(',') : 'bad';
  if (kind===6) value = dozen[a] ?? '?';
  if (kind===7) value = column[a] ?? '?';
  if (kind===8) value = shape ? [a,b,c,d].join(',') : 'bad';
  return [kinds[kind],value,integer ? amount : 1.5,result];
}

export function decide(type,value,amount,result) {
  const validation = engine.validateBet(type,value,amount);
  const reason = validation.valid ? 0 : messages.indexOf(validation.error)+1;
  if (!reason && !validation.valid) throw Error('Unrecognized validation reason');
  const won = validation.valid && engine.isWinningBet(type,value,result);
  return [reason,colors.indexOf(engine.getNumberColor(result)),Number(won),
    won ? engine.calculatePayout(type,amount) : 0];
}
