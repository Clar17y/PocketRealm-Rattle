import { engine, kinds } from '../roulette/game.mjs';

const errors = [
  'Minimum bet is 1', 'Maximum bet is 1000', 'Number must be 0-36', 'Split requires two numbers',
  'Numbers must be adjacent', 'Invalid dozen', 'Invalid column', 'Corner bet requires 4 numbers',
  'Invalid corner position', 'Invalid bet type',
];

export function reason(kind, text, amount) {
  const result = engine.validateBet(kinds[kind],text,amount);
  if (result.valid) return 0;
  const n = errors.indexOf(result.error);
  if (n<0) throw Error('Unexpected validation error');
  return n+1;
}

export function token(text) {
  const n = Number(text);
  if (Number.isNaN(n)) return 38;
  return Number.isInteger(n) && n>=0 && n<=36 ? Math.abs(n) : 37;
}
